import regex as re
from typing import Optional, Dict

PRICE_PATTERN = re.compile(
    r"(\d+(?:[\.,]\d+)?)\s*(tỷ|ty|triệu|tr|m|million|usd)",
    re.IGNORECASE
)

BEDROOM_PATTERN = re.compile(
    r"(\d+)\s*(pn|phòng ngủ|phong ngu|ngủ|bed|br)",
    re.IGNORECASE
)

DIRECTION_PATTERN = re.compile(
    r"hướng\s*(đông bắc|đông nam|tây bắc|tây nam|"
    r"đông|tây|nam|bắc|dn|db|tn|tb|e|w|n|s)\b",
    re.IGNORECASE
)

APARTMENT_CODE_PATTERN = re.compile(
    r"\b([A-Za-z]{1,3}[.-]?\d{2,4}[.-]?\d{0,4})\b"
)

PHONE_PATTERN = re.compile(
    r"(?:\+?84|0)(?:\s*|\-)?\d{3}(?:\s*|\-)?\d{3}(?:\s*|\-)?\d{3}"
)

DIRECTION_MAP = {
    "dn": "Đông Nam", "đn": "Đông Nam",
    "db": "Đông Bắc", "đb": "Đông Bắc",
    "tn": "Tây Nam",
    "tb": "Tây Bắc",
    "e": "Đông", "đ": "Đông",
    "w": "Tây",
    "n": "Nam",
    "s": "Bắc", "b": "Bắc",
}

DIRECTION_MAP.update({
    "đông bắc": "Đông Bắc",
    "đông nam": "Đông Nam",
    "tây bắc": "Tây Bắc",
    "tây nam": "Tây Nam",
})

def extract_price(text: str) -> Optional[Dict]:
    """Extract price and normalize to VND."""
    m = PRICE_PATTERN.search(text)
    if not m:
        return None

    raw_num = m.group(1).replace(",", ".")
    unit = m.group(2).lower()
    num = float(raw_num)

    if unit in ("tỷ", "ty"):
        value = num * 1_000_000_000
    elif unit in ("triệu", "tr", "m", "million"):
        value = num * 1_000_000
    elif unit == "usd":
        value = num * 24_000  
    else:
        return None

    return {
        "min": None,
        "max": int(value),
        "currency": "VND"
    }


def extract_bedroom(text: str) -> Optional[int]:
    """Extract number of bedrooms."""
    m = BEDROOM_PATTERN.search(text)
    return int(m.group(1)) if m else None


def extract_direction(text: str) -> Optional[str]:
    """Extract and normalize house direction."""
    m = DIRECTION_PATTERN.search(text)
    if not m:
        return None

    direction = m.group(1).lower().strip()

    if direction in DIRECTION_MAP:
        return DIRECTION_MAP[direction]

    return " ".join([word.capitalize() for word in direction.split()])


def extract_apartment_code(text: str) -> Optional[str]:
    """Extract apartment code such as A1205, S1-1208."""
    m = APARTMENT_CODE_PATTERN.search(text)
    return m.group(1).upper() if m else None


def extract_phone(text: str) -> Optional[str]:
    """Extract and normalize Vietnamese phone numbers."""
    m = PHONE_PATTERN.search(text)
    if not m:
        return None

    digits = re.sub(r"[^\d]", "", m.group(0))

    if digits.startswith("0"):
        digits = "+84" + digits[1:]
    elif digits.startswith("84"):
        digits = "+" + digits
    elif not digits.startswith("+84"):
        digits = "+84" + digits

    return digits
