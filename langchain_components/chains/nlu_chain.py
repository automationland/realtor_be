"""
NLU Chain - Layer 1.1: Understanding Layer
==========================================
Implements: Preprocess → Intent Classification → Slot Extraction → Context Merge

Pipeline steps:
1. Preprocess (normalize text)
2. Intent Classification (via LLM)
3. Slot Extraction (via LLM, same call)
4. Load STM
5. Merge slots with context
6. Output structured NLU result
"""

from typing import Dict, Any, Optional
import json
import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser

from langchain_components.llm import get_precise_llm
from langchain_components.memory import ConversationSTM, get_session_stm
from langchain_components.output_parsers.intent_parser import (
    NLUOutput, 
    SlotExtraction,
    parse_nlu_response,
    get_format_instructions
)
from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# NLU PROMPT - Vietnamese Real Estate Domain
# ============================================================================

NLU_SYSTEM_PROMPT = """Bạn là AI chuyên phân tích câu hỏi bất động sản tiếng Việt.
Nhiệm vụ: Phân tích câu người dùng và trả về JSON chuẩn.

### 1. ĐỊNH NGHĨA INTENT (5 loại)
1. **search_apartment**: Tìm kiếm, mua, thuê căn hộ/BĐS
   - VD: "Tìm căn 2PN ở Q7 dưới 3 tỷ", "Cho thuê căn hộ Thủ Đức"
   
2. **show_details**: Xem chi tiết căn hộ cụ thể (cần mã căn)
   - VD: "Xem chi tiết căn A1205", "Căn đó có gì đặc biệt?"
   
3. **book_appointment**: Đặt lịch xem nhà
   - VD: "Đặt lịch xem căn này", "Tôi muốn hẹn xem nhà thứ 7"
   
4. **ask_question**: Hỏi về pháp lý, giá, tiện ích, vị trí
   - VD: "Phí quản lý bao nhiêu?", "Dự án có sổ đỏ chưa?"
   
5. **general_chat**: Chào hỏi, cảm ơn, chat xã giao
   - VD: "Xin chào", "Cảm ơn bạn"

### 2. QUY TẮC TRÍCH XUẤT SLOT
- **so_phong_ngu**: Số nguyên (2, 3...)
- **gia_ban_min/max**: Số VND đầy đủ
  - "3 tỷ" = 3000000000
  - "500 triệu" = 500000000  
  - "dưới 3 tỷ" → gia_ban_max: 3000000000
  - "từ 2 đến 4 tỷ" → gia_ban_min: 2000000000, gia_ban_max: 4000000000
- **dien_tich_min/max**: Số m2
- **huong**: List ["Đông", "Tây", "Nam", "Bắc", "Đông Nam", "Đông Bắc", "Tây Nam", "Tây Bắc"]
- **khu_vuc**: Tên quận/huyện chuẩn hóa
  - "q7" → "Quận 7"
  - "thủ đức" → "Thủ Đức"
- **du_an**: Tên dự án đầy đủ
- **property_type**: "căn hộ", "nhà phố", "đất nền", "biệt thự", "văn phòng", "phòng trọ"
- **transaction_type**: "buy" (mua) hoặc "rent" (thuê/cho thuê)

### 3. CONTEXT HIỆN TẠI
{context}

### 4. LỊCH SỬ HỘI THOẠI GẦN ĐÂY
{chat_history}

### 5. OUTPUT FORMAT (JSON)
{format_instructions}
"""

NLU_PROMPT = ChatPromptTemplate.from_messages([
    ("system", NLU_SYSTEM_PROMPT),
    ("human", "{query}")
])


# ============================================================================
# PREPROCESSING FUNCTIONS
# ============================================================================

def preprocess_query(query: str) -> str:
    """
    Preprocess user query - Step 1 of pipeline.
    
    Normalizations:
    - Lowercase common abbreviations
    - Normalize numbers
    - Clean whitespace
    """
    if not query:
        return ""
    
    text = query.strip()
    
    # Normalize district abbreviations
    district_mappings = {
        r'\bq\.?(\d+)\b': r'Quận \1',
        r'\bq(\d+)\b': r'Quận \1',
        r'\bQ(\d+)\b': r'Quận \1',
        r'\btđ\b': 'Thủ Đức',
        r'\bbt\b': 'Bình Thạnh',
        r'\bgv\b': 'Gò Vấp',
        r'\btb\b': 'Tân Bình',
        r'\btp\b': 'Tân Phú',
        r'\bpn\b': 'Phú Nhuận',
    }
    
    for pattern, replacement in district_mappings.items():
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    # Normalize room count
    text = re.sub(r'(\d+)\s*pn\b', r'\1 phòng ngủ', text, flags=re.IGNORECASE)
    text = re.sub(r'(\d+)\s*wc\b', r'\1 phòng WC', text, flags=re.IGNORECASE)
    
    # Normalize direction abbreviations
    direction_mappings = {
        r'\bĐN\b': 'Đông Nam',
        r'\bĐB\b': 'Đông Bắc', 
        r'\bTN\b': 'Tây Nam',
        r'\bTB\b': 'Tây Bắc',
    }
    
    for pattern, replacement in direction_mappings.items():
        text = re.sub(pattern, replacement, text)
    
    # Clean multiple whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text


