"""
Script to clean up duplicate/old Excel and JSON files
Keeps only the latest version as indicated in the index
"""
import os
import sys
from pathlib import Path
import logging

sys.path.insert(0, str(Path(__file__).parent))
from services.data_service import DataService

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def cleanup_old_files():
    """Remove old file versions not in the index"""
    service = DataService(upload_dir="upload")
    
    # Get files that should be kept (from index)
    files_to_keep = set(service.upload_index.values())
    
    print("=" * 80)
    print("CLEANUP OLD/DUPLICATE FILES")
    print("=" * 80)
    print(f"\n📋 Files to KEEP (from index): {len(files_to_keep)}")
    for path in files_to_keep:
        print(f"   ✓ {path}")
    
    # Find all Excel and JSON files
    all_files = []
    upload_dir = Path("upload")
    
    for year_folder in upload_dir.iterdir():
        if not year_folder.is_dir():
            continue
        for month_folder in year_folder.iterdir():
            if not month_folder.is_dir():
                continue
            for day_folder in month_folder.iterdir():
                if not day_folder.is_dir():
                    continue
                for file_path in day_folder.iterdir():
                    if file_path.is_file() and file_path.suffix in ['.xlsx', '.xls', '.json']:
                        all_files.append(str(file_path))
    
    print(f"\n📊 Total files found: {len(all_files)}")
    
    # Extract just the filenames from index (for matching)
    excel_filenames_in_index = set()
    for path in files_to_keep:
        # Extract filename: DDMMYY_HHMMSS_originalname.xlsx
        filename = Path(path).name
        excel_filenames_in_index.add(filename)
    
    print(f"\n📌 Excel filenames to keep:")
    for fname in excel_filenames_in_index:
        print(f"   • {fname}")
    
    # Find files to delete (not in index)
    files_to_delete = []
    for file_path in all_files:
        file_name = Path(file_path).name
        
        # Check if this is an Excel file in the index
        if file_path.endswith(('.xlsx', '.xls')):
            if file_name not in excel_filenames_in_index:
                files_to_delete.append(file_path)
        
        # Check if this is a JSON file matching an old Excel
        elif file_path.endswith('.json'):
            # Get corresponding Excel filename by replacing .json with .xlsx
            # JSON: 131125_151710_al_sky89_database.json
            # Excel: 131125_151710_AL_Sky89_database.xlsx (might have different case!)
            
            # Extract timestamp prefix: DDMMYY_HHMMSS
            parts = file_name.split('_', 2)
            if len(parts) >= 3:
                date_part = parts[0]  # DDMMYY
                time_part = parts[1]  # HHMMSS
                prefix = f"{date_part}_{time_part}_"
                
                # Check if any Excel file with same prefix exists in index
                has_matching_excel = any(
                    excel_name.startswith(prefix) 
                    for excel_name in excel_filenames_in_index
                )
                
                # If no matching Excel in index, this JSON is old
                if not has_matching_excel:
                    files_to_delete.append(file_path)
    
    if not files_to_delete:
        print(f"\n✅ No old files to delete!")
        return
    
    print(f"\n🗑️  Files to DELETE (old versions): {len(files_to_delete)}")
    for path in files_to_delete:
        print(f"   ✗ {path}")
    
    # Confirm before deleting
    print(f"\n⚠️  WARNING: This will delete {len(files_to_delete)} old files!")
    confirm = input("Do you want to continue? (yes/no): ").strip().lower()
    
    if confirm != 'yes':
        print("❌ Cancelled")
        return
    
    # Delete files
    deleted_count = 0
    for file_path in files_to_delete:
        try:
            os.remove(file_path)
            logger.info(f"Deleted: {file_path}")
            deleted_count += 1
        except Exception as e:
            logger.error(f"Failed to delete {file_path}: {e}")
    
    print(f"\n✅ Cleanup complete!")
    print(f"   Deleted: {deleted_count} files")
    print(f"   Kept: {len(files_to_keep)} files")
    print("=" * 80)

if __name__ == "__main__":
    cleanup_old_files()

