import re
import unicodedata
from typing import Dict, Any

SLANG_MAP = {
    "hn": "hà nội",
    "hcm": "hồ chí minh",
    "sg": "hồ chí minh",
}


def normalize_query(query: str) -> Dict[str, Any]:
    """
    Normalize the text and return a Dictionary for the IntentClassifier to use.
    Returns {'normalized_query': str, 'original_query': str}
    """
    if not query:
        return {"normalized_query": "", "original_query": ""}

    original = query
    text = unicodedata.normalize("NFC", query)
    text = text.lower()

    for key, value in SLANG_MAP.items():
        text = re.sub(r'\b' + re.escape(key) + r'\b', value, text)

    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    if text:
        text = text[0].upper() + text[1:]

    return {"normalized_query": text, "original_query": original}


def normalize_text(query: str) -> str:
    return normalize_query(query)["normalized_query"]