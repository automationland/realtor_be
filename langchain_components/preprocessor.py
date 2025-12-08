"""
Preprocessor Module for NLU Chain
=================================
Combines Vietnamese tokenization, normalization, and regex-based entity extraction.

This module runs BEFORE LLM to:
1. Normalize text (handle slang, clean whitespace)
2. Tokenize Vietnamese text (pyvi)
3. Pre-extract entities using regex (price, rooms, direction, phone, apartment code)
4. Provide hints to LLM for better accuracy

Integration from: core/tokenizer.py, core/normalizer.py, nlu/entity_extractors.py
"""

import re
import unicodedata
from typing import Dict, Any, Optional, List, Tuple

try:
    from pyvi import ViTokenizer
    HAS_PYVI = True
except ImportError:
    HAS_PYVI = False
    ViTokenizer = None

from utils.logger import get_logger

logger = get_logger(__name__)


# =============================================================================
# REGEX PATTERNS (from nlu/entity_extractors.py)
# =============================================================================

# Price pattern: "3 tỷ", "500 triệu", "2.5ty"
PRICE_PATTERN = re.compile(
    r"(\d+(?:[\.,]\d+)?)\s*(tỷ|ty|triệu|tr|m|million)",
    re.IGNORECASE
)

# Price range pattern: "từ 2 đến 3 tỷ", "2-3 tỷ"
PRICE_RANGE_PATTERN = re.compile(
    r"(?:từ\s*)?(\d+(?:[\.,]\d+)?)\s*(?:đến|tới|-)\s*(\d+(?:[\.,]\d+)?)\s*(tỷ|ty|triệu|tr)",
    re.IGNORECASE
)

# Price max pattern: "dưới 3 tỷ", "không quá 2 tỷ"
PRICE_MAX_PATTERN = re.compile(
    r"(?:dưới|không quá|tối đa|max)\s*(\d+(?:[\.,]\d+)?)\s*(tỷ|ty|triệu|tr)",
    re.IGNORECASE
)

# Bedroom pattern: "2PN", "3 phòng ngủ"
BEDROOM_PATTERN = re.compile(
    r"(\d+)\s*(?:pn|phòng ngủ|phong ngu|ngủ|bedroom|br)\b",
    re.IGNORECASE
)

# Bathroom pattern: "2WC", "1 phòng wc"
BATHROOM_PATTERN = re.compile(
    r"(\d+)\s*(?:wc|phòng wc|toilet|bathroom)\b",
    re.IGNORECASE
)

# Direction pattern: "hướng Đông Nam", "hướng ĐN"
DIRECTION_PATTERN = re.compile(
    r"hướng\s*(đông bắc|đông nam|tây bắc|tây nam|đông|tây|nam|bắc|dn|db|tn|tb)\b",
    re.IGNORECASE
)

# Apartment code pattern: "SKY-7.07", "A1205", "B-1803"
# Must have separator (- or .) between letters and numbers, OR have format like A1205
# Exclude simple patterns like "Q7", "Q2" which are districts
APARTMENT_CODE_PATTERN = re.compile(
    r"\b([A-Za-z]{2,5}[.-]\d{1,4}(?:[.-]\d{1,4})?|[A-Za-z]\d{3,5})\b"
)

# Phone pattern: Vietnamese phone numbers
PHONE_PATTERN = re.compile(
    r"(?:\+?84|0)(?:\s*|\-)?\d{3}(?:\s*|\-)?\d{3}(?:\s*|\-)?\d{3}"
)

# Area pattern: "50m2", "60 m2", "70 mét vuông"
AREA_PATTERN = re.compile(
    r"(\d+(?:[\.,]\d+)?)\s*(?:m2|m²|mét vuông|met vuong)",
    re.IGNORECASE
)

# Area range pattern: "từ 50 đến 70 m2"
AREA_RANGE_PATTERN = re.compile(
    r"(?:từ\s*)?(\d+(?:[\.,]\d+)?)\s*(?:đến|tới|-)\s*(\d+(?:[\.,]\d+)?)\s*(?:m2|m²)",
    re.IGNORECASE
)

# Direction mapping
DIRECTION_MAP = {
    "dn": "Đông Nam", "đn": "Đông Nam", "đông nam": "Đông Nam",
    "db": "Đông Bắc", "đb": "Đông Bắc", "đông bắc": "Đông Bắc",
    "tn": "Tây Nam", "tây nam": "Tây Nam",
    "tb": "Tây Bắc", "tây bắc": "Tây Bắc",
    "đông": "Đông", "dong": "Đông",
    "tây": "Tây", "tay": "Tây",
    "nam": "Nam",
    "bắc": "Bắc", "bac": "Bắc",
}

