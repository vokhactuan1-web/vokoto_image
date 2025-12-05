"""
Optimized image download service with concurrent downloads and retry logic.
"""
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed, Future
from typing import Optional, List, Set
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.domain.models import Product, DownloadResult
from src.logging.logger_setup import setup_logger
from src.utils.runtime_utils import is_valid_url

logger = setup_logger(__name__)


class DownloadService:
    """
    Service for downloading product images with concurrency and retry logic.
    Uses connection pooling and optimized HTTP settings for better performance.
    """
    
    DEFAULT_USER_AGENT = (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/121.0.0.0 Safari/537.36'
    )
    
    VALID_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
    
    def __init__(
        self,
        output_folder: str,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: int = 2,
        max_workers: int = 5,
        chunk_size: int = 8192
    ):
        """
        Initialize download service.
        
        Args:
            output_folder: Base folder for downloaded images
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts per image
            retry_delay: Base delay between retries (exponential backoff)
            max_workers: Number of concurrent download threads
            chunk_size: Chunk size for streaming downloads
        """
        self.output_folder = Path(output_folder)
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.max_workers = max_workers
        self.chunk_size = chunk_size
        
        # Thread pool for concurrent downloads
        self.executor: Optional[ThreadPoolExecutor] = None
        
        # Optimized requests session with connection pooling
        self.session = self._create_session()
        
        logger.debug(
            f"DownloadService initialized: "
            f"workers={max_workers}, timeout={timeout}s, retries={max_retries}"
        )
    
    def _create_session(self) -> requests.Session:
        """
        Create optimized requests session with retry logic.
        
        Returns:
            Configured requests.Session
        """
        session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=self.retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=self.max_workers,
            pool_maxsize=self.max_workers * 2
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Default headers
        session.headers.update({
            'User-Agent': self.DEFAULT_USER_AGENT,
            'Accept': 'image/*',
            'Accept-Encoding': 'gzip, deflate',
        })
        
        return session
    
    def download_product(self, product: Product) -> DownloadResult:
        """
        Download all images for a product concurrently.
        
        Args:
            product: Product with image URLs
            
        Returns:
            DownloadResult with success/failure counts
        """
        # Create product folder (product_id directly under output)
        product_folder = self.output_folder / product.product_id
        product_folder.mkdir(parents=True, exist_ok=True)
        
        total_count = len(product.image_urls)
        
        # Filter valid URLs
        valid_urls = [
            (idx, url)
            for idx, url in enumerate(product.image_urls, 1)
            if is_valid_url(url)
        ]
        
        invalid_count = total_count - len(valid_urls)
        if invalid_count > 0:
            logger.warning(
                f"{product.platform}-{product.product_id}: "
                f"Skipped {invalid_count} invalid URLs"
            )
        
        # Initialize executor if needed
        if not self.executor:
            self.executor = ThreadPoolExecutor(
                max_workers=self.max_workers,
                thread_name_prefix="download"
            )
        
        # Submit download tasks
        futures: List[Future] = []
        for idx, url in valid_urls:
            future = self.executor.submit(
                self._download_image_with_retry,
                url=url,
                folder=product_folder,
                index=idx,
                product=product
            )
            futures.append(future)
        
        # Wait for all downloads and count successes
        success_count = 0
        for future in as_completed(futures):
            try:
                if future.result():
                    success_count += 1
            except Exception as e:
                logger.error(f"Unexpected error in download task: {e}")
        
        # Return absolute path for consistency
        folder_path = str(product_folder.resolve())
        
        return DownloadResult(
            platform=product.platform,
            product_id=product.product_id,
            folder_path=folder_path,
            success_count=success_count,
            total_count=total_count
        )
    
    def _download_image_with_retry(
        self,
        url: str,
        folder: Path,
        index: int,
        product: Product
    ) -> bool:
        """
        Download a single image with retry logic.
        
        Args:
            url: Image URL
            folder: Target folder
            index: Image index for filename
            product: Product object for logging
            
        Returns:
            True if successful, False otherwise
        """
        # Generate filename with extension from URL
        ext = self._get_file_extension(url)
        filename = f"{index:03d}{ext}"
        filepath = folder / filename
        
        # Skip if file already exists and is valid
        if filepath.exists() and filepath.stat().st_size > 0:
            logger.debug(f"Skipping existing file: {filepath.name}")
            return True
        
        # Retry loop with exponential backoff
        for attempt in range(1, self.max_retries + 1):
            try:
                return self._download_image(url, filepath)
                
            except requests.exceptions.Timeout:
                if attempt < self.max_retries:
                    delay = self.retry_delay * (2 ** (attempt - 1))
                    logger.warning(
                        f"{product}: Timeout on attempt {attempt}/{self.max_retries}, "
                        f"retrying in {delay}s..."
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        f"{product}: Failed after {self.max_retries} timeout attempts"
                    )
                    
            except requests.exceptions.RequestException as e:
                if attempt < self.max_retries:
                    delay = self.retry_delay * (2 ** (attempt - 1))
                    logger.warning(
                        f"{product}: Request error on attempt {attempt}: {e}, "
                        f"retrying in {delay}s..."
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        f"{product}: Failed after {self.max_retries} attempts: {e}"
                    )
                    
            except Exception as e:
                logger.error(f"{product}: Unexpected error downloading image: {e}")
                break
        
        return False
    
    def _download_image(self, url: str, filepath: Path) -> bool:
        """
        Perform the actual image download.
        
        Args:
            url: Image URL
            filepath: Destination file path
            
        Returns:
            True if successful
            
        Raises:
            requests.exceptions.RequestException: On HTTP errors
        """
        # Stream download for memory efficiency
        response = self.session.get(
            url,
            timeout=self.timeout,
            stream=True
        )
        response.raise_for_status()
        
        # Validate content type
        content_type = response.headers.get('content-type', '').lower()
        if not content_type.startswith('image/'):
            logger.warning(f"Non-image content type: {content_type} for {url}")
        
        # Write file in chunks
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=self.chunk_size):
                if chunk:  # Filter out keep-alive chunks
                    f.write(chunk)
        
        # Validate downloaded file
        if filepath.stat().st_size == 0:
            filepath.unlink()
            raise ValueError("Downloaded file is empty")
        
        return True
    
    def _get_file_extension(self, url: str) -> str:
        """
        Extract file extension from URL.
        
        Args:
            url: Image URL
            
        Returns:
            File extension with dot (e.g., '.jpg')
        """
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        # Extract extension from path
        ext = Path(path).suffix
        
        # Validate and normalize extension
        if ext in self.VALID_IMAGE_EXTENSIONS:
            return ext
        
        # Default to .jpg if extension is invalid
        return '.jpg'
    
    def shutdown(self) -> None:
        """
        Gracefully shutdown the download service.
        Waits for all pending downloads to complete.
        """
        if self.executor:
            logger.debug("Shutting down download service...")
            self.executor.shutdown(wait=True)
            self.executor = None
        
        if self.session:
            self.session.close()
            self.session = None
        
        logger.debug("Download service shut down successfully")