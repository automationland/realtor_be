#!/usr/bin/env python3
"""
Test script to verify khu_vuc field derivation and indexing.

Usage:
    cd backend
    python -m tests.test_khu_vuc
"""

import os
import sys
import io
import json
import tempfile

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path for standalone execution
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.infrastructure.vector.property_catalog import get_qdrant_service
from utils.logger import get_logger

logger = get_logger(__name__)


def test_khu_vuc_enrichment():
    """Test khu_vuc field derivation from filename and du_an."""
    logger.info("Testing khu_vuc field derivation...")

    # Create test data
    test_data = {
        "source_file": "AL_Q7Riverside_database.xlsx",
        "data": [
            {
                "ma_can": "A1.01.01",
                "toa": "A1",
                "tang": "1",
                "so_phong_ngu": 2,
                "dien_tich": 70.5,
                "gia_ban": 3000000000,
                "du_an": "Q7 Riverside"
            }
        ]
    }

    qdrant = get_qdrant_service()

    # Test enrichment
    record = test_data["data"][0]
    enriched = qdrant._enrich_record_with_location(record, test_data)

    logger.info("Original record: ma_can=A1.01.01, du_an=Q7 Riverside")
    logger.info(f"khu_vuc derived: {enriched.get('khu_vuc')}")

    return enriched.get('khu_vuc') == 'Quận 7'


def test_preserve_existing_khu_vuc():
    """Test that existing khu_vuc is preserved and not overwritten."""
    logger.info("Testing that existing khu_vuc is preserved...")

    # Create test data with existing khu_vuc
    test_data = {
        "source_file": "some_random_file.xlsx",
        "data": [
            {
                "ma_can": "TEST-01",
                "khu_vuc": "Quận 9",  # Already has khu_vuc
                "so_phong_ngu": 2,
            }
        ]
    }

    qdrant = get_qdrant_service()

    # Test enrichment - should preserve existing value
    record = test_data["data"][0]
    enriched = qdrant._enrich_record_with_location(record, test_data)

    logger.info(f"Original khu_vuc: Quận 9")
    logger.info(f"Enriched khu_vuc: {enriched.get('khu_vuc')}")

    return enriched.get('khu_vuc') == 'Quận 9'


def test_upload_with_khu_vuc():
    """Test uploading data with khu_vuc field."""
    logger.info("Testing upload with khu_vuc field...")

    # Create test JSON file
    test_data = {
        "source_file": "test_q7_data.json",
        "data": [
            {
                "ma_can": "TEST-A1.01.01",
                "toa": "A1",
                "tang": "1",
                "so_phong_ngu": 2,
                "dien_tich": 70.5,
                "gia_ban": 3000000000,
                "du_an": "Q7 Riverside Test"
            },
            {
                "ma_can": "TEST-B2.02.02",
                "toa": "B2",
                "tang": "2",
                "so_phong_ngu": 3,
                "dien_tich": 85.0,
                "gia_ban": 4500000000,
                "du_an": "Thủ Đức Sky Test"
            }
        ]
    }

    # Write to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f, indent=2)
        temp_file = f.name

    try:
        qdrant = get_qdrant_service()

        # Upload test data
        result = qdrant.upload_from_json(temp_file, collection_name="real_estate_ai")

        logger.info(f"Upload result: {result}")

        if result.get('success'):
            logger.info("Successfully uploaded test data with khu_vuc field")
            return True
        else:
            logger.error(f"Upload failed: {result.get('error')}")
            return False

    finally:
        # Cleanup temp file
        os.unlink(temp_file)


if __name__ == "__main__":
    print("=" * 60)
    print("Testing khu_vuc field implementation")
    print("=" * 60)

    results = []

    # Test 1: Enrichment from filename/du_an
    enrichment_ok = test_khu_vuc_enrichment()
    results.append(("Khu_vuc enrichment (derive)", enrichment_ok))
    print(f"\n[1] Khu_vuc enrichment (derive): {'PASS ✓' if enrichment_ok else 'FAIL ✗'}")

    # Test 2: Preserve existing khu_vuc
    preserve_ok = test_preserve_existing_khu_vuc()
    results.append(("Khu_vuc preservation", preserve_ok))
    print(f"[2] Khu_vuc preservation: {'PASS ✓' if preserve_ok else 'FAIL ✗'}")

    # Test 3: Upload with khu_vuc
    upload_ok = test_upload_with_khu_vuc()
    results.append(("Khu_vuc upload", upload_ok))
    print(f"[3] Khu_vuc upload: {'PASS ✓' if upload_ok else 'FAIL ✗'}")

    # Summary
    print("\n" + "=" * 60)
    all_passed = all(r[1] for r in results)
    if all_passed:
        print("All tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        for name, passed in results:
            if not passed:
                print(f"  - {name}: FAILED")
        sys.exit(1)