# Slang mapping for normalization
SLANG_MAP = {
    "hn": "hà nội",
    "hcm": "hồ chí minh",
    "sg": "sài gòn",
    "q7": "quận 7",
    "q.7": "quận 7",
    "q9": "quận 9",
    "q.9": "quận 9",
    "q2": "quận 2",
    "q.2": "quận 2",
    "tđ": "thủ đức",
    "td": "thủ đức",
    "bt": "bình thạnh",
    "gv": "gò vấp",
    "pn": "phú nhuận",
    "tb": "tân bình",
    "tp": "tân phú",
}

# District patterns for location extraction
DISTRICT_PATTERN = re.compile(
    r"(?:quận|quan|q\.?)\s*(\d+|[a-zA-ZÀ-ỹ]+)",
    re.IGNORECASE
)


# =============================================================================
# EXTRACTION FUNCTIONS
# =============================================================================

def extract_price(text: str) -> Dict[str, Optional[int]]:
    """
    Extract price from text and convert to VND.
    
    Returns:
        Dict with gia_ban_min and gia_ban_max in VND
    """
    result = {"gia_ban_min": None, "gia_ban_max": None}
    
    # Check for price range first: "từ 2 đến 3 tỷ"
    range_match = PRICE_RANGE_PATTERN.search(text)
    if range_match:
        min_val = float(range_match.group(1).replace(",", "."))
        max_val = float(range_match.group(2).replace(",", "."))
        unit = range_match.group(3).lower()
        
        multiplier = 1_000_000_000 if unit in ("tỷ", "ty") else 1_000_000
        result["gia_ban_min"] = int(min_val * multiplier)
        result["gia_ban_max"] = int(max_val * multiplier)
        return result
    
    # Check for max price: "dưới 3 tỷ"
    max_match = PRICE_MAX_PATTERN.search(text)
    if max_match:
        val = float(max_match.group(1).replace(",", "."))
        unit = max_match.group(2).lower()
        multiplier = 1_000_000_000 if unit in ("tỷ", "ty") else 1_000_000
        result["gia_ban_max"] = int(val * multiplier)
        return result
    
    # Check for single price
    price_match = PRICE_PATTERN.search(text)
    if price_match:
        val = float(price_match.group(1).replace(",", "."))
        unit = price_match.group(2).lower()
        multiplier = 1_000_000_000 if unit in ("tỷ", "ty") else 1_000_000
        # Single price is treated as max
        result["gia_ban_max"] = int(val * multiplier)
    
    return result


def extract_bedrooms(text: str) -> Optional[int]:
    """Extract number of bedrooms."""
    match = BEDROOM_PATTERN.search(text)
    if match:
        return int(match.group(1))
    return None


def extract_bathrooms(text: str) -> Optional[int]:
    """Extract number of bathrooms/WC."""
    match = BATHROOM_PATTERN.search(text)
    if match:
        return int(match.group(1))
    return None


def extract_direction(text: str) -> Optional[List[str]]:
    """Extract and normalize house direction."""
    match = DIRECTION_PATTERN.search(text)
    if match:
        direction = match.group(1).lower().strip()
        normalized = DIRECTION_MAP.get(direction, direction.title())
        return [normalized]
    return None


def extract_apartment_code(text: str) -> Optional[str]:
    """Extract apartment code like SKY-7.07, A1205."""
    match = APARTMENT_CODE_PATTERN.search(text)
    if match:
        code = match.group(1).upper()
        # Validate: must have at least one letter and one digit
        if re.search(r'[A-Z]', code) and re.search(r'\d', code):
            return code
    return None


def extract_phone(text: str) -> Optional[str]:
    """Extract and normalize Vietnamese phone number."""
    match = PHONE_PATTERN.search(text)
    if match:
        digits = re.sub(r"[^\d]", "", match.group(0))
        if digits.startswith("0"):
            return digits
        elif digits.startswith("84"):
            return "0" + digits[2:]
        return digits
    return None


def extract_area(text: str) -> Dict[str, Optional[float]]:
    """Extract area in m2."""
    result = {"dien_tich_min": None, "dien_tich_max": None}
    
    # Check for area range
    range_match = AREA_RANGE_PATTERN.search(text)
    if range_match:
        result["dien_tich_min"] = float(range_match.group(1).replace(",", "."))
        result["dien_tich_max"] = float(range_match.group(2).replace(",", "."))
        return result
    
    # Check for single area
    area_match = AREA_PATTERN.search(text)
    if area_match:
        val = float(area_match.group(1).replace(",", "."))
        # Single area treated as minimum
        result["dien_tich_min"] = val
    
    return result


def extract_district(text: str) -> Optional[str]:
    """Extract district/khu_vuc from text."""
    match = DISTRICT_PATTERN.search(text)
    if match:
        district = match.group(1).strip()
        # Normalize district number
        if district.isdigit():
            return f"Quận {district}"
        return f"Quận {district.title()}"
    return None


# =============================================================================
# NORMALIZER
# =============================================================================

