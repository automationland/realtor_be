"""
Test Script - Verify PostgreSQL integration
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.apartment_service import apartment_service
from app.agents.tools.search_tools import search_listings

def test_database_connection():
    """Test database connection and count"""
    print("="*60)
    print("TEST 1: Database Connection")
    print("="*60)
    
    try:
        count = apartment_service.count_apartments()
        print("✓ Database connected successfully!")
        print(f"✓ Total apartments in database: {count}")
        return True
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        return False


def test_search_service():
    """Test apartment search service"""
    print("\n" + "="*60)
    print("TEST 2: Search Service")
    print("="*60)
    
    try:
        # Test 1: Search by district
        print("\nTest 2.1: Search by district (Quận 7)")
        results = apartment_service.search_apartments(khu_vuc="Quận 7", limit=3)
        print(f"✓ Found {len(results)} apartments in Quận 7")
        for apt in results[:2]:
            print(f"  - {apt.ma_can}: {apt.so_phong_ngu}PN, {apt.dien_tich}m2")
        
        # Test 2: Search by bedrooms
        print("\nTest 2.2: Search by bedrooms (2PN)")
        results = apartment_service.search_apartments(so_phong_ngu=2, limit=3)
        print(f"✓ Found {len(results)} apartments with 2 bedrooms")
        
        # Test 3: Search by price
        print("\nTest 2.3: Search by price (< 3 tỷ)")
        results = apartment_service.search_apartments(gia_ban_max=3000000000, limit=3)
        print(f"✓ Found {len(results)} apartments under 3 tỷ")
        for apt in results[:2]:
            if apt.gia_ban:
                print(f"  - {apt.ma_can}: {apt.gia_ban/1000000000:.2f} tỷ")
        
        # Test 4: Combined filters
        print("\nTest 2.4: Combined filters (Quận 7, 2PN, < 4 tỷ)")
        results = apartment_service.search_apartments(
            khu_vuc="Quận 7",
            so_phong_ngu=2,
            gia_ban_max=4000000000,
            limit=5
        )
        print(f"✓ Found {len(results)} apartments matching all criteria")
        
        return True
    except Exception as e:
        print(f"✗ Search service failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_search_tool():
    """Test LangChain search tool"""
    print("\n" + "="*60)
    print("TEST 3: LangChain Search Tool")
    print("="*60)
    
    try:
        # Test search tool
        print("\nTest 3.1: Search tool with filters")
        result = search_listings(
            query="Tìm căn hộ 2 phòng ngủ",
            district="Quận 7",
            bedrooms=2,
            price_max=4000000000
        )
        print("✓ Search tool executed successfully!")
        print("\nTool output:")
        print(result)
        
        return True
    except Exception as e:
        print(f"✗ Search tool failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_get_apartment():
    """Test get specific apartment"""
    print("\n" + "="*60)
    print("TEST 4: Get Specific Apartment")
    print("="*60)
    
    try:
        # Get first apartment
        apt = apartment_service.get_apartment_by_ma_can("SKY-2.04")
        if apt:
            print(f"✓ Found apartment: {apt.ma_can}")
            print(f"  - Tòa: {apt.toa}, Tầng: {apt.tang}")
            print(f"  - Phòng ngủ: {apt.so_phong_ngu}, Diện tích: {apt.dien_tich}m2")
            print(f"  - Khu vực: {apt.khu_vuc}")
            if apt.gia_ban:
                print(f"  - Giá: {apt.gia_ban/1000000000:.2f} tỷ")
            return True
        else:
            print("✗ Apartment not found")
            return False
    except Exception as e:
        print(f"✗ Get apartment failed: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "🚀 " + "="*58)
    print("PostgreSQL Integration Test Suite")
    print("="*60 + "\n")
    
    results = []
    
    # Run tests
    results.append(("Database Connection", test_database_connection()))
    results.append(("Search Service", test_search_service()))
    results.append(("LangChain Tool", test_search_tool()))
    results.append(("Get Apartment", test_get_apartment()))
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name:.<40} {status}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print("="*60)
    print(f"Total: {passed}/{total} tests passed")
    print("="*60)
    
    if passed == total:
        print("\n🎉 All tests passed! PostgreSQL integration is working!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Please check the errors above.")


if __name__ == "__main__":
    main()
