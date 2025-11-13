"""
Data Service - Handle Excel file processing and JSON conversion
Optimized version with modular design and efficient processing
"""

import json
import os
import uuid
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import openpyxl
from pathlib import Path

try:
    import orjson
    HAS_ORJSON = True
except ImportError:
    HAS_ORJSON = False

# Configure logger
logger = logging.getLogger("data_service")
logger.setLevel(logging.INFO)

# Custom Exceptions
class DataServiceError(Exception):
    """Custom exception for data service errors"""
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

class DataService:
    """Service for processing Excel files and converting to JSON"""

    def __init__(self, upload_dir: str = "upload"):
        """Initialize data service with upload directory"""
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(exist_ok=True)
        self.index_file = self.upload_dir / "upload_index.json"
        self._load_index()

    def _load_index(self):
        """Load upload index from disk, rebuild if not exists or corrupted"""
        if self.index_file.exists():
            try:
                with open(self.index_file, 'r', encoding='utf-8') as f:
                    self.upload_index = json.load(f)
                logger.info(f"Loaded {len(self.upload_index)} files from index")
                
                # If index is empty but files exist, rebuild
                if not self.upload_index and self._has_excel_files():
                    logger.warning("Index is empty but Excel files exist, rebuilding...")
                    self._rebuild_index()
            except Exception as e:
                logger.warning(f"Failed to load index: {e}, rebuilding from scratch")
                self._rebuild_index()
        else:
            # No index file - scan and build initial index
            if self._has_excel_files():
                logger.info("Index file not found but Excel files exist, building initial index...")
                self._rebuild_index()
            else:
                logger.info("No index file and no Excel files, starting fresh")
                self.upload_index = {}
    
    def _has_excel_files(self) -> bool:
        """Quick check if any Excel files exist in upload directory"""
        if not self.upload_dir.exists():
            return False
        
        try:
            # Quick scan first 2 levels to check if any .xlsx/.xls files exist
            for year_entry in os.scandir(self.upload_dir):
                if year_entry.is_dir():
                    for month_entry in os.scandir(year_entry.path):
                        if month_entry.is_dir():
                            for day_entry in os.scandir(month_entry.path):
                                if day_entry.is_dir():
                                    for file_entry in os.scandir(day_entry.path):
                                        if file_entry.is_file() and file_entry.name.endswith(('.xlsx', '.xls')):
                                            return True
            return False
        except Exception:
            return False
    
    def _save_index(self):
        """Save upload index to disk"""
        try:
            with open(self.index_file, 'w', encoding='utf-8') as f:
                json.dump(self.upload_index, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save index: {e}")
    
    def _update_index(self, filename: str, file_path: str):
        """Update index with new file entry"""
        self.upload_index[filename] = file_path
        self._save_index()

    def process_excel_upload(self, file_content: bytes, filename: str) -> Dict[str, Any]:
        """
        Main entry point for Excel processing pipeline
        
        Args:
            file_content: Excel file content as bytes
            filename: Original filename
            
        Returns:
            Processing result with batch_id, json_file, preview, etc.
        """
        try:
            # ===== STEP 1: Check for existing file =====
            existing_file = self._find_existing_file(filename)
            
            if existing_file:
                logger.info(f"File '{filename}' already exists at: {existing_file}")
                logger.info("Using existing file instead of creating duplicate")
                excel_file_path = existing_file
            else:
                # Save new Excel file
                excel_file_path = self._save_excel_file(file_content, filename)
                logger.info(f"Saved new Excel file: {excel_file_path}")
                self._update_index(filename, excel_file_path)
            
            # ===== STEP 2: Process Excel to JSON =====
            batch_id = str(uuid.uuid4())
            result = self._process_excel_pipeline(excel_file_path, filename, batch_id)
            
            return result
            
        except DataServiceError as e:
            logger.error(f"Data service error: {e.message}")
            return {
                "message": f"Failed to process Excel file: {e.message}",
                "batch_id": None,
                "total_records": 0,
                "json_file": None,
                "preview": [],
                "error": e.message
            }
        except Exception as e:
            logger.error(f"Unexpected error in process_excel_upload: {e}", exc_info=True)
            return {
                "message": "Failed to process Excel file",
                "batch_id": None,
                "total_records": 0,
                "json_file": None,
                "preview": [],
                "error": str(e)
            }
    
    def _find_existing_file(self, filename: str) -> Optional[str]:
        """
        Find if Excel file with same name already exists - O(1) lookup via index
        
        Args:
            filename: Filename to search for
            
        Returns:
            Path to existing file or None
        """
        file_path = self.upload_index.get(filename)
        if file_path and Path(file_path).exists():
            return file_path
        elif file_path:
            # File was deleted, remove from index
            logger.warning(f"File {filename} in index but not on disk, removing from index")
            del self.upload_index[filename]
            self._save_index()
        return None
    
    def _save_excel_file(self, file_content: bytes, filename: str) -> str:
        """
        Save Excel file to upload/YYYY/MM/DD/DDMMYY_HHMMSS_filename.xlsx
        
        Args:
            file_content: File content as bytes
            filename: Original filename
            
        Returns:
            Path to saved file
        """
        now = datetime.now()
        
        # Create folder structure: upload/YYYY/MM/DD/
        year_folder = now.strftime("%Y")
        month_folder = now.strftime("%m")
        day_folder = now.strftime("%d")
        
        date_path = self.upload_dir / year_folder / month_folder / day_folder
        date_path.mkdir(parents=True, exist_ok=True)
        
        # Filename format: DDMMYY_HHMMSS_filename.xlsx
        date_part = now.strftime("%d%m%y")  # DDMMYY
        time_part = now.strftime("%H%M%S")  # HHMMSS
        saved_filename = f"{date_part}_{time_part}_{filename}"
        
        file_path = date_path / saved_filename
        
        # Save file
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        return str(file_path)
    
    def _find_header_row(self, file_path: str) -> Tuple[int, Optional[int]]:
        """
        Find header row containing 'STT' using openpyxl (memory efficient)
        
        Args:
            file_path: Path to Excel file
            
        Returns:
            Tuple of (header_row_index, stt_column_index)
        """
        try:
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            ws = wb.active
            
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if row:
                    for col_idx, cell in enumerate(row):
                        if cell and str(cell).strip().upper() == "STT":
                            logger.info(f"Found 'STT' header at row {i}, column {col_idx}")
                            wb.close()
                            return i, col_idx
            
            wb.close()
            logger.warning("'STT' header not found, using row 0 as header")
            return 0, None
        except Exception as e:
            logger.error(f"Error finding header row: {e}", exc_info=True)
            return 0, None
    
    def read_excel(self, file_path: str) -> Tuple[pd.DataFrame, List[str], int]:
        """
        Read Excel file once with optimized header detection
        
        Args:
            file_path: Path to Excel file
            
        Returns:
            Tuple of (DataFrame, sheet_names, header_row_index)
        """
        try:
            # Find header row efficiently
            header_row_idx, stt_col_idx = self._find_header_row(file_path)
            
            # Read Excel once with correct header
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names
            
            df = pd.read_excel(file_path, sheet_name=0, header=header_row_idx)
            
            # Remove STT column if exists
            if 'STT' in df.columns:
                df = df.drop('STT', axis=1)
                logger.info("Removed 'STT' column")
            
            # Remove empty rows and unnamed columns
            df = df.dropna(how='all')
            unnamed_cols = [col for col in df.columns if str(col).startswith('Unnamed:')]
            if unnamed_cols:
                df = df.drop(columns=unnamed_cols)
                logger.info(f"Removed {len(unnamed_cols)} unnamed columns")
            
            logger.info(f"Read Excel: {len(df)} rows, {len(df.columns)} columns")
            logger.debug(f"Columns: {df.columns.tolist()}")
            
            return df, sheets, header_row_idx
        except Exception as e:
            logger.error(f"Error reading Excel file: {e}", exc_info=True)
            raise DataServiceError(f"Failed to read Excel file: {str(e)}")
    
    def detect_columns(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        Auto-detect column mapping from Vietnamese/English to standard field names
        
        Args:
            df: DataFrame with original column names
            
        Returns:
            Dictionary mapping standard_field_name -> original_column_name
        """
        field_keywords = {
            'ma_can': ['mã căn', 'ma can', 'apartment code', 'unit code'],
            'toa': ['tòa', 'toa', 'tower', 'building', 'block'],
            'tang': ['tầng', 'tang', 'floor'],
            'can': ['căn', 'can', 'unit', 'apartment'],
            'so_phong_ngu': ['phòng ngủ', 'phong ngu', 'bedroom', 'số pn', 'pn'],
            'so_phong_wc': ['phòng wc', 'phong wc', 'toilet', 'wc', 'bathroom', 'số wc'],
            'khach_hang': ['khách hàng', 'khach hang', 'customer', 'owner', 'chủ'],
            'dien_thoai': ['điện thoại', 'dien thoai', 'phone', 'sdt', 'số điện thoại'],
            'mang_vien_thong': ['mạng viễn thông', 'mang vien thong', 'network', 'carrier', 'nhà mạng'],
            'huong': ['hướng', 'huong', 'direction', 'orientation'],
            'view': ['view', 'tầm nhìn', 'tam nhin', 'cảnh quan'],
            'dien_tich': ['diện tích', 'dien tich', 'area', 'size', 'dt', 'm2', 'm²'],
            'ngay_update': ['ngày update', 'ngay update', 'date', 'updated', 'cập nhật', 'ngày cập nhật'],
            'nhu_cau': ['nhu cầu', 'nhu cau', 'demand', 'need', 'status', 'tình trạng', 'b/t'],
            'noi_that': ['nội thất', 'noi that', 'furniture', 'furnished', 'decoration'],
            'gia_net': ['giá net', 'gia net', 'net price', 'giá gốc'],
            'gia_ban': ['giá bán', 'gia ban', 'selling price', 'sale price'],
            'gia_bao_khach': ['giá báo khách', 'gia bao khach', 'quoted price', 'customer price'],
            'gia_thue': ['giá thuê', 'gia thue', 'rental price', 'rent', 'thuê'],
            'ghi_chu': ['ghi chú', 'ghi chu', 'note', 'notes', 'remark', 'comment', 'pass'],
        }
        
        detected_mapping = {}
        for col in df.columns:
            col_clean = str(col).strip()
            col_lower = col_clean.lower()
            
            for field_name, keywords in field_keywords.items():
                if any(keyword in col_lower for keyword in keywords):
                    detected_mapping[field_name] = col_clean
                    break
        
        if detected_mapping:
            logger.info(f"Detected {len(detected_mapping)} column mappings")
            for std_name, orig_col in detected_mapping.items():
                logger.debug(f"  {orig_col} → {std_name}")
        
        return detected_mapping
    
    def normalize_and_convert(self, df: pd.DataFrame, column_mapping: Dict[str, str], 
                             batch_id: str, filename: str) -> List[Dict[str, Any]]:
        """
        Normalize column names and convert data types
        
        Args:
            df: DataFrame with original columns
            column_mapping: Mapping of standard_name -> original_column_name
            batch_id: Batch identifier
            filename: Source filename
            
        Returns:
            List of processed records
        """
        # Rename columns
        rename_map = {orig_col: std_name for std_name, orig_col in column_mapping.items()}
        if rename_map:
            df = df.rename(columns=rename_map)
            logger.info(f"Normalized {len(rename_map)} column names")
        
        # Define data types
        int_fields = ['so_phong_ngu', 'so_phong_wc', 'tang', 'can']
        float_fields = ['gia_net', 'gia_ban', 'gia_bao_khach', 'gia_thue', 'dien_tich']
        
        processed_records = []
        for idx, row in df.iterrows():
            record = {}
            
            for col in df.columns:
                value = row[col]
                
                # Handle NaN
                if pd.isna(value):
                    record[col] = None
                    continue
                
                # Convert by type
                if col in int_fields:
                    try:
                        record[col] = int(float(value))
                    except:
                        record[col] = None
                elif col in float_fields:
                    try:
                        record[col] = float(value)
                    except:
                        record[col] = None
                else:
                    # String fields
                    try:
                        record[col] = str(value).strip() if value else None
                    except:
                        record[col] = str(value)
            
            # Add metadata
            record['_id'] = f"{batch_id}_{idx}"
            record['_source_file'] = filename
            record['_processed_at'] = datetime.now().isoformat()
            
            processed_records.append(record)
        
        logger.info(f"Converted {len(processed_records)} records")
        return processed_records
    
    def save_json(self, data: Dict[str, Any], json_path: Path):
        """
        Save JSON data efficiently (uses orjson if available, else standard json)
        
        Args:
            data: JSON data to save
            json_path: Target file path
        """
        try:
            if HAS_ORJSON:
                with open(json_path, 'wb') as f:
                    f.write(orjson.dumps(data, option=orjson.OPT_INDENT_2))
                logger.info(f"Saved JSON with orjson: {json_path}")
            else:
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                logger.info(f"Saved JSON with standard json: {json_path}")
        except Exception as e:
            logger.error(f"Error saving JSON: {e}", exc_info=True)
            raise DataServiceError(f"Failed to save JSON file: {str(e)}")
    
    def _process_excel_pipeline(self, file_path: str, filename: str, batch_id: str) -> Dict[str, Any]:
        """
        Optimized Excel processing pipeline with modular steps
        
        Args:
            file_path: Path to Excel file
            filename: Original filename
            batch_id: Unique batch identifier
            
        Returns:
            Processing result dictionary
        """
        try:
            logger.info(f"Processing Excel: {filename}")
            
            # Step 1: Read Excel (once, optimized)
            df, sheets, header_row_idx = self.read_excel(file_path)
            
            # Step 2: Detect column mapping
            detected_mapping = self.detect_columns(df)
            
            # Step 3: Normalize and convert data
            processed_records = self.normalize_and_convert(df, detected_mapping, batch_id, filename)
            
            # Step 4: Prepare JSON data
            excel_path = Path(file_path)
            json_folder = excel_path.parent
            
            # Generate JSON filename
            excel_filename = excel_path.name
            file_name_parts = excel_filename.split('_', 2)
            if len(file_name_parts) >= 3:
                date_part = file_name_parts[0]
                time_part = file_name_parts[1]
                original_name = file_name_parts[2].replace('.xlsx', '').replace('.xls', '').lower()
            else:
                now = datetime.now()
                date_part = now.strftime("%d%m%y")
                time_part = now.strftime("%H%M%S")
                original_name = excel_filename.replace('.xlsx', '').replace('.xls', '').lower()
            
            json_filename = f"{date_part}_{time_part}_{original_name}.json"
            json_path = json_folder / json_filename
            
            json_data = {
                "batch_id": batch_id,
                "source_file": filename,
                "processed_at": datetime.now().isoformat(),
                "total_records": len(processed_records),
                "excel_info": {
                    "sheets": sheets,
                    "detected_mapping": detected_mapping,
                    "header_found_at_row": header_row_idx
                },
                "data": processed_records
            }
            
            # Step 5: Save JSON (optimized with orjson if available)
            self.save_json(json_data, json_path)
            
            logger.info(f"Successfully processed {filename}: {len(processed_records)} records")
            
            return {
                "message": f"Successfully processed {filename}",
                "batch_id": batch_id,
                "total_records": len(processed_records),
                "json_file": str(json_path),
                "preview": processed_records[:3],
                "error": None
            }
            
        except DataServiceError:
            raise
        except Exception as e:
            logger.error(f"Error in Excel pipeline: {e}", exc_info=True)
            raise DataServiceError(f"Failed to process Excel: {str(e)}")
    
    # Old _process_excel_to_json() method removed - replaced by modular pipeline:
    # _process_excel_pipeline(), read_excel(), detect_columns(), normalize_and_convert(), save_json()

    def validate_json_structure(self, json_data: Dict[str, Any]) -> bool:
        """Validate JSON structure for Qdrant upload"""
        required_fields = ["batch_id", "data"]
        return all(field in json_data for field in required_fields) and isinstance(json_data["data"], list)

    def get_batch_info(self, batch_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a processed batch"""
        json_path = self.output_dir / f"{batch_id}.json"
        
        if not json_path.exists():
            return None
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            return {
                "batch_id": data["batch_id"],
                "source_file": data["source_file"],
                "processed_at": data["processed_at"],
                "total_records": data["total_records"],
                "json_file": str(json_path)
            }
        except Exception:
            return None

    def cleanup_old_files(self, days: int = 7):
        """
        Clean up old uploaded Excel and JSON files - optimized with os.scandir()
        Also updates index to remove deleted files
        """
        cutoff_time = datetime.now().timestamp() - (days * 24 * 60 * 60)
        deleted_count = 0
        
        if not self.upload_dir.exists():
            logger.info("Upload directory does not exist, nothing to clean")
            return
        
        logger.info(f"Cleaning up files older than {days} days")
        
        try:
            # Use os.scandir() for better performance
            with os.scandir(self.upload_dir) as year_entries:
                for year_entry in year_entries:
                    if not year_entry.is_dir():
                        continue
                    
                    with os.scandir(year_entry.path) as month_entries:
                        for month_entry in month_entries:
                            if not month_entry.is_dir():
                                continue
                            
                            with os.scandir(month_entry.path) as day_entries:
                                for day_entry in day_entries:
                                    if not day_entry.is_dir():
                                        continue
                                    
                                    # Remove old files
                                    files_in_dir = []
                                    with os.scandir(day_entry.path) as file_entries:
                                        for file_entry in file_entries:
                                            if file_entry.is_file():
                                                stat = file_entry.stat()
                                                if stat.st_mtime < cutoff_time:
                                                    try:
                                                        os.remove(file_entry.path)
                                                        deleted_count += 1
                                                        logger.debug(f"Deleted old file: {file_entry.name}")
                                                    except Exception as e:
                                                        logger.error(f"Failed to delete {file_entry.path}: {e}")
                                                else:
                                                    files_in_dir.append(file_entry.name)
                                    
                                    # Remove empty day folder
                                    if not files_in_dir:
                                        try:
                                            os.rmdir(day_entry.path)
                                            logger.debug(f"Removed empty folder: {day_entry.path}")
                                        except OSError:
                                            pass
                            
                            # Remove empty month folder
                            try:
                                if not any(os.scandir(month_entry.path)):
                                    os.rmdir(month_entry.path)
                                    logger.debug(f"Removed empty folder: {month_entry.path}")
                            except OSError:
                                pass
                    
                    # Remove empty year folder
                    try:
                        if not any(os.scandir(year_entry.path)):
                            os.rmdir(year_entry.path)
                            logger.debug(f"Removed empty folder: {year_entry.path}")
                    except OSError:
                        pass
            
            # Rebuild index after cleanup
            logger.info(f"Deleted {deleted_count} old files, rebuilding index...")
            self._rebuild_index()
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}", exc_info=True)
    
    def _rebuild_index(self):
        """
        Rebuild upload index by scanning all Excel files
        Keeps ONLY the LATEST version of each file (by modification time)
        """
        self.upload_index = {}
        file_versions = {}  # Track multiple versions: {original_name: [(mtime, path), ...]}
        
        if not self.upload_dir.exists():
            return
        
        try:
            # Scan all Excel files
            with os.scandir(self.upload_dir) as year_entries:
                for year_entry in year_entries:
                    if not year_entry.is_dir():
                        continue
                    
                    with os.scandir(year_entry.path) as month_entries:
                        for month_entry in month_entries:
                            if not month_entry.is_dir():
                                continue
                            
                            with os.scandir(month_entry.path) as day_entries:
                                for day_entry in day_entries:
                                    if not day_entry.is_dir():
                                        continue
                                    
                                    with os.scandir(day_entry.path) as file_entries:
                                        for file_entry in file_entries:
                                            if file_entry.is_file() and file_entry.name.endswith(('.xlsx', '.xls')):
                                                # Extract original filename from format: DDMMYY_HHMMSS_originalname.xlsx
                                                parts = file_entry.name.split('_', 2)
                                                if len(parts) >= 3:
                                                    original_name = parts[2]
                                                    stat = file_entry.stat()
                                                    
                                                    # Track all versions of same file
                                                    if original_name not in file_versions:
                                                        file_versions[original_name] = []
                                                    file_versions[original_name].append((stat.st_mtime, file_entry.path))
            
            # Keep only the LATEST version of each file
            for original_name, versions in file_versions.items():
                # Sort by modification time (newest first)
                versions.sort(reverse=True, key=lambda x: x[0])
                latest_path = versions[0][1]
                self.upload_index[original_name] = latest_path
                
                # Log warning if duplicate files found
                if len(versions) > 1:
                    logger.warning(f"Found {len(versions)} versions of '{original_name}', keeping latest: {latest_path}")
                    logger.info(f"  Older versions: {[v[1] for v in versions[1:]]}")
            
            self._save_index()
            logger.info(f"Index rebuilt with {len(self.upload_index)} unique files")
        except Exception as e:
            logger.error(f"Error rebuilding index: {e}", exc_info=True)
