
import os
import sys
import asyncio
import logging

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from app.services.apartment_service import apartment_service

def debug_import():
    # Find the latest JSON file
    upload_dir = os.path.join("upload", "2026", "01", "20")
    files = [f for f in os.listdir(upload_dir) if f.endswith(".json")]
    if not files:
        print("No JSON files found in upload/2026/01/20")
        return

    # Sort by time
    latest_file = sorted(files)[-1]
    full_path = os.path.join(upload_dir, latest_file)
    print(f"Attempting to import: {full_path}")
    
    try:
        result = apartment_service.import_from_json(full_path)
        print("Import Result:", result)
    except Exception as e:
        print("IMPORT ERROR:", e)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_import()
