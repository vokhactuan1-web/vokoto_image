"""
Domain models representing core business entities.
"""
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Product:
    """
    Immutable product representation with image URLs to download.
    
    Attributes:
        platform: Platform identifier (e.g., 'shopee', 'lazada')
        product_id: Unique product identifier
        image_urls: List of image URLs to download
    """
    platform: str
    product_id: str
    image_urls: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate product data"""
        if not self.platform:
            raise ValueError("platform cannot be empty")
        
        if not self.product_id:
            raise ValueError("product_id cannot be empty")
        
        if not self.image_urls:
            raise ValueError("image_urls cannot be empty")
        
        # Validate URLs are strings
        if not all(isinstance(url, str) for url in self.image_urls):
            raise TypeError("All image_urls must be strings")
    
    def __str__(self) -> str:
        return f"{self.platform}-{self.product_id} ({len(self.image_urls)} images)"
    
    @property
    def unique_key(self) -> tuple:
        """Return unique identifier tuple for this product"""
        return (self.platform, self.product_id)


@dataclass
class DownloadResult:
    """
    Result of downloading images for a single product.
    
    Attributes:
        platform: Platform identifier
        product_id: Unique product identifier
        folder_path: Absolute path where images were saved
        success_count: Number of successfully downloaded images
        total_count: Total number of images attempted
    """
    platform: str
    product_id: str
    folder_path: str
    success_count: int
    total_count: int
    
    def __post_init__(self):
        """Validate result data"""
        if self.success_count < 0:
            raise ValueError(f"success_count cannot be negative: {self.success_count}")
        
        if self.total_count < 0:
            raise ValueError(f"total_count cannot be negative: {self.total_count}")
        
        if self.success_count > self.total_count:
            raise ValueError(
                f"success_count ({self.success_count}) cannot exceed "
                f"total_count ({self.total_count})"
            )
    
    @property
    def is_complete(self) -> bool:
        """Check if all images were downloaded successfully"""
        return self.success_count == self.total_count
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage"""
        if self.total_count == 0:
            return 0.0
        return (self.success_count / self.total_count) * 100
    
    def __str__(self) -> str:
        status = "✓" if self.is_complete else "⚠"
        return (
            f"{status} {self.platform}-{self.product_id}: "
            f"{self.success_count}/{self.total_count} "
            f"({self.success_rate:.1f}%)"
        )