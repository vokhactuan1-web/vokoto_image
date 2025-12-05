"""
Centralized logging configuration with UTF-8 support.
"""
import logging
import sys
from pathlib import Path
from typing import Optional

DEFAULT_LOG_FILE = "logs/downloadimage.log"
DEFAULT_LOG_LEVEL = "INFO"
_IS_CONFIGURED = False


class UTF8StreamHandler(logging.StreamHandler):
    """
    Console handler that enforces UTF-8 encoding on all platforms.
    Handles Windows terminal encoding issues gracefully.
    """
    
    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record with UTF-8 encoding"""
        try:
            msg = self.format(record)
            stream = self.stream
            
            # Use buffer for UTF-8 encoding if available (Windows)
            if hasattr(stream, "buffer"):
                stream.buffer.write(msg.encode("utf-8", errors="replace"))
                stream.buffer.write(self.terminator.encode("utf-8"))
            else:
                stream.write(msg + self.terminator)
            
            self.flush()
            
        except Exception:
            self.handleError(record)


def _configure_root_logger(
    log_level: str,
    log_file: str,
    enable_console: bool,
) -> None:
    """
    Configure root logger with file and optional console handlers.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file
        enable_console: Whether to enable console output
    """
    root_logger = logging.getLogger()
    
    # Set log level
    level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger.setLevel(level)
    
    # Clear existing handlers to prevent duplicates
    root_logger.handlers.clear()
    
    # Create log directory
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # File handler formatter (detailed)
    file_formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    
    # File handler
    file_handler = logging.FileHandler(
        log_file,
        encoding="utf-8",
        mode="a"  # Append mode
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)
    
    # Console handler (simplified output)
    if enable_console:
        console_formatter = logging.Formatter(
            fmt="%(message)s"
        )
        
        console_handler = UTF8StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)


def setup_logger(
    name: Optional[str] = None,
    log_level: str = DEFAULT_LOG_LEVEL,
    log_file: str = DEFAULT_LOG_FILE,
    enable_console: bool = True,
) -> logging.Logger:
    """
    Get or create a logger with the specified configuration.
    
    Configuration happens once per process lifecycle.
    Subsequent calls return loggers using the same configuration.
    
    Args:
        name: Logger name (typically __name__ from calling module)
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file
        enable_console: Whether to output to console
        
    Returns:
        Configured logger instance
        
    Example:
        >>> logger = setup_logger(__name__)
        >>> logger.info("Application started")
    """
    global _IS_CONFIGURED
    
    if not _IS_CONFIGURED:
        _configure_root_logger(log_level, log_file, enable_console)
        _IS_CONFIGURED = True
    
    logger_name = name or "download_image"
    return logging.getLogger(logger_name)


def reset_logging() -> None:
    """
    Reset logging configuration.
    Useful for testing or when reloading configuration.
    """
    global _IS_CONFIGURED
    
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    _IS_CONFIGURED = False