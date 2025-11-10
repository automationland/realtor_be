"""
Domain Models - Business entities

Defines the core business domain models
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# ==================== Listing Entity ====================

class Listing(BaseModel):
    """Real estate listing entity"""
    id: str
    ma_can: str = Field(..., description="Property code")
    toa: str = Field(..., description="Tower/Building")
    tang: str = Field(..., description="Floor")
    can: Optional[str] = Field(None, description="Unit number")
    
    # Property details
    so_phong_ngu: int = Field(..., description="Number of bedrooms")
    so_phong_wc: Optional[int] = Field(None, description="Number of bathrooms")
    dien_tich: float = Field(..., description="Area in m²")
    huong: str = Field(..., description="Direction")
    view: Optional[str] = Field(None, description="View")
    noi_that: Optional[str] = Field(None, description="Furniture status")
    
    # Pricing
    gia_ban: Optional[float] = Field(None, description="Sale price in millions VND")
    gia_net: Optional[float] = Field(None, description="Net price in millions VND")
    gia_bao_khach: Optional[float] = Field(None, description="Client quoted price")
    gia_thue: Optional[float] = Field(None, description="Rental price in millions VND")
    
    # Status and metadata
    nhu_cau: Optional[str] = Field(None, description="Need: Sale/Rent")
    trang_thai: str = Field(default="available", description="Status")
    ghi_chu: Optional[str] = Field(None, description="Notes")
    
    # Owner information
    khach_hang: Optional[str] = Field(None, description="Owner name")
    dien_thoai: Optional[str] = Field(None, description="Phone number")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

# ==================== User Entity ====================

class User(BaseModel):
    """User entity"""
    id: str
    username: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None
    
    # Role and permissions
    role: str = Field(default="user", description="user, agent, admin")
    
    # Preferences
    preferences: Optional[dict] = Field(default_factory=dict)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    last_active: Optional[datetime] = None

# ==================== Appointment Entity ====================

class Appointment(BaseModel):
    """Appointment entity"""
    id: str
    user_id: str
    
    # Appointment details
    appointment_type: str = Field(..., description="consultation, viewing, signing")
    datetime: datetime
    duration_minutes: int = Field(default=60)
    
    # Related data
    listing_id: Optional[str] = None
    agent_id: Optional[str] = None
    
    # Status
    status: str = Field(default="scheduled", description="scheduled, completed, cancelled")
    
    # Communication
    notes: Optional[str] = None
    reminder_sent: bool = Field(default=False)
    
    # Calendar integration
    google_calendar_event_id: Optional[str] = None
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

# ==================== Conversation Entity ====================

class Conversation(BaseModel):
    """Conversation entity for logging"""
    id: str
    user_id: str
    session_id: str
    
    # Message details
    role: str = Field(..., description="user or assistant")
    message: str
    
    # Metadata
    intent: Optional[str] = None
    slots: Optional[dict] = None
    response_type: Optional[str] = None
    
    # Timestamps
    timestamp: datetime = Field(default_factory=datetime.now)

# ==================== Search Query Entity ====================

class SearchQuery(BaseModel):
    """Search query entity for analytics"""
    id: str
    user_id: str
    session_id: str
    
    # Query details
    original_query: str
    intent: str
    filters: dict
    
    # Results
    results_count: int
    results_shown: int
    
    # Timestamp
    timestamp: datetime = Field(default_factory=datetime.now)