def clean_llm_response(text: str) -> str:
    """Clean LLM response to extract JSON."""
    if not text:
        return "{}"
    
    # Remove markdown code blocks
    cleaned = re.sub(r"^```json\s*", "", text, flags=re.MULTILINE)
    cleaned = re.sub(r"^```\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE)
    
    return cleaned.strip()


# ============================================================================
# NLU CHAIN CLASS
# ============================================================================

class NLUChain:
    """
    LangChain-based NLU Pipeline.
    Replaces: IntentClassifier + ContextMerger
    
    Usage:
        nlu = get_nlu_chain()
        result = await nlu.process("Tìm căn 2PN Q7 dưới 3 tỷ", session_id="user123")
    """
    
    def __init__(self):
        self.llm = get_precise_llm()  # Low temperature for NLU
        self.format_instructions = get_format_instructions()
        logger.info("Initialized NLUChain")
    
    async def process(
        self, 
        query: str, 
        session_id: str = "default"
    ) -> Dict[str, Any]:     
        """
        Process user query through NLU pipeline.
        
        Args:
            query: User's input text
            session_id: Session ID for STM management
        
        Returns:
            Dict with:
            - intent: Detected intent
            - intent_confidence: Confidence score
            - payload: { filters: {...} }
            - normalized_text: Preprocessed query
            - context: Updated STM state
            - original_query: Original input
        """
        try:
            # Step 1: Preprocess
            preprocessed_query = preprocess_query(query)
            logger.debug(f"Preprocessed: {query} → {preprocessed_query}")
            
            # Step 4: Load STM
            stm = get_session_stm(session_id)
            context_str = stm.get_context_string()
            chat_history = stm.get_chat_history_string()
            
            # Step 2 & 3: Intent + Slot Extraction via LLM
            prompt = NLU_PROMPT.format(
                context=context_str,
                chat_history=chat_history,
                format_instructions=self.format_instructions,
                query=preprocessed_query
            )
            
            # Call LLM (async)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content if hasattr(response, 'content') else str(response)
            
            logger.debug(f"LLM Response: {response_text[:200]}...")
            
            # Parse response
            nlu_output = parse_nlu_response(response_text)
            
            # Step 5: Merge slots into STM
            slots_dict = nlu_output.slots.model_dump(exclude_none=True)
            stm.merge_slots(slots_dict, nlu_output.intent_confidence)
            
            # Update STM state
            stm.set_last_intent(nlu_output.intent)
            stm.add_user_message(query)
            
            # Step 6: Build final output
            result = {
                "intent": nlu_output.intent,
                "intent_confidence": nlu_output.intent_confidence,
                "payload": {
                    "filters": stm.get_filters_for_search(),
                    "raw_slots": slots_dict,
                },
                "normalized_text": nlu_output.normalized_text or preprocessed_query,
                "context": stm.to_dict(),
                "original_query": query,
                "reasoning": nlu_output.reasoning,
            }
            
            logger.info(f"NLU Result: intent={result['intent']}, confidence={result['intent_confidence']:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"NLU Pipeline Error: {e}", exc_info=True)
            
            # Fallback response
            return {
                "intent": "general_chat",
                "intent_confidence": 0.5,
                "payload": {"filters": {}},
                "normalized_text": query,
                "context": get_session_stm(session_id).to_dict(),
                "original_query": query,
                "error": str(e),
            }
    
    async def quick_classify(self, query: str) -> str:
        """
        Quick intent classification without full processing.
        Useful for routing decisions.
        
        Args:
            query: User query
            
        Returns:
            Intent string
        """
        # Check simple patterns first
        query_lower = query.lower().strip()
        
        greetings = ["xin chào", "chào", "hello", "hi", "hey"]
        thanks = ["cảm ơn", "thanks", "thank you", "cám ơn"]
        
        if any(g in query_lower for g in greetings):
            return "general_chat"
        
        if any(t in query_lower for t in thanks):
            return "general_chat"
        
        # Real estate keywords → search
        search_keywords = [
            "tìm", "kiếm", "mua", "thuê", "cần", "muốn",
            "căn hộ", "nhà", "phòng", "giá", "tỷ", "triệu",
            "quận", "huyện", "dự án"
        ]
        
        if any(k in query_lower for k in search_keywords):
            return "search_apartment"
        
        # Default to general
        return "general_chat"


# ============================================================================
# SINGLETON
# ============================================================================

_nlu_chain: Optional[NLUChain] = None


def get_nlu_chain() -> NLUChain:
    """Get singleton NLU chain instance."""
    global _nlu_chain
    if _nlu_chain is None:
        _nlu_chain = NLUChain()
    return _nlu_chain


def reset_nlu_chain():
    """Reset NLU chain (for testing)."""
    global _nlu_chain
    _nlu_chain = None



