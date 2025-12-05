"""
Optimized Google Sheets service with caching and batch operations.
"""
from pathlib import Path
from typing import List, Set, Tuple, Optional
from functools import lru_cache

from google.oauth2 import service_account
from googleapiclient.discovery import build, Resource
from googleapiclient.errors import HttpError

from src.domain.models import Product, DownloadResult
from src.logging.logger_setup import setup_logger

logger = setup_logger(__name__)


class SheetService:
    """
    Service for interacting with Google Sheets API.
    Handles reading products and writing results efficiently.
    """
    
    SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
    OUTPUT_HEADER = ['Platform', 'Product ID', 'Folder Path']
    
    def __init__(self, credentials_file: str):
        """
        Initialize Google Sheets service.
        
        Args:
            credentials_file: Path to service account JSON credentials
            
        Raises:
            FileNotFoundError: If credentials file doesn't exist
            ValueError: If credentials are invalid
        """
        creds_path = Path(credentials_file)
        if not creds_path.exists():
            raise FileNotFoundError(
                f"Credentials file not found: {credentials_file}"
            )
        
        try:
            credentials = service_account.Credentials.from_service_account_file(
                str(creds_path),
                scopes=self.SCOPES
            )
            self.service: Resource = build('sheets', 'v4', credentials=credentials)
            logger.debug("Google Sheets service initialized successfully")
        except Exception as e:
            raise ValueError(f"Failed to initialize Google Sheets service: {e}")
    
    def read_products(
        self,
        sheet_id: str,
        gid: str,
        column_map
    ) -> List[Product]:
        """
        Read and parse products from input sheet.
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
            column_map: ColumnMap with column indices
            
        Returns:
            List of valid Product objects
        """
        try:
            range_name = self._get_range_for_gid(sheet_id, gid)
            logger.debug(f"Reading from range: {range_name}")
            
            result = self.service.spreadsheets().values().get(
                spreadsheetId=sheet_id,
                range=range_name
            ).execute()
            
            values = result.get('values', [])
            
            if not values:
                logger.warning("No data found in input sheet")
                return []
            
            # Skip header row and parse products
            products = []
            errors = []
            
            for row_idx, row in enumerate(values[1:], start=2):
                try:
                    product = self._parse_product_row(row, column_map)
                    if product:
                        products.append(product)
                except Exception as e:
                    errors.append(f"Row {row_idx}: {e}")
            
            if errors:
                logger.warning(f"Skipped {len(errors)} invalid rows:")
                for error in errors[:5]:  # Show first 5 errors
                    logger.warning(f"  • {error}")
                if len(errors) > 5:
                    logger.warning(f"  ... and {len(errors) - 5} more")
            
            logger.debug(f"Successfully parsed {len(products)} products")
            return products
            
        except HttpError as e:
            logger.error(f"HTTP error reading sheet: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error reading products: {e}")
            raise
    
    def _parse_product_row(
        self,
        row: List[str],
        column_map
    ) -> Optional[Product]:
        """
        Parse a single row into a Product object.
        
        Args:
            row: List of cell values
            column_map: ColumnMap with column indices
            
        Returns:
            Product object if valid, None if invalid
        """
        platform = self._get_cell_value(row, column_map.platform).strip()
        product_id = self._get_cell_value(row, column_map.product_id).strip()
        image_links = self._get_cell_value(row, column_map.image_links).strip()
        
        # Skip rows with missing required fields
        if not platform or not product_id:
            return None
        
        # Parse semicolon-separated URLs
        urls = [
            url.strip()
            for url in image_links.split(';')
            if url.strip()
        ]
        
        if not urls:
            logger.debug(f"Skipping {platform}-{product_id}: no image URLs")
            return None
        
        return Product(
            platform=platform,
            product_id=product_id,
            image_urls=urls
        )
    
    def read_processed_ids(
        self,
        sheet_id: str,
        gid: str
    ) -> Set[Tuple[str, str]]:
        """
        Read already processed product IDs from output sheet.
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
            
        Returns:
            Set of (platform, product_id) tuples
        """
        try:
            range_name = self._get_range_for_gid(sheet_id, gid)
            result = self.service.spreadsheets().values().get(
                spreadsheetId=sheet_id,
                range=range_name
            ).execute()
            
            values = result.get('values', [])
            
            if not values or len(values) <= 1:
                return set()
            
            # Parse processed IDs (skip header)
            processed = set()
            for row in values[1:]:
                if len(row) >= 2:
                    platform = row[0].strip()
                    product_id = row[1].strip()
                    if platform and product_id:
                        processed.add((platform, product_id))
            
            logger.debug(f"Found {len(processed)} already processed products")
            return processed
            
        except HttpError as e:
            logger.warning(f"Could not read processed IDs: {e}")
            return set()
    
    def ensure_output_header(self, sheet_id: str, gid: str) -> None:
        """
        Ensure output sheet has proper header row.
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
        """
        try:
            sheet_name = self._get_sheet_name(sheet_id, gid)
            range_name = f"{sheet_name}!A1:C1"
            
            result = self.service.spreadsheets().values().get(
                spreadsheetId=sheet_id,
                range=range_name
            ).execute()
            
            values = result.get('values', [])
            
            # Create header if missing
            if not values or not values[0]:
                self.service.spreadsheets().values().update(
                    spreadsheetId=sheet_id,
                    range=range_name,
                    valueInputOption='RAW',
                    body={'values': [self.OUTPUT_HEADER]}
                ).execute()
                logger.info("Created output sheet header")
            else:
                logger.debug("Output sheet header already exists")
                
        except HttpError as e:
            logger.warning(f"Could not ensure header: {e}")
    
    def append_results(
        self,
        sheet_id: str,
        gid: str,
        results: List[DownloadResult]
    ) -> None:
        """
        Append download results to output sheet in batch.
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
            results: List of DownloadResult objects
        """
        if not results:
            logger.debug("No results to append")
            return
        
        try:
            range_name = self._get_range_for_gid(sheet_id, gid)
            
            # Convert results to rows
            values = [
                [result.platform, result.product_id, result.folder_path]
                for result in results
            ]
            
            self.service.spreadsheets().values().append(
                spreadsheetId=sheet_id,
                range=range_name,
                valueInputOption='RAW',
                insertDataOption='INSERT_ROWS',
                body={'values': values}
            ).execute()
            
            logger.debug(f"Appended {len(results)} results to output sheet")
            
        except HttpError as e:
            logger.error(f"Failed to append results: {e}")
            raise
    
    @lru_cache(maxsize=32)
    def _get_sheet_name(self, sheet_id: str, gid: str) -> str:
        """
        Get sheet name from GID (cached for performance).
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
            
        Returns:
            Sheet name
        """
        try:
            spreadsheet = self.service.spreadsheets().get(
                spreadsheetId=sheet_id
            ).execute()
            
            gid_int = int(gid)
            
            # Find sheet by GID
            for sheet in spreadsheet.get('sheets', []):
                if sheet['properties']['sheetId'] == gid_int:
                    name = sheet['properties']['title']
                    logger.debug(f"Resolved GID {gid} to sheet '{name}'")
                    return name
            
            # Fallback to first sheet
            if spreadsheet.get('sheets'):
                fallback = spreadsheet['sheets'][0]['properties']['title']
                logger.warning(
                    f"GID {gid} not found, using first sheet '{fallback}'"
                )
                return fallback
            
            return "Sheet1"
            
        except Exception as e:
            logger.warning(f"Error resolving GID {gid}: {e}")
            return "Sheet1"
    
    def _get_range_for_gid(self, sheet_id: str, gid: str) -> str:
        """
        Get full range notation for a GID.
        
        Args:
            sheet_id: Google Sheet ID
            gid: Sheet GID (tab identifier)
            
        Returns:
            Range notation (e.g., "Sheet1!A:Z")
        """
        sheet_name = self._get_sheet_name(sheet_id, gid)
        return f"{sheet_name}!A:Z"
    
    def _get_cell_value(
        self,
        row: List[str],
        col_index: int,
        default: str = ""
    ) -> str:
        """
        Get cell value by 1-based column index.
        
        Args:
            row: List of cell values
            col_index: 1-based column index (1=A, 2=B, etc.)
            default: Default value if cell is empty
            
        Returns:
            Cell value as string
        """
        array_index = col_index - 1  # Convert to 0-based
        
        if array_index < 0 or array_index >= len(row):
            return default
        
        value = row[array_index]
        return str(value) if value is not None else default