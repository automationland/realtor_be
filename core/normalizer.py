"""
Normalizer - Standardize extracted values
"""
# TODO: Implement Normalizer class

import regex as re
import unicodedata

SLANG_MAP = {
    "hn": "Hà Nội",
    "hcm": "Hồ Chí Minh",
    "sg": "Hồ Chí Minh",
    "q1": "quận 1",
    "q2": "quận 2",
    "q3": "quận 3",
    "q4": "quận 4",
    "q5": "quận 5",
    "q6": "quận 6",
    "q7": "quận 7",
    "q8": "quận 8",
    "q9": "quận 9",
    "q10": "quận 10",
    "q11": "quận 11",
    "q12": "quận 12",

}

def normalize_text(text: str) -> str:
    if not text:
        return ""
    
    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = re.sub(r"[^\p{L}\p{N}\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    
    for key, value in SLANG_MAP.items():
        text = re.sub(r'\b' + re.escape(key) + r'\b', value, text)

    return text