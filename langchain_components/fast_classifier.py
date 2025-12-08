"""
Fast Intent Classifier for LangChain NLU
=========================================
Rule-based fast path classification to skip LLM calls for simple intents.

This module handles:
1. Greetings: "xin chào", "hello" -> general_chat
2. Thanks: "cảm ơn", "thanks" -> general_chat
3. Simple property queries: detect obvious search_apartment patterns
4. Apartment code queries: detect show_details

Integration from: nlu/rules_classifier.py
Using LangChain intent names: general_chat, search_apartment, show_details, etc.
"""

import re
from typing import Dict, Any, Optional
from functools import lru_cache

from utils.logger import get_logger

logger = get_logger(__name__)


# =============================================================================
# PATTERN DEFINITIONS
# =============================================================================

# Greeting patterns (Vietnamese with/without diacritics + English)
GREETING_PATTERNS = [
    r"^(xin\s*)?chào\b",
    r"^(xin\s*)?chao\b",  # Without diacritics
    r"^hello\b",
    r"^hi\b",
    r"^hey\b",
    r"^alo\b",
    r"^chào\s+(bạn|anh|chị|em)\b",
    r"^chao\s+(ban|anh|chi|em)\b",  # Without diacritics
]

# Thanks patterns
THANKS_PATTERNS = [
    r"cảm\s*ơn",
    r"cam\s*on",  # Without diacritics
    r"cám\s*ơn",
    r"thank",
    r"tks",
]

# Goodbye patterns
GOODBYE_PATTERNS = [
    r"tạm\s*biệt",
    r"tam\s*biet",  # Without diacritics
    r"bye",
    r"goodbye",
    r"hẹn\s*gặp\s*lại",
    r"hen\s*gap\s*lai",  # Without diacritics
]

# Show details patterns (asking about specific apartment)
SHOW_DETAILS_PATTERNS = [
    r"(xem|cho\s+xem|muốn\s+xem)\s+(chi\s*tiết|thông\s*tin)",
    r"chi\s*tiết\s+(căn|căn\s+hộ|mã)",
    r"thông\s*tin\s+(căn|căn\s+hộ|mã)",
]

# Apartment code pattern (for show_details detection)
APARTMENT_CODE_PATTERN = re.compile(
    r"\b([A-Za-z]{1,5}[.-]?\d{1,4}[.-]?\d{0,4})\b"
)

# Book appointment patterns
BOOKING_PATTERNS = [
    r"đặt\s*lịch",
    r"book\s*(lịch|appointment)?",
    r"hẹn\s*(xem|gặp)",
    r"lên\s*lịch",
    r"xem\s*nhà",
]

# Search apartment patterns
SEARCH_PATTERNS = [
    r"(tìm|kiếm|tìm\s*kiếm)\s*(căn|căn\s*hộ|nhà|phòng)",
    r"(muốn|cần)\s*(mua|thuê|tìm)",
    r"(có|cho)\s*(căn|căn\s*hộ|nhà)",
]

# Question patterns (ask_question intent)
QUESTION_PATTERNS = [
    r"(giá|phí|chi\s*phí)\s*(bao\s*nhiêu|là\s*sao)",
    r"(có|được|không)\s*(pháp\s*lý|sổ\s*đỏ|sổ\s*hồng)",
    r"tiện\s*ích\s*(gì|nào|có)",
    r"(hỏi|cho\s*hỏi|xin\s*hỏi)",
]


# =============================================================================
# GREETING/THANKS RESPONSES (Vietnamese)
# =============================================================================

GREETING_RESPONSES = [
    "Xin chào! Em là trợ lý tư vấn bất động sản. Em có thể giúp gì cho anh/chị ạ?",
    "Chào anh/chị! Em sẵn sàng hỗ trợ tìm kiếm căn hộ phù hợp. Anh/chị đang quan tâm khu vực nào ạ?",
]

THANKS_RESPONSES = [
    "Dạ không có chi ạ! Anh/chị cần hỗ trợ thêm gì không ạ?",
    "Em cảm ơn anh/chị đã quan tâm! Nếu cần gì thêm cứ hỏi em nhé.",
]

GOODBYE_RESPONSES = [
    "Tạm biệt anh/chị! Hẹn gặp lại ạ.",
    "Chúc anh/chị một ngày tốt lành! Liên hệ lại bất cứ lúc nào nhé.",
]


# =============================================================================
# FAST CLASSIFIER CLASS
# =============================================================================

