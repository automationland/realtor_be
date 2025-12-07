"""
Chat Schemas for Request/Response
=================================
Defines Pydantic models for chat API endpoints.
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from enum import Enum


class DialogState(str, Enum):
    """
    Dialog states from workflow 1.3.
    Tracks conversation progress.
    """
    IDLE = "IDLE"           # Initial state / after smalltalk
    COLLECTING = "COLLECTING"  # Collecting required information
    PRESENTING = "PRESENTING"  # Showing search results
    DETAIL = "DETAIL"        # Showing apartment details
    BOOKED = "BOOKED"        # Appointment booked
    ANSWERED = "ANSWERED"    # Question answered


class ChatMessageType(str, Enum):
    """Types of chat messages."""
    TEXT = "text"
    CARD = "card"
    LIST = "list"
    ACTION = "action"


class ChatMessage(BaseModel):
    """Single message in chat response."""
    type: ChatMessageType = ChatMessageType.TEXT
    content: str
    metadata: Optional[Dict[str, Any]] = None


class ApartmentSummary(BaseModel):
    """Apartment summary for list display."""
    ma_can: Optional[str] = None
    toa: Optional[str] = None
    tang: Optional[int] = None
    so_phong_ngu: Optional[int] = None
    so_phong_wc: Optional[int] = None
    dien_tich: Optional[float] = None
    gia_ban: Optional[float] = None
    huong: Optional[str] = None
    view: Optional[str] = None
    noi_that: Optional[str] = None
    nhu_cau: Optional[str] = None
    du_an: Optional[str] = None
    score: Optional[float] = None
    
    class Config:
        extra = "allow"  # Allow additional fields


class SlotFilters(BaseModel):
    """Current slot filters in session."""
    so_phong_ngu: Optional[int] = None
    gia_ban_min: Optional[int] = None
    gia_ban_max: Optional[int] = None
    dien_tich_min: Optional[float] = None
    dien_tich_max: Optional[float] = None
    huong: Optional[List[str]] = None
    khu_vuc: Optional[str] = None
    du_an: Optional[str] = None
    toa: Optional[str] = None
    tang: Optional[int] = None
    property_type: Optional[str] = None
    transaction_type: Optional[str] = None
    ma_can_ho: Optional[str] = None
    
    class Config:
        extra = "allow"


class SessionState(BaseModel):
    """Session state for frontend."""
    dialog_state: str = "IDLE"
    slots: Dict[str, Any] = Field(default_factory=dict)
    missing_slots: List[str] = Field(default_factory=list)
    last_intent: Optional[str] = None
    last_viewed: Optional[str] = None
    last_booking: Optional[str] = None


class DebugInfo(BaseModel):
    """Debug information for development."""
    intent: Optional[str] = None
    intent_confidence: Optional[float] = None
    action: Optional[str] = None
    action_payload: Optional[Dict[str, Any]] = None
    filters: Optional[Dict[str, Any]] = None
    processing_time_ms: Optional[int] = None
    nlu_time_ms: Optional[int] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None


class ChatRequest(BaseModel):
    """Chat request from client."""
    message: str = Field(..., min_length=1, max_length=1000, description="User message")
    session_id: Optional[str] = Field(None, description="Session ID for conversation tracking")
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Tìm căn hộ 2 phòng ngủ ở Quận 7 dưới 3 tỷ",
                "session_id": "user-123"
            }
        }


class ChatResponse(BaseModel):
    """
    Chat response to client.
    Matches workflow 1.3 output format.
    """
    messages: List[ChatMessage] = Field(
        ..., 
        description="List of response messages"
    )
    apartments: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of apartment data"
    )
    session_update: SessionState = Field(
        ...,
        description="Updated session state"
    )
    session_id: str = Field(
        ...,
        description="Session ID"
    )
    debug: Optional[DebugInfo] = Field(
        None,
        description="Debug information (development only)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "messages": [
                    {
                        "type": "text",
                        "content": "Em tìm được 3 căn phù hợp với yêu cầu của anh/chị..."
                    }
                ],
                "apartments": [
                    {
                        "ma_can": "A1205",
                        "toa": "A",
                        "so_phong_ngu": 2,
                        "gia_ban": 2850000000,
                        "dien_tich": 70
                    }
                ],
                "session_update": {
                    "dialog_state": "PRESENTING",
                    "slots": {"so_phong_ngu": 2, "khu_vuc": "Quận 7"},
                    "missing_slots": []
                },
                "session_id": "user-123"
            }
        }


class ResetSessionRequest(BaseModel):
    """Request to reset session."""
    session_id: str = Field(..., description="Session ID to reset")


class ResetSessionResponse(BaseModel):
    """Response for session reset."""
    status: str = "ok"
    message: str
    session_id: str


class SessionStateResponse(BaseModel):
    """Response for session state query."""
    session_id: str
    state: SessionState






