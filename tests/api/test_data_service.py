#!/usr/bin/env python3
"""
Unit tests for DataService - Excel processing and data conversion.

Usage:
    cd backend
    python -m tests.test_data_service
"""

import os
import sys
import io
import json
import tempfile
from pathlib import Path

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.application.property.importing.data_service import DataService


class TestDataService:
    """Test cases for DataService."""

    def __init__(self):
        self.data_service = DataService(upload_dir=tempfile.mkdtemp())
        self.results = []

    def test_convert_price_simple(self):
        """Test price conversion: simple number → VND."""
        test_cases = [
            (4000, 4_000_000_000),      # 4000 triệu = 4 tỷ
            (3.5, 3_500_000),            # 3.5 triệu
            (100, 100_000_000),          # 100 triệu
        ]
        
        for input_val, expected in test_cases:
            result = self.data_service._convert_price(input_val)
            if result != expected:
                return False, f"Expected {expected}, got {result} for input {input_val}"
        
        return True, "All simple price conversions passed"

    def test_convert_price_string(self):
        """Test price conversion: string → VND."""
        test_cases = [
            ("3900", 3_900_000_000),
            ("8,5", 8_500_000),
            ("2.5 tỷ", 2_500_000_000),
        ]
        
        for input_val, expected in test_cases:
            result = self.data_service._convert_price(input_val)
            if result != expected:
                return False, f"Expected {expected}, got {result} for input '{input_val}'"
        
        return True, "All string price conversions passed"

    def test_convert_price_range(self):
        """Test price conversion: range → max value (simple int, not dict)."""
        test_cases = [
            ("15-16", 16_000_000),       # Range: take max
            ("3.5-4", 4_000_000),
        ]
        
        for input_val, expected in test_cases:
            result = self.data_service._convert_price(input_val)
            # Should be int, not dict
            if isinstance(result, dict):
                return False, f"Expected int, got dict for input '{input_val}'"
            if result != expected:
                return False, f"Expected {expected}, got {result} for input '{input_val}'"
        
        return True, "Price range returns simple int (max value)"

    def test_convert_area(self):
        """Test area conversion: string → float."""
        test_cases = [
            ("55,5 m2", 55.5),
            ("71.9", 71.9),
            (62, 62.0),
        ]
        
        for input_val, expected in test_cases:
            result = self.data_service._convert_area(input_val)
            if result != expected:
                return False, f"Expected {expected}, got {result} for input '{input_val}'"
        
        return True, "All area conversions passed"

    def test_detect_columns(self):
        """Test column name detection/mapping."""
        test_columns = [
            "MÃ CĂN",
            "DIỆN TÍCH", 
            "GIÁ BÁN (TRIỆU)",
            "SỐ PHÒNG NGỦ",
            "KHU VỰC",
        ]
        
        mapping = self.data_service._detect_columns(test_columns)
        
        expected_mapping = {
            "MÃ CĂN": "ma_can",
            "DIỆN TÍCH": "dien_tich",
            "GIÁ BÁN (TRIỆU)": "gia_ban",
            "SỐ PHÒNG NGỦ": "so_phong_ngu",
            "KHU VỰC": "khu_vuc",
        }
        
        for col, expected_field in expected_mapping.items():
            if mapping.get(col) != expected_field:
                return False, f"Column '{col}' mapped to '{mapping.get(col)}', expected '{expected_field}'"
        
        return True, "Column detection passed"

    def test_extract_from_ma_can(self):
        """Test extraction of toa/tang/can from ma_can."""
        test_cases = [
            ("SKY-2.03", {"toa": "SKY", "tang": 2, "can": 3}),
            ("B3.12.17", {"toa": "B3", "tang": 12, "can": 17}),
            ("M1.05.01", {"toa": "M1", "tang": 5, "can": 1}),
        ]
        
        for ma_can, expected in test_cases:
            result = self.data_service._extract_from_ma_can(ma_can)
            for key, value in expected.items():
                if result.get(key) != value:
                    return False, f"For '{ma_can}', expected {key}={value}, got {result.get(key)}"
        
        return True, "ma_can extraction passed"

    def test_extract_rooms_from_loai_phong(self):
        """Test extraction of room count from loai_phong string."""
        test_cases = [
            ("2PN + 1 WC", (2, 1)),
            ("1 PN+", (1, None)),
            ("3PN", (3, None)),
            ("2 PN + 2WC", (2, 2)),
        ]
        
        for loai_phong, expected in test_cases:
            result = self.data_service._extract_rooms_from_loai_phong(loai_phong)
            if result != expected:
                return False, f"For '{loai_phong}', expected {expected}, got {result}"
        
        return True, "Room extraction passed"

    def run_all_tests(self):
        """Run all tests and collect results."""
        tests = [
            ("Price conversion (simple)", self.test_convert_price_simple),
            ("Price conversion (string)", self.test_convert_price_string),
            ("Price conversion (range→int)", self.test_convert_price_range),
            ("Area conversion", self.test_convert_area),
            ("Column detection", self.test_detect_columns),
            ("ma_can extraction", self.test_extract_from_ma_can),
            ("Room extraction", self.test_extract_rooms_from_loai_phong),
        ]
        
        for name, test_func in tests:
            try:
                passed, message = test_func()
                self.results.append((name, passed, message))
            except Exception as e:
                self.results.append((name, False, str(e)))
        
        return self.results


def main():
    print("=" * 60)
    print("Testing DataService")
    print("=" * 60)
    
    test_suite = TestDataService()
    results = test_suite.run_all_tests()
    
    print("\nTest Results:")
    print("-" * 60)
    
    all_passed = True
    for name, passed, message in results:
        status = "PASS ✓" if passed else "FAIL ✗"
        print(f"  {name}: {status}")
        if not passed:
            print(f"    → {message}")
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("All DataService tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    main()








