"""
Decision Chain - Layer 1.2: Dialog Management
=============================================
Determines action based on intent + slots + STM

Actions (from workflow 1.2):
- ASK_SLOT: Request missing information
- SEARCH_LISTINGS: Search apartments in Qdrant
- PRESENT_RESULTS: Show search results
- NO_RESULT: Handle empty results
- SHOW_DETAILS: Show apartment details
- BOOK_APPOINTMENT: Book viewing appointment
- RAG_LOOKUP: Answer questions via RAG
- ASK_REPHRASE: Request clarification
- SMALLTALK: Handle casual chat
"""

from typing import Dict, Any, List, Optional
from enum import Enum
from pydantic import BaseModel, Field

from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# ACTION TYPES
# ============================================================================

class ActionType(str, Enum):
    """
    Actions from workflow 1.2
    Maps intent + slot state → specific action
    """
    ASK_SLOT = "ASK_SLOT"               # Hỏi thêm thông tin
    SEARCH_LISTINGS = "SEARCH_LISTINGS" # Tìm kiếm căn hộ
    PRESENT_RESULTS = "PRESENT_RESULTS" # Hiển thị kết quả
    NO_RESULT = "NO_RESULT"             # Không có kết quả
    SHOW_DETAILS = "SHOW_DETAILS"       # Xem chi tiết căn
    BOOK_APPOINTMENT = "BOOK_APPOINTMENT" # Đặt lịch xem nhà
    RAG_LOOKUP = "RAG_LOOKUP"           # Tra cứu kiến thức
    ASK_REPHRASE = "ASK_REPHRASE"       # Yêu cầu nói lại
    SMALLTALK = "SMALLTALK"             # Chat xã giao


class DecisionOutput(BaseModel):
    """
    Output of Decision Layer.
    Maps to workflow 1.2 output format.
    """
    action: ActionType
    payload: Dict[str, Any] = Field(default_factory=dict)


# ============================================================================
# SLOT REQUIREMENTS
# ============================================================================

# Required slots per intent (from workflow 1.2 Section 2)
REQUIRED_SLOTS = {
    "search_apartment": {
        "any_of": ["khu_vuc", "du_an"],  # Need at least one location
        "optional": ["gia_ban_max", "so_phong_ngu", "dien_tich_min"]
    },
    "show_details": {
        "required": ["ma_can_ho"]
    },
    "book_appointment": {
        "required": ["ma_can_ho", "thoi_gian", "sdt"]
    },
    "ask_question": {
        "optional": ["chu_de", "du_an", "ma_can_ho"]  # Can infer from context
    },
    "general_chat": {
        # No requirements
    }
}

# Slot question templates (Vietnamese)
SLOT_QUESTIONS = {
    "khu_vuc": "Anh/chị muốn tìm ở khu vực nào ạ? (VD: Quận 7, Thủ Đức, Bình Thạnh...)",
    "du_an": "Anh/chị quan tâm dự án nào ạ?",
    "gia_ban_max": "Ngân sách của anh/chị khoảng bao nhiêu ạ?",
    "gia_ban_min": "Anh/chị muốn giá tối thiểu từ bao nhiêu ạ?",
    "so_phong_ngu": "Anh/chị cần căn bao nhiêu phòng ngủ ạ?",
    "dien_tich_min": "Anh/chị muốn diện tích tối thiểu bao nhiêu m² ạ?",
    "dien_tich_max": "Anh/chị muốn diện tích tối đa bao nhiêu m² ạ?",
    "huong": "Anh/chị có yêu cầu về hướng nhà không ạ?",
    "ma_can_ho": "Anh/chị muốn xem chi tiết căn nào ạ? Cho em xin mã căn.",
    "thoi_gian": "Anh/chị muốn đặt lịch xem nhà vào thời gian nào ạ?",
    "sdt": "Anh/chị cho em xin số điện thoại để liên hệ ạ.",
    "chu_de": "Anh/chị muốn hỏi về vấn đề gì ạ? (giá, pháp lý, tiện ích...)",
    "property_type": "Anh/chị muốn tìm loại hình nào ạ? (căn hộ, nhà phố, đất nền...)",
    "transaction_type": "Anh/chị muốn mua hay thuê ạ?",
}

# Priority order for asking slots
SLOT_PRIORITY = [
    "khu_vuc",      # Location is most important
    "gia_ban_max",  # Budget
    "so_phong_ngu", # Room count
    "dien_tich_min", # Area
    "ma_can_ho",    # Specific apartment
    "thoi_gian",    # Appointment time
    "sdt",          # Phone
]


# ============================================================================
# DECISION ENGINE
# ============================================================================

