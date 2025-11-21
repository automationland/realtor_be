"""
Normalizer - Standardize extracted values
"""
import re  
import unicodedata
from typing import Dict, Any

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

def normalize_query(query: str) -> Dict[str, Any]:
    """
    Normalize the text and return a Dictionary for the IntentClassifier to use.    
    """
    if not query:
        return {"normalized_query": "", "original_query": ""}
    
    original = query

    text = unicodedata.normalize("NFC", query)
    
    text = text.lower()
    
    for key, value in SLANG_MAP.items():
        text = re.sub(r'\b' + re.escape(key) + r'\b', value.lower(), text)

    text = re.sub(r"[^\w\s]", " ", text)
    
    text = re.sub(r"\s+", " ", text).strip()

    if text:
        text = text[0].upper() + text[1:]

    return {
        "normalized_query": text,
        "original_query": original
    }