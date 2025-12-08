"""
Output Parser for Intent Classification + Slot Extraction
=========================================================
Maps to workflow 1.1 - Step 2 (Intent) and Step 3 (Slot Extraction)

Provides structured parsing of LLM output for:
- Intent classification (5 intents)
- Slot extraction (multiple fields)
- Confidence scoring
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, field_validator
from langchain_core.output_parsers import JsonOutputParser


class SlotExtraction(BaseModel):
    """
    Extracted slots from user query.
    Maps to workflow 1.1 Step 3.
    """
    # Room info
    so_phong_ngu: Optional[int] = Field(
        None, 
        description="Số phòng ngủ (VD: 2, 3)"
    )
    
    # Price (VND)
    gia_ban_min: Optional[int] = Field(
        None, 
        description="Giá tối thiểu (VND). VD: 2 tỷ = 2000000000"
    )
    gia_ban_max: Optional[int] = Field(
        None, 
        description="Giá tối đa (VND). VD: 3 tỷ = 3000000000"
    )
    
    # Area (m2)
    dien_tich_min: Optional[float] = Field(
        None, 
        description="Diện tích tối thiểu (m2)"
    )
    dien_tich_max: Optional[float] = Field(
        None, 
        description="Diện tích tối đa (m2)"
    )
    
    # Direction
    huong: Optional[List[str]] = Field(
        None, 
        description="Hướng nhà: Đông, Tây, Nam, Bắc, Đông Nam, Đông Bắc, Tây Nam, Tây Bắc"
    )
    
    # Location
    khu_vuc: Optional[str] = Field(
        None, 
        description="Khu vực/Quận. VD: Quận 7, Thủ Đức, Bình Thạnh"
    )
    du_an: Optional[str] = Field(
        None, 
        description="Tên dự án. VD: Vinhomes Grand Park, Sunrise Riverside"
    )
    toa: Optional[str] = Field(
        None, 
        description="Tên/số tòa nhà"
    )
    tang: Optional[int] = Field(
        None, 
        description="Số tầng"
    )
    
    # Property type
    property_type: Optional[str] = Field(
        None, 
        description="Loại BĐS: căn hộ, nhà phố, đất nền, biệt thự, văn phòng, phòng trọ"
    )
    transaction_type: Optional[str] = Field(
        None, 
        description="Loại giao dịch: buy (mua) hoặc rent (thuê)"
    )
    
    # Specific apartment
    ma_can: Optional[str] = Field(
        None, 
        description="Mã căn hộ cụ thể. VD: A1205, SKY-7.07, B-1803"
    )
    
    # Booking
    thoi_gian: Optional[str] = Field(
        None, 
        description="Thời gian hẹn. VD: 15:00 ngày 14/11, thứ 7 tuần sau"
    )
    sdt: Optional[str] = Field(
        None, 
        description="Số điện thoại liên hệ"
    )
    
    # Question topic
    chu_de: Optional[str] = Field(
        None, 
        description="Chủ đề hỏi: giá, pháp lý, tiện ích, vị trí, phí quản lý..."
    )
    
    @field_validator('so_phong_ngu', 'tang', mode='before')
    @classmethod
    def validate_positive_int(cls, v):
        if v is not None:
            try:
                v = int(v)
                return v if v > 0 else None
            except (ValueError, TypeError):
                return None
        return v
    
    @field_validator('huong', mode='before')
    @classmethod
    def validate_huong(cls, v):
        if v is None:
            return None
        if isinstance(v, str):
            return [v]
        if isinstance(v, list):
            return [h for h in v if h]
        return None


class NLUOutput(BaseModel):
    """
    Complete NLU output structure.
    Maps to workflow 1.1 Step 6 Output.
    
    Example output:
    {
        "intent": "search_apartment",
        "intent_confidence": 0.92,
        "slots": {
            "so_phong_ngu": 2,
            "gia_ban_max": 3000000000,
            "khu_vuc": "Quận 7"
        },
        "normalized_text": "Tìm căn hộ 2 phòng ngủ dưới 3 tỷ ở Quận 7",
        "reasoning": "User đang tìm căn hộ với tiêu chí cụ thể"
    }
    """
    intent: str = Field(
        ..., 
        description="Intent: search_apartment, show_details, book_appointment, ask_question, general_chat"
    )
    intent_confidence: float = Field(
        ..., 
        ge=0.0, 
        le=1.0,
        description="Confidence score từ 0.0 đến 1.0"
    )
    slots: SlotExtraction = Field(
        default_factory=SlotExtraction,
        description="Các slot trích xuất được"
    )
    normalized_text: str = Field(
        ..., 
        description="Câu query đã chuẩn hóa"
    )
    reasoning: Optional[str] = Field(
        None, 
        description="Giải thích tại sao chọn intent này"
    )
    
    @field_validator('intent', mode='before')
    @classmethod
    def validate_intent(cls, v):
        valid_intents = [
            "search_apartment",
            "show_details", 
            "book_appointment",
            "ask_question",
            "general_chat"
        ]
        if v not in valid_intents:
            # Map common variations
            intent_mapping = {
                "property_search": "search_apartment",
                "search": "search_apartment",
                "tìm kiếm": "search_apartment",
                "details": "show_details",
                "chi_tiet": "show_details",
                "booking": "book_appointment",
                "dat_lich": "book_appointment",
                "question": "ask_question",
                "hoi": "ask_question",
                "casual": "general_chat",
                "greeting": "general_chat",
                "chao": "general_chat",
            }
            return intent_mapping.get(v.lower(), "general_chat")
        return v
    
    @field_validator('intent_confidence', mode='before')
    @classmethod
    def validate_confidence(cls, v):
        try:
            v = float(v)
            return max(0.0, min(1.0, v))
        except (ValueError, TypeError):
            return 0.7  # Default confidence


def get_intent_parser() -> JsonOutputParser:
    """
    Get JSON parser for NLU output.
    
    Returns:
        JsonOutputParser configured for NLUOutput schema
    """
    return JsonOutputParser(pydantic_object=NLUOutput)


def get_format_instructions() -> str:
    """
    Get format instructions for the LLM prompt.
    
    Returns:
        String with JSON schema description
    """
    return """
