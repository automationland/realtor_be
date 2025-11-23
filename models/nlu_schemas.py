from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, Optional

class NLURequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    
    @field_validator('text')
    def text_not_empty(cls, v):
        if not v.strip():
            raise ValueError("Text cannot be empty or whitespace only")
        return v.strip()

class NLUPayload(BaseModel):
    intent: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    payload: Dict[str, Any] = Field(default_factory=dict)
    language: str = Field(default="vi")
    normalized_text: str = Field(default="")
    
    @field_validator('confidence')
    def confidence_range(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError("Confidence must be between 0.0 and 1.0")
        return v

