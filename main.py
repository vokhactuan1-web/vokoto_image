"""
Download-Image Tool - Optimized main workflow
Reads Google Sheet → Downloads Images → Writes Results
"""
import sys
import time
from pathlib import Path
from typing import Optional

from tqdm import tqdm

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.config.settings import Settings
from src.integrations.google_sheets import SheetService
from src.logging.logger_setup import setup_logger
from src.services.download_service import DownloadService
from src.utils.runtime_utils import format_duration, cleanup_logs

logger = setup_logger(__name__)


def main() -> int:
    """
    Main workflow execution.
    
    Returns:
        Exit code (0 for success, 1 for error)
    """
    download_service: Optional[DownloadService] = None
    start_time = time.perf_counter()
    
    try:
        # Initialize configuration
        settings = Settings()
        logger.info("=" * 60)
        logger.info("Download-Image Tool v2.0 - Starting")
        logger.info("=" * 60)
        
        # Initialize services
        sheet_service = SheetService(settings.credentials_file)
        sheet_service.ensure_output_header(settings.sheet_id, settings.output_gid)
        
        download_service = DownloadService(
            output_folder=settings.output_folder,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
            retry_delay=settings.retry_delay,
            max_workers=settings.max_workers,
            chunk_size=settings.chunk_size,
        )
        
        # Read products from input sheet
        logger.info("Reading product list from Google Sheets...")
        products = sheet_service.read_products(
            sheet_id=settings.sheet_id,
            gid=settings.input_gid,
            column_map=settings.column_map
        )
        
        if not products:
            logger.warning("No valid products found in input sheet")
            return 0
            
        logger.info(f"Found {len(products)} valid products")
        
        # Filter out already processed products
        processed_ids = sheet_service.read_processed_ids(
            sheet_id=settings.sheet_id,
            gid=settings.output_gid
        )
        
        pending_products = [
            p for p in products 
            if (p.platform, p.product_id) not in processed_ids
        ]
        
        if not pending_products:
            logger.info("✓ All products already processed. Nothing to do.")
            return 0
        
        skipped_count = len(products) - len(pending_products)
        if skipped_count > 0:
            logger.info(f"Skipping {skipped_count} already processed products")
        
        logger.info(f"Pending downloads: {len(pending_products)} products")
        logger.info("-" * 60)
        
        # Download images with progress bar
        results = []
        warnings = []
        
        with tqdm(
            total=len(pending_products), 
            desc="Downloading", 
            unit="product",
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]"
        ) as pbar:
            for product in pending_products:
                result = download_service.download_product(product)
                results.append(result)
                
                # Track partial failures
                if result.success_count < result.total_count:
                    warnings.append(
                        f"{product.platform}-{product.product_id}: "
                        f"{result.success_count}/{result.total_count} images"
                    )
                
                pbar.update(1)
        
        # Write results to output sheet in batches
        logger.info("-" * 60)
        logger.info("Writing results to output sheet...")
        
        for i in range(0, len(results), settings.batch_size):
            batch = results[i:i + settings.batch_size]
            sheet_service.append_results(
                sheet_id=settings.sheet_id,
                gid=settings.output_gid,
                results=batch
            )
        
        # Display summary
        total_images = sum(r.total_count for r in results)
        successful_images = sum(r.success_count for r in results)
        duration = time.perf_counter() - start_time
        
        logger.info("=" * 60)
        logger.info("Download Summary")
        logger.info("=" * 60)
        logger.info(f"Duration      : {format_duration(duration)}")
        logger.info(f"Products      : {len(results)}")
        logger.info(f"Images        : {successful_images}/{total_images}")
        logger.info(f"Success Rate  : {(successful_images/total_images*100):.1f}%")
        
        if warnings:
            logger.info("-" * 60)
            logger.warning("Partial Failures:")
            for warning in warnings:
                logger.warning(f"  • {warning}")
        
        logger.info("=" * 60)
        logger.info("✓ Process completed successfully")
        logger.info("=" * 60)
        
        # Cleanup logs on success
        cleanup_logs()
        return 0
        
    except KeyboardInterrupt:
        logger.warning("\n\n⚠ Process interrupted by user")
        return 1
        
    except Exception as e:
        logger.error("=" * 60)
        logger.error("✗ Fatal Error")
        logger.error("=" * 60)
        logger.error(f"{type(e).__name__}: {e}", exc_info=True)
        return 1
        
    finally:
        if download_service:
            download_service.shutdown()


if __name__ == "__main__":
    sys.exit(main())