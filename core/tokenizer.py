from typing import List, Dict, Any
from pyvi import ViTokenizer
from config.gazetteers import LOCATIONS, PROPERTY_TYPES, AMENITIES, DIRECTIONS
from utils.logger import get_logger

logger = get_logger(__name__)
class AdvancedTokenizer:
    def __init__(self):
        pass

    def _check_gazetteer(self, token: str) -> List[str]:
        """Check which dictionary category token belongs to"""
        features = []
        token_lower = token.lower().replace("_", " ")

        if token_lower in LOCATIONS or token_lower in LOCATIONS.values():
            features.append("LOCATION")
        
        if token_lower in PROPERTY_TYPES:
            features.append("PROPERTY_TYPE")
            
        if token_lower in AMENITIES:
            features.append("AMENITY")
            
        if token_lower in DIRECTIONS:
            features.append("DIRECTION")
            
        if token_lower in ["tỷ", "triệu", "usd", "đồng"]:
            features.append("CURRENCY")
        return features
    
    def tokenize(self, text: str) -> Dict[str, Any]:
        """Tokenize Vietnamese text using ViTokenizer and extract features"""

        if not text:
            return {"tokens": [], "features": []}

        segmented_text = ViTokenizer.tokenize(text)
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