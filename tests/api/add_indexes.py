#!/usr/bin/env python3
"""
Script to add missing indexes to existing Qdrant collection.
Run this after updating qdrant_service.py with new indexes.

Usage:
    cd backend
    python -m tests.add_indexes
"""

import os
import sys
from dotenv import load_dotenv

# Add backend to path for standalone execution
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.infrastructure.vector.property_catalog import get_qdrant_service
from utils.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


def main():
    """Add missing indexes to Qdrant collection."""
    collection_name = os.getenv("QDRANT_COLLECTION", "real_estate_ai")

    print("=" * 60)
    print(f"Adding indexes to collection: {collection_name}")
    print("=" * 60)

    try:
        qdrant_service = get_qdrant_service()
        qdrant_service.add_missing_indexes(collection_name)
        
        print("\n✓ Successfully added missing indexes!")
        logger.info("Successfully added missing indexes!")

    except Exception as e:
        print(f"\n✗ Failed to add indexes: {e}")
        logger.error(f"Failed to add indexes: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()








