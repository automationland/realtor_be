"""
Normalizer - Standardize extracted slot values

Normalizes:
- Number formats (tỷ, triệu -> numeric values)
- Direction names (standardize variations)
- Unit conversions
- Categorical values
"""

from typing import Dict, Any, Optional
import json
import os

class Normalizer:
    """Normalizes extracted slot values to standard formats"""
    
    def __init__(self):
        """Initialize normalizer with mapping dictionaries"""
        self.direction_mappings = self._load_direction_mappings()
        self.property_type_mappings = self._load_property_type_mappings()
        self.unit_conversions = self._load_unit_conversions()
    
    def _load_direction_mappings(self) -> Dict[str, str]:
        """Load direction normalization mappings"""
        return {
            "đông": "Đông",
            "dong": "Đông",
            "east": "Đông",
            "tây": "Tây",
            "tay": "Tây",
            "west": "Tây",
            "nam": "Nam",
            "south": "Nam",
            "bắc": "Bắc",
            "bac": "Bắc",
            "north": "Bắc",
            "đông nam": "Đông Nam",
            "dong nam": "Đông Nam",
            "southeast": "Đông Nam",
            # Add more variations
        }
    
    def _load_property_type_mappings(self) -> Dict[str, str]:
        """Load property type normalization mappings"""
        # TODO: Load from data/property_types.json
        return {
            "can ho": "Căn hộ",
            "chung cu": "Căn hộ",
            "apartment": "Căn hộ",
            "nha pho": "Nhà phố",
            "townhouse": "Nhà phố",
        }
    
    def _load_unit_conversions(self) -> Dict[str, float]:
        """Load unit conversion factors"""
        return {
            "tỷ": 1000,  # Convert tỷ to triệu
            "tỉ": 1000,
            "ty": 1000,
            "triệu": 1,
            "trieu": 1,
            "nghìn": 0.001,
            "nghin": 0.001,
            "k": 0.001,
        }
    
    def normalize(self, slots: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize all extracted slots
        
        Args:
            slots: Raw extracted slots
            
        Returns:
            Normalized slots with standardized values
        """
        normalized = {}
        
        for slot_name, slot_value in slots.items():
            if slot_name == "so_phong_ngu":
                normalized[slot_name] = self.normalize_bedroom_count(slot_value)
            elif slot_name == "gia_ban":
                normalized[slot_name] = self.normalize_price(slot_value)
            elif slot_name == "huong":
                normalized[slot_name] = self.normalize_direction(slot_value)
            elif slot_name == "dien_tich":
                normalized[slot_name] = self.normalize_area(slot_value)
            else:
                normalized[slot_name] = slot_value
        
        return normalized
    
    def normalize_bedroom_count(self, value: Any) -> int:
        """Normalize bedroom count to integer"""
        try:
            return int(value)
        except (ValueError, TypeError):
            return None
    
    def normalize_price(self, value: Any) -> Optional[Dict[str, float]]:
        """
        Normalize price to standard format (in millions VND)
        
        Examples:
        - "3 tỷ" -> {"min": 2700, "max": 3300}
        - "2.5 tỷ" -> {"min": 2250, "max": 2750}
        """
        # TODO: Implement comprehensive price normalization
        # - Handle different units (tỷ, triệu)
        # - Handle ranges
        # - Handle comparative terms (rẻ nhất -> min: auto)
        
        return None
    
    def normalize_direction(self, value: str) -> Optional[str]:
        """Normalize direction to standard format"""
        if not value:
            return None
        
        value_lower = value.lower().strip()
        return self.direction_mappings.get(value_lower, value)
    
    def normalize_area(self, value: Any) -> Optional[float]:
        """Normalize area to square meters"""
        try:
            # Remove units and convert to float
            if isinstance(value, str):
                value = value.replace("m2", "").replace("m²", "").replace("mét vuông", "").strip()
            return float(value)
        except (ValueError, TypeError):
            return None
    
    def normalize_with_context(self, slots: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize with consideration of conversation context
        
        This allows for handling implicit references
        (e.g., "đắt hơn" refers to previous price)
        """
        # TODO: Implement context-aware normalization
        return self.normalize(slots)

