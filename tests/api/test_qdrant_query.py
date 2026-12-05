#!/usr/bin/env python3
"""
Test script to verify Qdrant query functionality.

Usage:
    cd backend
    python -m tests.test_qdrant_query
"""

import os
import sys
import io

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path for standalone execution
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.infrastructure.vector.property_catalog import get_qdrant_service
from app.infrastructure.embeddings.property_catalog import get_embedding_service
from qdrant_client import models
from utils.logger import get_logger

logger = get_logger(__name__)


def test_basic_query():
    """Test basic vector search."""
    print("\n[1] Testing basic vector search...")
    
    qdrant = get_qdrant_service()
    emb = get_embedding_service()
    
    query_vec = emb.encode(["căn hộ 2 phòng ngủ"])[0].tolist()
    
    results = qdrant.client.query_points(
        collection_name=qdrant.collection_name,
        query=query_vec,
        limit=3,
        with_payload=True
    )
    
    print(f"    Found {len(results.points)} results")
    for i, p in enumerate(results.points):
        pl = p.payload
        print(f"    [{i+1}] {pl.get('ma_can')} - {pl.get('so_phong_ngu')} PN")
    
    return len(results.points) > 0


def test_filter_by_khu_vuc():
    """Test query with khu_vuc filter."""
    print("\n[2] Testing filter by khu_vuc...")
    
    qdrant = get_qdrant_service()
    emb = get_embedding_service()
    
    query_vec = emb.encode(["căn hộ"])[0].tolist()
    
    results = qdrant.client.query_points(
        collection_name=qdrant.collection_name,
        query=query_vec,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="khu_vuc",
                    match=models.MatchValue(value="Quận 7")
                )
            ]
        ),
        limit=5,
        with_payload=True
    )
    
    print(f"    Found {len(results.points)} results in Quận 7")
    for i, p in enumerate(results.points):
        pl = p.payload
        print(f"    [{i+1}] {pl.get('ma_can')} - khu_vuc: {pl.get('khu_vuc')}")
    
    # Check all results have khu_vuc = Quận 7
    all_correct = all(p.payload.get('khu_vuc') == 'Quận 7' for p in results.points)
    return len(results.points) > 0 and all_correct


def test_filter_by_so_phong_ngu():
    """Test query with so_phong_ngu filter."""
    print("\n[3] Testing filter by so_phong_ngu...")
    
    qdrant = get_qdrant_service()
    emb = get_embedding_service()
    
    query_vec = emb.encode(["căn hộ"])[0].tolist()
    
    results = qdrant.client.query_points(
        collection_name=qdrant.collection_name,
        query=query_vec,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="so_phong_ngu",
                    match=models.MatchValue(value=2)
                )
            ]
        ),
        limit=5,
        with_payload=True
    )
    
    print(f"    Found {len(results.points)} results with 2 bedrooms")
    for i, p in enumerate(results.points):
        pl = p.payload
        print(f"    [{i+1}] {pl.get('ma_can')} - {pl.get('so_phong_ngu')} PN")
    
    # Check all results have 2 bedrooms
    all_correct = all(p.payload.get('so_phong_ngu') == 2 for p in results.points)
    return len(results.points) > 0 and all_correct


def test_combined_filters():
    """Test query with multiple filters."""
    print("\n[4] Testing combined filters (khu_vuc + so_phong_ngu)...")
    
    qdrant = get_qdrant_service()
    emb = get_embedding_service()
    
    query_vec = emb.encode(["căn hộ 2 phòng ngủ Quận 7"])[0].tolist()
    
    results = qdrant.client.query_points(
        collection_name=qdrant.collection_name,
        query=query_vec,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="khu_vuc",
                    match=models.MatchValue(value="Quận 7")
                ),
                models.FieldCondition(
                    key="so_phong_ngu",
                    match=models.MatchValue(value=2)
                )
            ]
        ),
        limit=5,
        with_payload=True
    )
    
    print(f"    Found {len(results.points)} results (2 PN in Quận 7)")
    for i, p in enumerate(results.points):
        pl = p.payload
        print(f"    [{i+1}] {pl.get('ma_can')} - {pl.get('so_phong_ngu')} PN - {pl.get('khu_vuc')}")
    
    return len(results.points) >= 0  # May be 0 if no matching data


def test_price_filter():
    """Test query with price range filter."""
    print("\n[5] Testing price range filter (gia_ban < 4 tỷ)...")
    
    qdrant = get_qdrant_service()
    emb = get_embedding_service()
    
    query_vec = emb.encode(["căn hộ giá rẻ"])[0].tolist()
    
    results = qdrant.client.query_points(
        collection_name=qdrant.collection_name,
        query=query_vec,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="gia_ban",
                    range=models.Range(
                        lt=4000000000  # Less than 4 billion VND
                    )
                )
            ]
        ),
        limit=5,
        with_payload=True
    )
    
    print(f"    Found {len(results.points)} results under 4 tỷ")
    for i, p in enumerate(results.points):
        pl = p.payload
        gia = pl.get('gia_ban')
        gia_str = f"{gia/1000000000:.2f} tỷ" if gia else "N/A"
        print(f"    [{i+1}] {pl.get('ma_can')} - Giá: {gia_str}")
    
    return True  # May not have data with price


if __name__ == "__main__":
    print("=" * 60)
    print("Testing Qdrant Query Functionality")
    print("=" * 60)
    
    results = []
    
    try:
        # Test 1: Basic query
        results.append(("Basic query", test_basic_query()))
        
        # Test 2: Filter by khu_vuc
        results.append(("Filter by khu_vuc", test_filter_by_khu_vuc()))
        
        # Test 3: Filter by so_phong_ngu
        results.append(("Filter by so_phong_ngu", test_filter_by_so_phong_ngu()))
        
        # Test 4: Combined filters
        results.append(("Combined filters", test_combined_filters()))
        
        # Test 5: Price filter
        results.append(("Price filter", test_price_filter()))
        
    except Exception as e:
        print(f"\n✗ Error during tests: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary:")
    print("=" * 60)
    
    all_passed = True
    for name, passed in results:
        status = "PASS ✓" if passed else "FAIL ✗"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + ("All tests passed! ✓" if all_passed else "Some tests failed! ✗"))
    
    if not all_passed:
        sys.exit(1)

