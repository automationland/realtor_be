"""
Migration Script - Import existing JSON files to PostgreSQL
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import Base, engine
from app.services.apartment_service import apartment_service
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_tables():
    """Create all tables in database"""
    logger.info("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Tables created successfully!")


def migrate_json_files(upload_dir: str = "upload"):
    """
    Migrate all JSON files from upload directory to PostgreSQL
    
    Args:
        upload_dir: Path to upload directory
    """
    upload_path = Path(upload_dir)
    
    if not upload_path.exists():
        logger.error(f"Upload directory not found: {upload_dir}")
        return
    
    # Find all JSON files
    json_files = list(upload_path.rglob("*.json"))
    
    # Filter out index files
    json_files = [f for f in json_files if 'index' not in f.name.lower()]
    
    logger.info(f"Found {len(json_files)} JSON files to migrate")
    
    total_inserted = 0
    total_updated = 0
    total_skipped = 0
    
    for json_file in json_files:
        logger.info(f"\nProcessing: {json_file}")
        
        try:
            result = apartment_service.import_from_json(str(json_file))
            
            if result.get('success'):
                inserted = result.get('inserted', 0)
                updated = result.get('updated', 0)
                skipped = result.get('skipped', 0)
                
                total_inserted += inserted
                total_updated += updated
                total_skipped += skipped
                
                logger.info(f"✓ Success: {inserted} inserted, {updated} updated, {skipped} skipped")
            else:
                logger.error(f"✗ Failed: {result.get('error')}")
                
        except Exception as e:
            logger.error(f"✗ Error processing {json_file}: {e}")
    
    logger.info(f"\n{'='*60}")
    logger.info("Migration Summary:")
    logger.info(f"  Total files processed: {len(json_files)}")
    logger.info(f"  Total inserted: {total_inserted}")
    logger.info(f"  Total updated: {total_updated}")
    logger.info(f"  Total skipped: {total_skipped}")
    logger.info(f"{'='*60}")
    
    # Show final count
    total_count = apartment_service.count_apartments()
    logger.info(f"\nTotal apartments in database: {total_count}")


def main():
    """Main migration function"""
    logger.info("Starting migration to PostgreSQL...")
    logger.info("="*60)
    
    # Step 1: Create tables
    create_tables()
    
    # Step 2: Migrate JSON files
    migrate_json_files()
    
    logger.info("\nMigration completed!")


if __name__ == "__main__":
    main()
