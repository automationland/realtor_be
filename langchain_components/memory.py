"""
Short-Term Memory (STM) for Conversation Context
================================================
Implements workflow 1.1 - Step 4 (Load STM) and Step 5 (Merge Rules)

STM stores:
- slots: Collected information (khu_vuc, so_phong, huong...)
- dialog_state: Current conversation state (COLLECTING, PRESENTING, etc.)
- missing_slots: Information still needed
- chat_history: Recent conversation messages
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_core.chat_history import InMemoryChatMessageHistory

from utils.logger import get_logger

logger = get_logger(__name__)


class STMSlots(BaseModel):
    """
    Slots structure for STM.
    Maps to workflow 1.1 filter fields.
    """
    # Room requirements
    so_phong_ngu: Optional[int] = Field(None, description="Số phòng ngủ")
    so_phong_wc: Optional[int] = Field(None, description="Số phòng WC")
    
    # Price range (VND)
    gia_ban_min: Optional[int] = Field(None, description="Giá tối thiểu")
    gia_ban_max: Optional[int] = Field(None, description="Giá tối đa")
    
    # Area range (m2)
    dien_tich_min: Optional[float] = Field(None, description="Diện tích tối thiểu")
    dien_tich_max: Optional[float] = Field(None, description="Diện tích tối đa")
    
    # Location
    khu_vuc: Optional[str] = Field(None, description="Khu vực/Quận")
    du_an: Optional[str] = Field(None, description="Tên dự án")
    toa: Optional[str] = Field(None, description="Tòa nhà")
    tang: Optional[int] = Field(None, description="Tầng")
    
    # Property details
    huong: Optional[List[str]] = Field(None, description="Hướng nhà")
    view: Optional[str] = Field(None, description="View")
    noi_that: Optional[str] = Field(None, description="Nội thất")
    
    # Transaction
    property_type: Optional[str] = Field(None, description="Loại BĐS: căn hộ, nhà phố...")
    transaction_type: Optional[str] = Field(None, description="buy hoặc rent")
    
    # Specific apartment (for show_details, book_appointment)
    ma_can: Optional[str] = Field(None, description="Mã căn hộ cụ thể. VD: SKY-7.07, A1205")
    
    # Booking info
    thoi_gian: Optional[str] = Field(None, description="Thời gian hẹn")
    sdt: Optional[str] = Field(None, description="Số điện thoại")


class STMState(BaseModel):
    """
    Full STM state - maps to workflow 1.1 Step 4.
    """
    slots: STMSlots = Field(default_factory=STMSlots)
    dialog_state: str = Field(default="IDLE", description="IDLE, COLLECTING, PRESENTING, DETAIL, BOOKED, ANSWERED")
    missing_slots: List[str] = Field(default_factory=list)
    last_intent: Optional[str] = None
    last_viewed: Optional[str] = Field(None, description="ma_can của căn vừa xem")
    last_booking: Optional[str] = Field(None, description="ma_can của căn vừa đặt lịch")


class ConversationSTM:
    """
    Manages Short-Term Memory for a conversation session.
    Implements merge rules from workflow 1.1 Step 5.
    
    Merge Rules:
    1. NEWEST WINS - New values override old
    2. Confidence-weighted - Uncertain values don't override
    3. Missing slots stay missing until filled
    4. Handle negation (e.g., "không Q7 nữa" → clear Q7)
    """
    
    def __init__(self, k: int = 10):
        """
        Initialize STM with conversation history.
        
        Args:
            k: Number of recent message pairs to keep in memory
        """
        self.chat_history = InMemoryChatMessageHistory()
        self.k = k  # Max messages to keep
        self.state = STMState()
        logger.debug(f"Initialized ConversationSTM with k={k}")
    
    def merge_slots(
        self, 
        new_slots: Dict[str, Any], 
        confidence: float = 0.7
    ) -> STMSlots:
        """
        Merge new slots into existing STM following rules from 1.1 Step 5.
        
        Rules:
        1. NEWEST WINS - new values override old
        2. Confidence-weighted - only update if confidence >= 0.5
        3. Skip None/empty values
        4. Handle special cases (negation, lists)
        
        Args:
            new_slots: New slots extracted from current utterance
            confidence: Confidence score of extraction (0.0 - 1.0)
        
        Returns:
            Updated STMSlots
        """
        current_slots = self.state.slots.model_dump()
        updated_fields = []
        
        for key, value in new_slots.items():
            # Skip None, empty string, empty list
            if value is None or value == "" or value == []:
                continue
            
            # Skip if key not in STMSlots
            if key not in current_slots:
                continue
            
            # Rule 2: Only update if confidence is high enough
            if confidence < 0.5:
                logger.debug(f"Skipping slot {key} due to low confidence: {confidence}")
                continue
            
            # Rule 1: NEWEST WINS
            old_value = current_slots.get(key)
            current_slots[key] = value
            updated_fields.append(f"{key}: {old_value} → {value}")
        
        if updated_fields:
            logger.info(f"Updated STM slots: {', '.join(updated_fields)}")
        
        self.state.slots = STMSlots(**current_slots)
        return self.state.slots
    
    def clear_slot(self, slot_name: str):
        """
        Clear a specific slot (for negation handling).
        
        Example: "Không Q7 nữa" → clear khu_vuc
        """
        current_slots = self.state.slots.model_dump()
        if slot_name in current_slots:
            current_slots[slot_name] = None
            self.state.slots = STMSlots(**current_slots)
            logger.info(f"Cleared slot: {slot_name}")
    
    def add_user_message(self, message: str):
        """Add user message to conversation history."""
        self.chat_history.add_user_message(message)
        self._trim_history()
    
    def add_ai_message(self, message: str):
        """Add AI message to conversation history."""
        self.chat_history.add_ai_message(message)
        self._trim_history()
    
    def _trim_history(self):
        """Keep only last k*2 messages (k pairs of user/ai)."""
        messages = self.chat_history.messages
        if len(messages) > self.k * 2:
            # Keep only the last k*2 messages
            self.chat_history.messages = messages[-(self.k * 2):]
    
    def get_chat_history(self) -> List[BaseMessage]:
        """Get chat history messages."""
        return self.chat_history.messages
    
    def get_chat_history_string(self) -> str:
        """Get chat history as formatted string for prompts."""
        messages = self.get_chat_history()
        if not messages:
            return "Chưa có lịch sử hội thoại."
        
        history_parts = []
        for msg in messages[-6:]:  # Last 6 messages
            role = "Khách" if isinstance(msg, HumanMessage) else "Bot"
            history_parts.append(f"{role}: {msg.content}")
        
        return "\n".join(history_parts)
    
    def get_context_string(self) -> str:
        """
        Get formatted context string for prompts.
        Used in NLU chain to provide context.
        """
        slots_dict = {
            k: v for k, v in self.state.slots.model_dump().items() 
            if v is not None
        }
        
        context_parts = []
        
        if slots_dict:
            context_parts.append(f"Thông tin đã có: {slots_dict}")
        
        if self.state.missing_slots:
            context_parts.append(f"Thông tin còn thiếu: {self.state.missing_slots}")
        
        if self.state.last_intent:
            context_parts.append(f"Intent trước: {self.state.last_intent}")
        
        if self.state.last_viewed:
            context_parts.append(f"Căn vừa xem: {self.state.last_viewed}")
        
        return "\n".join(context_parts) if context_parts else "Chưa có context."
    
    def get_filters_for_search(self) -> Dict[str, Any]:
        """
        Get filter dict for Qdrant search.
        Converts STMSlots to search-compatible format.
        """
        slots = self.state.slots
        filters = {}
        
        if slots.so_phong_ngu:
            filters["so_phong_ngu"] = slots.so_phong_ngu
        
        if slots.gia_ban_max:
            filters["gia_ban_max"] = slots.gia_ban_max
        
        if slots.gia_ban_min:
            filters["gia_ban_min"] = slots.gia_ban_min
        
        if slots.dien_tich_min:
            filters["dien_tich_min"] = slots.dien_tich_min
        
        if slots.dien_tich_max:
            filters["dien_tich_max"] = slots.dien_tich_max
        
        if slots.khu_vuc:
            filters["khu_vuc"] = slots.khu_vuc
        
        if slots.du_an:
            filters["du_an"] = slots.du_an
        
        if slots.toa:
            filters["toa"] = slots.toa
        
        if slots.huong:
            filters["huong"] = slots.huong
        
        if slots.ma_can:
            filters["ma_can"] = slots.ma_can
        
        return filters
    
    def update_dialog_state(self, state: str):
        """Update dialog state."""
        valid_states = ["IDLE", "COLLECTING", "PRESENTING", "DETAIL", "BOOKED", "ANSWERED"]
        if state not in valid_states:
            logger.warning(f"Invalid dialog state: {state}. Using COLLECTING.")
            state = "COLLECTING"
        
        self.state.dialog_state = state
        logger.debug(f"Dialog state → {state}")
    
    def set_missing_slots(self, slots: List[str]):
        """Set missing required slots."""
        self.state.missing_slots = slots
    
    def set_last_intent(self, intent: str):
        """Set last detected intent."""
        if intent and intent != "general_chat":
            self.state.last_intent = intent
    
    def set_last_viewed(self, ma_can: str):
        """Set last viewed apartment."""
        self.state.last_viewed = ma_can
    
    def reset(self):
        """Reset STM to initial state."""
        self.chat_history.clear()
        self.state = STMState()
        logger.info("STM reset to initial state")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert STM state to dict for API response."""
        return {
            "slots": self.state.slots.model_dump(exclude_none=True),
            "dialog_state": self.state.dialog_state,
            "missing_slots": self.state.missing_slots,
            "last_intent": self.state.last_intent,
            "last_viewed": self.state.last_viewed,
            "last_booking": self.state.last_booking,
        }


# Session storage (in production, use Redis or database)
_session_store: Dict[str, ConversationSTM] = {}


def get_session_stm(session_id: str) -> ConversationSTM:
    """
    Get or create STM for session.
    
    Args:
        session_id: Unique session identifier
    
    Returns:
        ConversationSTM instance for the session
    """
    if session_id not in _session_store:
        _session_store[session_id] = ConversationSTM()
        logger.info(f"Created new STM for session: {session_id}")
    return _session_store[session_id]


def clear_session_stm(session_id: str):
    """Clear STM for a specific session."""
    if session_id in _session_store:
        del _session_store[session_id]
        logger.info(f"Cleared STM for session: {session_id}")


def get_active_sessions() -> List[str]:
    """Get list of active session IDs."""
    return list(_session_store.keys())

