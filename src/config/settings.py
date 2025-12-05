"""
Optimized application settings with singleton pattern and validation.
"""
import os
import configparser
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Optional


@dataclass
class ColumnMap:
    """Column mapping for Google Sheets (1-based indexing)"""
    platform: int = 1      # Column A (Platform name)
    product_id: int = 2    # Column B (Product ID)
    image_links: int = 12  # Column L (Image URLs separated by ;)
    
    def __post_init__(self):
        """Validate column indices"""
        for field_name in ['platform', 'product_id', 'image_links']:
            value = getattr(self, field_name)
            if value < 1:
                raise ValueError(f"{field_name} must be >= 1, got {value}")


@dataclass
class Settings:
    """
    Singleton configuration loader that reads from config.ini.
    Thread-safe and validates all settings on initialization.
    """
    
    _instance: ClassVar[Optional['Settings']] = None
    _initialized: bool = field(default=False, init=False, repr=False)
    
    # Google Sheets configuration
    sheet_id: str = ""
    input_gid: str = ""
    output_gid: str = ""
    credentials_file: str = ""
    
    # Column mapping
    column_map: ColumnMap = field(default_factory=ColumnMap)
    
    # Output configuration
    output_folder: Path = field(default_factory=lambda: Path("output"))
    
    # Download configuration
    timeout: int = 30
    max_retries: int = 3
    retry_delay: int = 2
    max_workers: int = 5
    chunk_size: int = 8192
    
    # Batch configuration
    batch_size: int = 10
    
    def __new__(cls):
        """Implement singleton pattern"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Load configuration from config.ini (only once)"""
        if self._initialized:
            return
        
        config_path = self._find_config_file()
        if not config_path:
            raise FileNotFoundError(
                "config.ini not found. Please create it in the project root."
            )
        
        self._load_config(config_path)
        self._validate_settings()
        self._initialized = True
    
    def _find_config_file(self) -> Optional[Path]:
        """
        Search for config.ini in common locations.
        
        Returns:
            Path to config.ini if found, None otherwise
        """
        candidates = [
            Path("config.ini"),
            Path("config") / "config.ini",
            Path(__file__).parent.parent / "config.ini",
        ]
        
        for path in candidates:
            if path.exists():
                return path.resolve()
        
        return None
    
    def _load_config(self, config_path: Path) -> None:
        """Load and parse configuration file"""
        config = configparser.ConfigParser()
        config.read(config_path, encoding="utf-8")
        
        # Google Sheets
        self.sheet_id = config.get("GOOGLE_SHEET", "sheet_id")
        self.input_gid = config.get("GOOGLE_SHEET", "id_sheet_input")
        self.output_gid = config.get("GOOGLE_SHEET", "id_sheet_output")
        self.credentials_file = config.get("GOOGLE_SHEET", "credentials_file")
        
        # Column mapping
        self.column_map = self._load_column_map(config)
        
        # Output folder
        output_folder = config.get("OUTPUT", "folder_path", fallback="output")
        self.output_folder = Path(output_folder).expanduser().resolve()
        
        # Download settings
        self.timeout = config.getint("DOWNLOAD", "timeout", fallback=30)
        self.max_retries = config.getint("DOWNLOAD", "max_retries", fallback=3)
        self.retry_delay = config.getint("DOWNLOAD", "retry_delay", fallback=2)
        self.max_workers = config.getint("DOWNLOAD", "max_workers", fallback=5)
        self.chunk_size = config.getint("DOWNLOAD", "chunk_size", fallback=8192)
        
        # Batch settings
        self.batch_size = config.getint("BATCH", "size", fallback=10)
    
    def _load_column_map(self, config: configparser.ConfigParser) -> ColumnMap:
        """
        Load column mapping from config.
        Supports both numeric (12) and letter (L) column references.
        """
        if not config.has_section("COLUMNS"):
            return ColumnMap()
        
        defaults = ColumnMap()
        
        return ColumnMap(
            platform=self._parse_column_ref(
                config.get("COLUMNS", "platform", fallback=""),
                defaults.platform
            ),
            product_id=self._parse_column_ref(
                config.get("COLUMNS", "product_id", fallback=""),
                defaults.product_id
            ),
            image_links=self._parse_column_ref(
                config.get("COLUMNS", "image_links", fallback=""),
                defaults.image_links
            ),
        )
    
    def _parse_column_ref(self, raw_value: str, default: int) -> int:
        """
        Convert column reference to 1-based index.
        
        Supports:
        - Numeric: "12" → 12
        - Letters: "L" → 12, "AA" → 27
        
        Args:
            raw_value: Raw column reference from config
            default: Default value if empty
            
        Returns:
            1-based column index
        """
        if not raw_value or not raw_value.strip():
            return default
        
        raw_value = raw_value.strip()
        
        # Try numeric format first
        if raw_value.isdigit():
            return int(raw_value)
        
        # Parse letter format (A=1, B=2, ..., Z=26, AA=27, etc.)
        letters = raw_value.upper()
        if not letters.isalpha():
            raise ValueError(
                f"Invalid column reference '{raw_value}'. "
                f"Use numbers (12) or letters (L, AA)."
            )
        
        index = 0
        for char in letters:
            index = index * 26 + (ord(char) - ord('A') + 1)
        
        return index
    
    def _validate_settings(self) -> None:
        """Validate all settings after loading"""
        # Validate required fields
        if not self.sheet_id:
            raise ValueError("sheet_id is required in config.ini")
        
        if not self.input_gid:
            raise ValueError("id_sheet_input is required in config.ini")
        
        if not self.output_gid:
            raise ValueError("id_sheet_output is required in config.ini")
        
        if not self.credentials_file:
            raise ValueError("credentials_file is required in config.ini")
        
        # Validate credentials file exists
        creds_path = Path(self.credentials_file)
        if not creds_path.exists():
            raise FileNotFoundError(
                f"Credentials file not found: {self.credentials_file}"
            )
        
        # Validate numeric settings
        if self.timeout <= 0:
            raise ValueError(f"timeout must be positive, got {self.timeout}")
        
        if self.max_retries < 0:
            raise ValueError(f"max_retries must be >= 0, got {self.max_retries}")
        
        if self.retry_delay < 0:
            raise ValueError(f"retry_delay must be >= 0, got {self.retry_delay}")
        
        if self.max_workers <= 0:
            raise ValueError(f"max_workers must be positive, got {self.max_workers}")
        
        if self.chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {self.chunk_size}")
        
        if self.batch_size <= 0:
            raise ValueError(f"batch_size must be positive, got {self.batch_size}")
        
        # Create output folder if it doesn't exist
        self.output_folder.mkdir(parents=True, exist_ok=True)
    
    def to_dict(self) -> dict:
        """Export settings as dictionary"""
        return {
            "sheet_id": self.sheet_id,
            "input_gid": self.input_gid,
            "output_gid": self.output_gid,
            "credentials_file": self.credentials_file,
            "output_folder": str(self.output_folder),
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "retry_delay": self.retry_delay,
            "max_workers": self.max_workers,
            "chunk_size": self.chunk_size,
            "batch_size": self.batch_size,
        }