"""
Test script to rebuild index and check for duplicate files
"""
import sys
import logging
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from services.data_service import DataService

# Configure logging to see output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def main():
    print("=" * 80)
    print("REBUILDING UPLOAD INDEX")
    print("=" * 80)
    
    # Initialize service (will auto-rebuild if needed)
    service = DataService(upload_dir="upload")
    
    print(f"\n📊 Current Index Status:")
    print(f"   Total unique files: {len(service.upload_index)}")
    print(f"\n📁 Files in index:")
    for filename, path in service.upload_index.items():
        print(f"   ✓ {filename}")
        print(f"     → {path}")
    
    # Force rebuild to check for duplicates
    print(f"\n🔄 Force rebuilding index to detect duplicates...")
    service._rebuild_index()
    
    print(f"\n✅ Index rebuilt!")
    print(f"   Total unique files: {len(service.upload_index)}")
    
    # Show final index
    print(f"\n📁 Final index:")
    for filename, path in service.upload_index.items():
        print(f"   ✓ {filename} → {path}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