def normalize_text(text: str) -> str:
    """
    Normalize Vietnamese text:
    - Unicode normalization (NFC)
    - Lowercase
    - Expand slang/abbreviations
    - Clean whitespace
    """
    if not text:
        return ""
    
    # Unicode normalize
    text = unicodedata.normalize("NFC", text)
    
    # Keep original case for proper nouns, just clean whitespace
    text = re.sub(r"\s+", " ", text).strip()
    
    # Expand slang (case-insensitive)
    text_lower = text.lower()
    for slang, expanded in SLANG_MAP.items():
        text_lower = re.sub(r'\b' + re.escape(slang) + r'\b', expanded, text_lower)
    
    return text_lower


# =============================================================================
# TOKENIZER
# =============================================================================

def tokenize_vietnamese(text: str) -> str:
    """
    Tokenize Vietnamese text using pyvi.
    Returns segmented text with underscores for compound words.
    
    Example: "căn hộ quận 7" -> "căn_hộ quận_7"
    """
    if not text:
        return ""
    
    if HAS_PYVI:
        try:
            return ViTokenizer.tokenize(text)
        except Exception as e:
            logger.warning(f"ViTokenizer error: {e}, falling back to original text")
            return text
    else:
        logger.debug("pyvi not available, using original text")
        return text


# =============================================================================
# MAIN PREPROCESSOR CLASS
# =============================================================================

class NLUPreprocessor:
    """
    Main preprocessor that combines all extraction and normalization.
    
    Usage:
        preprocessor = get_preprocessor()
        result = preprocessor.process("Tìm căn 2PN Q7 dưới 3 tỷ")
        
        # result contains:
        # - normalized_text: cleaned text
        # - tokenized_text: Vietnamese tokenized
        # - pre_extracted_slots: regex-extracted entities
        # - original_text: original input
    """
    
    def __init__(self):
        logger.info(f"Initialized NLUPreprocessor (pyvi available: {HAS_PYVI})")
    
    def process(self, text: str) -> Dict[str, Any]:
        """
        Process text through full preprocessing pipeline.
        
        Args:
            text: Raw user input
            
        Returns:
            Dict with normalized_text, tokenized_text, pre_extracted_slots, original_text
        """
        if not text or not text.strip():
            return {
                "original_text": text,
                "normalized_text": "",
                "tokenized_text": "",
                "pre_extracted_slots": {},
            }
        
        original = text.strip()
        
        # Step 1: Normalize
        normalized = normalize_text(original)
        
        # Step 2: Tokenize (Vietnamese)
        tokenized = tokenize_vietnamese(normalized)
        
        # Step 3: Extract entities using regex
        pre_extracted = self._extract_all_entities(original)
        
        logger.debug(f"Preprocessed: '{original[:50]}...' -> slots: {pre_extracted}")
        
        return {
            "original_text": original,
            "normalized_text": normalized,
            "tokenized_text": tokenized,
            "pre_extracted_slots": pre_extracted,
        }
    
    def _extract_all_entities(self, text: str) -> Dict[str, Any]:
        """Extract all entities from text using regex patterns."""
        slots = {}
        
        # Extract price
        price = extract_price(text)
        if price["gia_ban_min"]:
            slots["gia_ban_min"] = price["gia_ban_min"]
        if price["gia_ban_max"]:
            slots["gia_ban_max"] = price["gia_ban_max"]
        
        # Extract bedrooms
        bedrooms = extract_bedrooms(text)
        if bedrooms:
            slots["so_phong_ngu"] = bedrooms
        
        # Extract bathrooms
        bathrooms = extract_bathrooms(text)
        if bathrooms:
            slots["so_phong_wc"] = bathrooms
        
        # Extract direction
        direction = extract_direction(text)
        if direction:
            slots["huong"] = direction
        
        # Extract apartment code
        ma_can = extract_apartment_code(text)
        if ma_can:
            slots["ma_can"] = ma_can
        
        # Extract phone
        phone = extract_phone(text)
        if phone:
            slots["sdt"] = phone
        
        # Extract area
        area = extract_area(text)
        if area["dien_tich_min"]:
            slots["dien_tich_min"] = area["dien_tich_min"]
        if area["dien_tich_max"]:
            slots["dien_tich_max"] = area["dien_tich_max"]
        
        # Extract district
        district = extract_district(text)
        if district:
            slots["khu_vuc"] = district
        
        return slots
    
    def quick_extract(self, text: str) -> Dict[str, Any]:
        """
        Quick extraction without full preprocessing.
        Useful for fast slot extraction.
        """
        return self._extract_all_entities(text)


# =============================================================================
# SINGLETON
# =============================================================================

_preprocessor: Optional[NLUPreprocessor] = None


def get_preprocessor() -> NLUPreprocessor:
    """Get singleton preprocessor instance."""
    global _preprocessor
    if _preprocessor is None:
        _preprocessor = NLUPreprocessor()
    return _preprocessor


def reset_preprocessor():
    """Reset preprocessor instance (for testing)."""
    global _preprocessor
    _preprocessor = None

