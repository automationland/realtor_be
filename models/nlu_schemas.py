from pydantic import BaseModel
from typing import Dict, Any

class NLURequest(BaseModel):
    text: str

class NLUPayload(BaseModel):
    intent: str
    confidence: float
    payload: Dict[str, Any]
    language: str
    normalized_text: str