class DecisionEngine:
    """
    Decision Engine - implements logic from workflow 1.2.
    
    Pure rule-based logic, no LLM needed.
    Maps: (intent, slots, confidence) → action
    """
    
    def __init__(self):
        self.min_confidence = 0.6  # Below this → ASK_REPHRASE
        logger.info("Initialized DecisionEngine")
    
    def decide(self, nlu_result: Dict[str, Any]) -> DecisionOutput:
        """
        Determine action based on NLU result.
        
        Args:
            nlu_result: Output from NLU chain containing:
                - intent: Detected intent
                - intent_confidence: Confidence score
                - payload.filters: Extracted slots
        
        Returns:
            DecisionOutput with action and payload
        """
        intent = nlu_result.get("intent", "general_chat")
        confidence = nlu_result.get("intent_confidence", 0.0)
        filters = nlu_result.get("payload", {}).get("filters", {})
        context = nlu_result.get("context", {})
        
        logger.debug(f"Deciding for intent={intent}, confidence={confidence:.2f}, filters={filters}")
        
        # Rule 1: Low confidence → ASK_REPHRASE (workflow 1.2 Section 6)
        if confidence < self.min_confidence and intent != "general_chat":
            logger.info(f"Low confidence ({confidence:.2f}) → ASK_REPHRASE")
            return DecisionOutput(
                action=ActionType.ASK_REPHRASE,
                payload={"reason": "low_confidence", "confidence": confidence}
            )
        
        # Route by intent
        if intent == "general_chat":
            return self._handle_general_chat()
        
        if intent == "search_apartment":
            return self._handle_search_apartment(filters, context)
        
        if intent == "show_details":
            return self._handle_show_details(filters, context)
        
        if intent == "book_appointment":
            return self._handle_book_appointment(filters, context)
        
        if intent == "ask_question":
            return self._handle_ask_question(filters, nlu_result)
        
        # Default fallback
        return self._handle_general_chat()
    
    def _handle_general_chat(self) -> DecisionOutput:
        """Handle general_chat intent."""
        return DecisionOutput(
            action=ActionType.SMALLTALK,
            payload={}
        )
    
    def _handle_search_apartment(
        self, 
        filters: Dict[str, Any],
        context: Dict[str, Any]
    ) -> DecisionOutput:
        """
        Handle search_apartment intent.
        Check required slots, then trigger search or ask for missing info.
        """
        # Check location (need at least one)
        has_location = bool(filters.get("khu_vuc") or filters.get("du_an"))
        
        # Determine missing slots
        missing = []
        
        if not has_location:
            missing.append("khu_vuc")
        
        # Price is helpful but not strictly required
        # We'll allow search without price but with location
        
        # If we have location, we can search even without other filters
        if missing:
            # Ask for first missing slot by priority
            first_missing = self._get_highest_priority_missing(missing)
            
            logger.info(f"Missing slots: {missing} → ASK_SLOT: {first_missing}")
            
            return DecisionOutput(
                action=ActionType.ASK_SLOT,
                payload={
                    "slot": first_missing,
                    "question": SLOT_QUESTIONS.get(
                        first_missing, 
                        f"Vui lòng cung cấp {first_missing}"
                    ),
                    "all_missing": missing
                }
            )
        
        # All required slots present → SEARCH
        logger.info(f"All required slots present → SEARCH_LISTINGS with filters: {filters}")
        
        return DecisionOutput(
            action=ActionType.SEARCH_LISTINGS,
            payload={"filters": filters}
        )
    
    def _handle_show_details(
        self, 
        filters: Dict[str, Any],
        context: Dict[str, Any]
    ) -> DecisionOutput:
        """Handle show_details intent."""
        ma_can = filters.get("ma_can") or filters.get("ma_can_ho")
        
        # Try to get from context if not in current filters
        if not ma_can:
            ma_can = context.get("last_viewed")
        
        if not ma_can:
            return DecisionOutput(
                action=ActionType.ASK_SLOT,
                payload={
                    "slot": "ma_can_ho",
                    "question": SLOT_QUESTIONS["ma_can_ho"]
                }
            )
        
        return DecisionOutput(
            action=ActionType.SHOW_DETAILS,
            payload={"ma_can_ho": ma_can}
        )
    
    def _handle_book_appointment(
        self, 
        filters: Dict[str, Any],
        context: Dict[str, Any]
    ) -> DecisionOutput:
        """Handle book_appointment intent."""
        required = ["ma_can_ho", "thoi_gian", "sdt"]
        
        # Check what we have
        ma_can = filters.get("ma_can") or filters.get("ma_can_ho") or context.get("last_viewed")
        thoi_gian = filters.get("thoi_gian")
        sdt = filters.get("sdt")
        
        # Determine missing
        missing = []
        if not ma_can:
            missing.append("ma_can_ho")
        if not thoi_gian:
            missing.append("thoi_gian")
        if not sdt:
            missing.append("sdt")
        
        if missing:
            first_missing = missing[0]
            return DecisionOutput(
                action=ActionType.ASK_SLOT,
                payload={
                    "slot": first_missing,
                    "question": SLOT_QUESTIONS.get(first_missing),
                    "all_missing": missing
                }
            )
        
        return DecisionOutput(
            action=ActionType.BOOK_APPOINTMENT,
            payload={
                "ma_can_ho": ma_can,
                "thoi_gian": thoi_gian,
                "sdt": sdt
            }
        )
    
    def _handle_ask_question(
        self, 
        filters: Dict[str, Any],
        nlu_result: Dict[str, Any]
    ) -> DecisionOutput:
        """
        Handle ask_question intent.
        Route to RAG lookup for knowledge queries.
        """
        return DecisionOutput(
            action=ActionType.RAG_LOOKUP,
            payload={
                "topic": filters.get("chu_de", "general"),
                "du_an": filters.get("du_an"),
                "ma_can_ho": filters.get("ma_can") or filters.get("ma_can_ho"),
                "query": nlu_result.get("original_query", "")
            }
        )
    
    def _get_highest_priority_missing(self, missing: List[str]) -> str:
        """Get highest priority slot from missing list."""
        for slot in SLOT_PRIORITY:
            if slot in missing:
                return slot
        return missing[0] if missing else "khu_vuc"
    
    def set_min_confidence(self, confidence: float):
        """Set minimum confidence threshold."""
        self.min_confidence = max(0.0, min(1.0, confidence))


# ============================================================================
# SINGLETON
# ============================================================================

_decision_engine: Optional[DecisionEngine] = None


def get_decision_engine() -> DecisionEngine:
    """Get singleton decision engine instance."""
    global _decision_engine
    if _decision_engine is None:
        _decision_engine = DecisionEngine()
    return _decision_engine


def reset_decision_engine():
    """Reset decision engine (for testing)."""
    global _decision_engine
    _decision_engine = None






