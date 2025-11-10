"""
Slot Extractor - Extract entities and parameters from user input

Extracts:
- so_phong_ngu: Number of bedrooms
- gia_ban: Price/price range
- huong: Direction (Đông, Tây, Nam, Bắc, etc.)
- view: View preference
- dien_tich: Area/size
- toa: Tower/building
- noi_that: Furniture/interior
"""

import re
from typing import Dict, Any, Optional

class SlotExtractor:
    """Extracts slots (entities/parameters) from user input"""
    
    def __init__(self):
        """Initialize slot extractor with patterns"""
        self.patterns = self._load_extraction_patterns()
        self.slot_types = self._define_slot_types()
    
    def _load_extraction_patterns(self) -> Dict[str, list]:
        """
        Load regex patterns for slot extraction
        
        Returns:
            Dictionary of slot names to extraction patterns
        """
        return {
            "so_phong_ngu": [
                r"(\d+)\s*(?:phòng ngủ|PN|bedroom)",
                r"(\d+)\s*PN",
            ],
            "gia_ban": [
                r"(\d+(?:\.\d+)?)\s*(?:tỷ|tỉ|ty)",
                r"giá.*?(\d+(?:\.\d+)?)",
                r"(?:dưới|trên|khoảng)\s*(\d+(?:\.\d+)?)\s*(?:tỷ|tỉ)",
            ],
            "huong": [
                r"hướng\s+(Đông|Tây|Nam|Bắc|Đông Nam|Tây Nam|Đông Bắc|Tây Bắc)",
                r"(Đông|Tây|Nam|Bắc)\s+(?:Nam|Bắc)?",
            ],
            "view": [
                r"view\s+(sông|hồ|công viên|thành phố|biển|núi)",
                r"nhìn.*?(sông|hồ|công viên|thành phố)",
            ],
            "dien_tich": [
                r"(\d+(?:\.\d+)?)\s*m2",
                r"(\d+(?:\.\d+)?)\s*(?:mét vuông|m²)",
                r"diện tích.*?(\d+(?:\.\d+)?)",
            ],
            "toa": [
                r"tòa\s+([A-Z]\d+|[A-Z]+\d*\.?\d*)",
                r"(?:Landmark|RP\d+|BS\d+|S\d+)",
            ],
        }
    
    def _define_slot_types(self) -> Dict[str, str]:
        """Define data types for each slot"""
        return {
            "so_phong_ngu": "integer",
            "gia_ban": "float_range",
            "huong": "categorical",
            "view": "categorical",
            "dien_tich": "float_range",
            "toa": "string",
            "noi_that": "categorical",
        }
    
    def extract(self, text: str, intent: str) -> Dict[str, Any]:
        """
        Extract slots from text based on intent
        
        Args:
            text: Preprocessed user input
            intent: Classified intent
            
        Returns:
            Dictionary of extracted slots
        """
        slots = {}
        
        # Extract based on patterns
        for slot_name, patterns in self.patterns.items():
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    slots[slot_name] = match.group(1) if match.groups() else match.group(0)
                    break
        
        # Intent-specific extraction logic
        if intent == "search_apartment":
            slots = self._extract_search_slots(text, slots)
        elif intent == "book_appointment":
            slots = self._extract_appointment_slots(text, slots)
        
        return slots
    
    def _extract_search_slots(self, text: str, existing_slots: Dict) -> Dict[str, Any]:
        """Extract slots specific to apartment search"""
        # TODO: Implement search-specific extraction
        # - Handle comparative terms (rẻ nhất, đắt nhất)
        # - Extract implicit requirements
        # - Handle negations
        
        return existing_slots
    
    def _extract_appointment_slots(self, text: str, existing_slots: Dict) -> Dict[str, Any]:
        """Extract slots specific to appointment booking"""
        # TODO: Implement appointment-specific extraction
        # - Extract date/time information
        # - Extract contact information
        # - Extract appointment type
        
        return existing_slots
    
    def extract_price_range(self, text: str) -> Optional[Dict[str, float]]:
        """
        Extract price range from text
        
        Examples:
        - "3 tỷ" -> {"min": 2.7, "max": 3.3}  # ±10%
        - "từ 2 đến 4 tỷ" -> {"min": 2.0, "max": 4.0}
        - "dưới 5 tỷ" -> {"max": 5.0}
        - "trên 3 tỷ" -> {"min": 3.0}
        """
        # TODO: Implement price range extraction
        return None