Output phải là JSON với format sau:
{
    "intent": "search_apartment | show_details | book_appointment | ask_question | general_chat",
    "intent_confidence": 0.0 - 1.0,
    "slots": {
        "so_phong_ngu": number | null,
        "gia_ban_min": number (VND) | null,
        "gia_ban_max": number (VND) | null,
        "dien_tich_min": number (m2) | null,
        "dien_tich_max": number (m2) | null,
        "huong": ["Đông", "Tây"...] | null,
        "khu_vuc": "Quận 7" | null,
        "du_an": "Tên dự án" | null,
        "toa": "Tên tòa" | null,
        "property_type": "căn hộ | nhà phố | đất nền | biệt thự" | null,
        "transaction_type": "buy | rent" | null,
        "ma_can": "SKY-7.07" | null,
        "thoi_gian": "15:00 ngày 14/11" | null,
        "sdt": "0901234567" | null,
        "chu_de": "giá | pháp lý | tiện ích" | null
    },
    "normalized_text": "Câu query đã chuẩn hóa",
    "reasoning": "Giải thích ngắn gọn"
}

Lưu ý:
- Giá tiền phải convert sang VND: 3 tỷ = 3000000000, 50 triệu = 50000000
- Diện tích đơn vị m2
- Chỉ trả về các slot có giá trị, không trả về null
"""


def parse_nlu_response(response_text: str) -> NLUOutput:
    """
    Parse raw LLM response text to NLUOutput.
    Handles JSON extraction from markdown code blocks.
    
    Args:
        response_text: Raw text response from LLM
    
    Returns:
        Parsed NLUOutput object
    """
    import json
    import re
    
    # Clean markdown code blocks
    cleaned = response_text.strip()
    cleaned = re.sub(r"^```json\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^```\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE)
    cleaned = cleaned.strip()
    
    try:
        data = json.loads(cleaned)
        return NLUOutput(**data)
    except json.JSONDecodeError:
        # Fallback
        return NLUOutput(
            intent="general_chat",
            intent_confidence=0.5,
            slots=SlotExtraction(),
            normalized_text=response_text[:100],
            reasoning="Failed to parse JSON response"
        )
    except Exception as e:
        return NLUOutput(
            intent="general_chat",
            intent_confidence=0.5,
            slots=SlotExtraction(),
            normalized_text=response_text[:100],
            reasoning=f"Parse error: {str(e)}"
        )







