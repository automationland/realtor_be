"""
Schemas - Pydantic models for API requests/responses (DTOs)

Defines the data transfer objects used in API endpoints
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

# ==================== Chat Schemas ====================

class ChatRequest(BaseModel):
    """Request schema for chat endpoint"""
    message: str = Field(..., description="User message")
    user_id: str = Field(..., description="User identifier")
    session_id: Optional[str] = Field(None, description="Session identifier")

class ChatResponse(BaseModel):
    """Response schema for chat endpoint"""
    message: str = Field(..., description="AI response message")
    success: bool = Field(..., description="Success status")
    user_id: str
    session_id: str
    type: str = Field(default="general_conversation", description="Response type")
    search_results: Optional[List[Dict[str, Any]]] = Field(None, description="Search results if applicable")
    filters_used: Optional[Dict[str, Any]] = Field(None, description="Filters applied in search")
    search_terms_used: Optional[List[str]] = Field(None, description="Search terms used")
    results_count: Optional[int] = Field(None, description="Number of results found")
    has_context: Optional[bool] = Field(None, description="Whether context was used")
    error: Optional[str] = Field(None, description="Error message if any")

# ==================== Listing Schemas ====================

class SearchFilter(BaseModel):
    """Search filter for listings"""
    ma_can: Optional[str] = None
    toa: Optional[str] = None
    tang: Optional[str] = None
    so_phong_ngu: Optional[int] = None
    huong: Optional[List[str]] = None
    view: Optional[str] = None
    dien_tich: Optional[Dict[str, float]] = None  # {"min": 50, "max": 100}
    gia_ban: Optional[Dict[str, float]] = None  # {"min": 1000, "max": 5000}
    gia_net: Optional[Dict[str, float]] = None
    gia_thue: Optional[Dict[str, float]] = None
    noi_that: Optional[str] = None
    nhu_cau: Optional[str] = None

class ListingResponse(BaseModel):
    """Response schema for listing endpoints"""
    success: bool
    results: List[Dict[str, Any]]
    total: int

# ==================== Appointment Schemas ====================

class AppointmentRequest(BaseModel):
    """Request schema for booking appointment"""
    user_id: str
    appointment_type: str = Field(..., description="Type: consultation, viewing, signing")
    datetime: datetime = Field(..., description="Appointment datetime")
    listing_id: Optional[str] = Field(None, description="Related listing ID")
    notes: Optional[str] = Field(None, description="Additional notes")

class AppointmentResponse(BaseModel):
    """Response schema for appointment operations"""
    success: bool
    appointment_id: Optional[str] = None
    message: str
    appointment: Optional[Dict[str, Any]] = None

# ==================== Admin Schemas ====================

class AdminStats(BaseModel):
    """Admin statistics response"""
    total_listings: int
    total_users: int
    total_conversations: int
    total_appointments: int
    active_sessions: int

class DataUpdateRequest(BaseModel):
    """Request schema for data updates"""
    source: str = Field(..., description="Data source: google_sheets, csv, etc.")
    data: Any = Field(..., description="Data to update")

# ==================== Health Check ====================

class HealthCheck(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Overall status: healthy, degraded, error")
    timestamp: datetime
    version: str
    services: Dict[str, str] = Field(..., description="Status of individual services")

# ==================== NLU Schemas ====================

class NLUResult(BaseModel):
    """NLU pipeline result"""
    intent: str = Field(..., description="Classified intent")
    confidence: float = Field(..., description="Confidence score")
    slots: Dict[str, Any] = Field(..., description="Extracted slots")
    original_message: str
    preprocessed_message: str
    context_used: bool = Field(default=False)
    pipeline_version: str

