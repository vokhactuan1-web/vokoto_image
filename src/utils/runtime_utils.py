"""
Runtime utility functions for validation, formatting, and cleanup.
"""
from pathlib import Path
from urllib.parse import urlparse
from typing import Optional


# ============================================================================
# URL VALIDATION
# ============================================================================

def is_valid_url(url: str) -> bool:
    """
    Validate if a string is a proper URL.
    
    Args:
        url: URL string to validate
        
    Returns:
        True if URL is valid, False otherwise
        
    Example:
        >>> is_valid_url("https://example.com/image.jpg")
        True
        >>> is_valid_url("not a url")
        False
    """
    if not url or not isinstance(url, str):
        return False
    
    try:
        result = urlparse(url.strip())
        return all([
            result.scheme in ('http', 'https'),
            result.netloc,
        ])
    except Exception:
        return False


# ============================================================================
# FORMATTING UTILITIES
# ============================================================================

def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted duration string
        
    Examples:
        >>> format_duration(45.5)
        '45.5s'
        >>> format_duration(125.0)
        '2m 5s'
        >>> format_duration(3665.0)
        '1h 1m 5s'
    """
    if seconds < 0:
        return "0s"
    
    # Less than 60 seconds
    if seconds < 60:
        return f"{seconds:.1f}s"
    
    # Less than 60 minutes
    if seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}m {secs}s"
    
    # Hours, minutes, seconds
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours}h {minutes}m {secs}s"


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in bytes to human-readable string.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        Formatted size string
        
    Examples:
        >>> format_file_size(1024)
        '1.0 KB'
        >>> format_file_size(1048576)
        '1.0 MB'
    """
    if size_bytes < 0:
        return "0 B"
    
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    size = float(size_bytes)
    unit_index = 0
    
    while size >= 1024 and unit_index < len(units) - 1:
        size /= 1024
        unit_index += 1
    
    return f"{size:.1f} {units[unit_index]}"


# ============================================================================
# FILE SYSTEM UTILITIES
# ============================================================================

def cleanup_logs(logs_dir: str = "logs") -> int:
    """
    Delete all log files in the specified directory.
    
    Args:
        logs_dir: Path to logs directory
        
    Returns:
        Number of files deleted
        
    Example:
        >>> deleted_count = cleanup_logs()
        >>> print(f"Deleted {deleted_count} log files")
    """
    deleted_count = 0
    
    try:
        logs_path = Path(logs_dir)
        
        if not logs_path.exists():
            return 0
        
        # Delete all .log files
        for log_file in logs_path.glob("*.log"):
            try:
                log_file.unlink()
                deleted_count += 1
            except Exception:
                # Silently ignore individual file deletion errors
                pass
        
        return deleted_count
        
    except Exception:
        # Silently ignore directory access errors
        return deleted_count


def get_directory_size(directory: Path) -> int:
    """
    Calculate total size of all files in a directory.
    
    Args:
        directory: Path to directory
        
    Returns:
        Total size in bytes
    """
    total_size = 0
    
    try:
        for file in directory.rglob('*'):
            if file.is_file():
                total_size += file.stat().st_size
    except Exception:
        pass
    
    return total_size


def count_files(directory: Path, pattern: str = "*") -> int:
    """
    Count files in a directory matching a pattern.
    
    Args:
        directory: Path to directory
        pattern: Glob pattern (default: "*" for all files)
        
    Returns:
        Number of matching files
        
    Example:
        >>> image_count = count_files(Path("output"), "*.jpg")
    """
    try:
        return sum(1 for _ in directory.glob(pattern) if _.is_file())
    except Exception:
        return 0


# ============================================================================
# VALIDATION UTILITIES
# ============================================================================

def is_valid_product_id(product_id: str) -> bool:
    """
    Validate product ID format.
    
    Args:
        product_id: Product ID to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not product_id or not isinstance(product_id, str):
        return False
    
    # Remove whitespace
    product_id = product_id.strip()
    
    # Check basic requirements
    return (
        len(product_id) > 0 and
        len(product_id) <= 100 and
        product_id.isprintable()
    )


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """
    Sanitize a filename by removing/replacing invalid characters.
    
    Args:
        filename: Original filename
        max_length: Maximum filename length
        
    Returns:
        Sanitized filename
        
    Example:
        >>> sanitize_filename("my/file:name*.txt")
        'my_file_name_.txt'
    """
    if not filename:
        return "unnamed"
    
    # Replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # Trim to max length
    if len(filename) > max_length:
        name, ext = Path(filename).stem, Path(filename).suffix
        max_name_length = max_length - len(ext)
        filename = name[:max_name_length] + ext
    
    return filename.strip()