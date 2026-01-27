
import unittest
import sys
import os

# Add backend to path so we can import app modules
# Assumes this script is run from backend/ or root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.apartment_service import apartment_service
from app.models.apartment import Apartment
from app.core.database import SessionLocal
from app.agents.tools.search_tools import search_listings

class TestSearchFlow(unittest.TestCase):
    """
    Test plan for Apartment Search
    
    Scenario: User looks for "apartment price 2 billion, 2 bedrooms"
    Mapped args: price_max=2000000000, bedrooms=2
    """
    
    def setUp(self):
        """Setup temporary test data"""
        self.db = SessionLocal()
        self.created_ids = []
        
        # 1. Matching Apartment (2 tỷ, 2PN)
        self.match_apt = Apartment(
            ma_can="TEST_MATCH_001",
            du_an="Test Project A",
            gia_ban=2000000000,
            so_phong_ngu=2,
            dien_tich=70.0,
            khu_vuc="Test District",
            nhu_cau="Bán"
        )
        
        # 2. Non-matching (Too expensive)
        self.expensive_apt = Apartment(
            ma_can="TEST_FAIL_PRICE",
            du_an="Test Project B",
            gia_ban=5000000000,
            so_phong_ngu=2,
            dien_tich=70.0,
            khu_vuc="Test District",
            nhu_cau="Bán"
        )
        
        # 3. Non-matching (Wrong bedroom count)
        self.wrong_room_apt = Apartment(
            ma_can="TEST_FAIL_ROOM",
            du_an="Test Project C",
            gia_ban=1900000000,
            so_phong_ngu=1,
            dien_tich=50.0,
            khu_vuc="Test District",
            nhu_cau="Bán"
        )
        
        # Add to DB
        self.db.add(self.match_apt)
        self.db.add(self.expensive_apt)
        self.db.add(self.wrong_room_apt)
        self.db.commit()
        
        # Save IDs for cleanup
        self.created_ids = [self.match_apt.id, self.expensive_apt.id, self.wrong_room_apt.id]

    def tearDown(self):
        """Clean up test data"""
        try:
            self.db.query(Apartment).filter(Apartment.id.in_(self.created_ids)).delete(synchronize_session=False)
            self.db.commit()
        except Exception as e:
            print(f"Cleanup failed: {e}")
        finally:
            self.db.close()

    def test_search_logic_service(self):
        """Test Service Logic: 2 billion, 2 bedrooms in Test District"""
        results = apartment_service.search_apartments(
            so_phong_ngu=2,
            gia_ban_max=2000000000,  # 2 billion
            khu_vuc="Test District" # Filter to isolate test data
        )
        
        # Validation
        found_codes = [a.ma_can for a in results]
        
        # Should find matching
        self.assertIn("TEST_MATCH_001", found_codes, "Should find the matching apartment")
        
        # Should NOT find expensive one
        self.assertNotIn("TEST_FAIL_PRICE", found_codes, "Should exclude apartments > 2 billion")
        
        # Should NOT find wrong room count
        self.assertNotIn("TEST_FAIL_ROOM", found_codes, "Should exclude apartments with wrong bedroom count")

    def test_search_tool_output(self):
        """Test Search Tool Output Formatting"""
        # For LangChain @tool, use .invoke() with a dict or .func() for direct call
        # .invite expects a dict of arguments
        args = {
            "query": "test query",
            "price_max": 2000000000,
            "bedrooms": 2,
            "area_min": None,
            "district": "Test District"
        }
        
        # We can also access the raw function via .func if available which is easier for unit testing
        # but invoke is closer to real usage.
        try:
            output = search_listings.invoke(args)
        except Exception:
            # Fallback for older versions or if invoke fails context
            output = search_listings.func(**args)
            
        print(f"Tool Output: {output}")
        
        # Verify output string contains the matching project
        # Note: If search fails, output might be "Không tìm thấy..."
        
        self.assertIn("Test Project A", output)
        self.assertIn("TEST_MATCH_001", output)
        self.assertIn("2.00 tỷ", output) # Formatting check matches 2.00 tỷ
        
        # Verify negative cases
        self.assertNotIn("Test Project B", output) 
        self.assertNotIn("Test Project C", output)

if __name__ == '__main__':
    unittest.main()
