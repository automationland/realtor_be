from typing import List, Dict, Any
try:
    from pyvi import ViTokenizer
except Exception:
    ViTokenizer = None  # Fallback if not installed

from app.application.agent.gazetteers import LOCATIONS, PROPERTY_TYPES, AMENITIES, DIRECTIONS
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class AdvancedTokenizer:
    def __init__(self):
        pass

    def _check_gazetteer(self, token: str) -> List[str]:
        """Check which dictionary category token belongs to"""
        features = []
        token_lower = token.lower().replace("_", " ").strip()

        loc_keys = {k.lower(): v.lower() for k, v in LOCATIONS.items()}
        loc_vals = {v.lower() for v in LOCATIONS.values()}

        if token_lower in loc_keys or token_lower in loc_vals:
            features.append("LOCATION")

        if token_lower in [p.lower() for p in PROPERTY_TYPES]:
            features.append("PROPERTY_TYPE")

        if token_lower in [a.lower() for a in AMENITIES]:
            features.append("AMENITY")

        if token_lower in [d.lower() for d in DIRECTIONS]:
            features.append("DIRECTION")

        if token_lower in ["tỷ", "triệu", "usd", "đồng", "vnd"]:
            features.append("CURRENCY")
        return features

    def tokenize(self, text: str) -> Dict[str, Any]:
        """Tokenize Vietnamese text using ViTokenizer and extract features"""
        if not text:
            return {"tokens": [], "rich_features": [], "segmented_text": ""}

        if ViTokenizer:
            segmented_text = ViTokenizer.tokenize(text)
        else:
            segmented_text = text.replace(".", " ").replace(",", " ")

        tokens = segmented_text.split()

        token_features = []
        for token in tokens:
            feats = self._check_gazetteer(token)
            token_features.append({
                "token": token,
                "clean_token": token.replace("_", " "),
                "tags": feats
            })

        logger.info(f"Tokenized: {tokens}")
        return {
            "original_text": text,
            "segmented_text": segmented_text,
            "tokens": tokens,
            "rich_features": token_features
        }


_default_tokenizer = AdvancedTokenizer()


def tokenize(text: str) -> Dict[str, Any]:
    return _default_tokenizer.tokenize(text)