class FastClassifier:
    """
    Fast rule-based intent classifier.
    Returns immediately for simple patterns, skipping LLM calls.
    
    Usage:
        classifier = get_fast_classifier()
        result = classifier.classify("xin chào")
        
        if result:
            # Fast path hit, use result directly
            print(result["intent"])  # "general_chat"
        else:
            # No fast path, need LLM classification
            pass
    """
    
    def __init__(self):
        # Compile all patterns for efficiency
        self.greeting_patterns = [re.compile(p, re.IGNORECASE) for p in GREETING_PATTERNS]
        self.thanks_patterns = [re.compile(p, re.IGNORECASE) for p in THANKS_PATTERNS]
        self.goodbye_patterns = [re.compile(p, re.IGNORECASE) for p in GOODBYE_PATTERNS]
        self.show_details_patterns = [re.compile(p, re.IGNORECASE) for p in SHOW_DETAILS_PATTERNS]
        self.booking_patterns = [re.compile(p, re.IGNORECASE) for p in BOOKING_PATTERNS]
        self.search_patterns = [re.compile(p, re.IGNORECASE) for p in SEARCH_PATTERNS]
        self.question_patterns = [re.compile(p, re.IGNORECASE) for p in QUESTION_PATTERNS]
        
        self._response_index = 0
        logger.info("Initialized FastClassifier")
    
    def classify(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Attempt fast classification of text.
        
        Args:
            text: User input text
            
        Returns:
            Dict with intent, confidence, slots, answer if fast path matches.
            None if no fast path matches (need LLM).
        """
        if not text or not text.strip():
            return None
        
        text = text.strip()
        text_lower = text.lower()
        
        # Check cached simple queries first
        cached_result = self._check_simple_cache(text_lower)
        if cached_result:
            return cached_result
        
        # Check greeting
        if self._match_any(text_lower, self.greeting_patterns):
            response = self._get_response(GREETING_RESPONSES)
            logger.info("Fast path: greeting -> general_chat")
            return {
                "intent": "general_chat",
                "intent_confidence": 1.0,
                "slots": {},
                "answer": response,
                "fast_path": True,
                "source": "rules",
            }
        
        # Check thanks
        if self._match_any(text_lower, self.thanks_patterns):
            response = self._get_response(THANKS_RESPONSES)
            logger.info("Fast path: thanks -> general_chat")
            return {
                "intent": "general_chat",
                "intent_confidence": 1.0,
                "slots": {},
                "answer": response,
                "fast_path": True,
                "source": "rules",
            }
        
        # Check goodbye
        if self._match_any(text_lower, self.goodbye_patterns):
            response = self._get_response(GOODBYE_RESPONSES)
            logger.info("Fast path: goodbye -> general_chat")
            return {
                "intent": "general_chat",
                "intent_confidence": 1.0,
                "slots": {},
                "answer": response,
                "fast_path": True,
                "source": "rules",
            }
        
        # Check show_details with apartment code
        if self._match_any(text_lower, self.show_details_patterns):
            ma_can = self._extract_apartment_code(text)
            if ma_can:
                logger.info(f"Fast path: show_details with ma_can={ma_can}")
                return {
                    "intent": "show_details",
                    "intent_confidence": 0.95,
                    "slots": {"ma_can": ma_can},
                    "fast_path": True,
                    "source": "rules",
                }
        
        # Check if just apartment code alone (e.g., "căn SKY-7.07")
        ma_can = self._extract_apartment_code(text)
        if ma_can and len(text.split()) <= 5:
            # Short text with apartment code -> likely show_details
            logger.info(f"Fast path: apartment code detected -> show_details, ma_can={ma_can}")
            return {
                "intent": "show_details",
                "intent_confidence": 0.85,
                "slots": {"ma_can": ma_can},
                "fast_path": True,
                "source": "rules",
            }
        
        # No fast path match
        return None
    
    def _match_any(self, text: str, patterns: list) -> bool:
        """Check if text matches any pattern in list."""
        for pattern in patterns:
            if pattern.search(text):
                return True
        return False
    
    def _extract_apartment_code(self, text: str) -> Optional[str]:
        """Extract apartment code from text."""
        match = APARTMENT_CODE_PATTERN.search(text)
        if match:
            code = match.group(1).upper()
            # Validate: must have letter and digit
            if re.search(r'[A-Z]', code) and re.search(r'\d', code):
                return code
        return None
    
    def _get_response(self, responses: list) -> str:
        """Get rotating response from list."""
        response = responses[self._response_index % len(responses)]
        self._response_index += 1
        return response
    
    @lru_cache(maxsize=100)
    def _check_simple_cache(self, text_lower: str) -> Optional[Dict[str, Any]]:
        """Check cache for very simple queries."""
        simple_map = {
            # With diacritics
            "chào": ("general_chat", GREETING_RESPONSES[0]),
            "xin chào": ("general_chat", GREETING_RESPONSES[0]),
            "cảm ơn": ("general_chat", THANKS_RESPONSES[0]),
            # Without diacritics
            "chao": ("general_chat", GREETING_RESPONSES[0]),
            "xin chao": ("general_chat", GREETING_RESPONSES[0]),
            "cam on": ("general_chat", THANKS_RESPONSES[0]),
            # English
            "hello": ("general_chat", GREETING_RESPONSES[0]),
            "hi": ("general_chat", GREETING_RESPONSES[0]),
            "thanks": ("general_chat", THANKS_RESPONSES[0]),
            "bye": ("general_chat", GOODBYE_RESPONSES[0]),
        }
        
        if text_lower in simple_map:
            intent, answer = simple_map[text_lower]
            return {
                "intent": intent,
                "intent_confidence": 1.0,
                "slots": {},
                "answer": answer,
                "fast_path": True,
                "source": "cache",
            }
        
        return None
    
    def is_property_related(self, text: str) -> bool:
        """
        Check if text is likely property-related.
        Useful for deciding confidence level.
        """
        property_keywords = [
            "căn hộ", "căn", "nhà", "phòng", "đất",
            "tỷ", "triệu", "m2", "mét",
            "phòng ngủ", "pn", "wc",
            "quận", "huyện", "dự án",
            "mua", "thuê", "bán", "cho thuê",
            "tìm", "kiếm", "cần",
        ]
        
        text_lower = text.lower()
        return any(kw in text_lower for kw in property_keywords)


# =============================================================================
# SINGLETON
# =============================================================================

_fast_classifier: Optional[FastClassifier] = None


def get_fast_classifier() -> FastClassifier:
    """Get singleton fast classifier instance."""
    global _fast_classifier
    if _fast_classifier is None:
        _fast_classifier = FastClassifier()
    return _fast_classifier


def reset_fast_classifier():
    """Reset fast classifier instance (for testing)."""
    global _fast_classifier
    _fast_classifier = None

