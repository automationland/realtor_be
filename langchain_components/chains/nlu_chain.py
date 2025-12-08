"""
NLU Chain - Layer 1.1: Understanding Layer (Enhanced)
======================================================
Implements: Fast Path → Preprocess → Intent Classification → Slot Extraction → Context Merge

Pipeline steps:
1. Fast Path Check (rules-based, skip LLM for simple intents)
2. Preprocess (tokenize Vietnamese, normalize, regex extract)
3. Intent Classification (via LLM with pre-extracted hints)
4. Slot Extraction (via LLM, same call)
5. Load STM
6. Merge slots with context (pre-extracted + LLM-extracted)
7. Output structured NLU result

Integration:
- FastClassifier: Quick intent detection for greetings, thanks, simple queries
- NLUPreprocessor: Vietnamese tokenization + regex entity extraction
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
from langchain_components.preprocessor import get_preprocessor, NLUPreprocessor
from langchain_components.fast_classifier import get_fast_classifier, FastClassifier

from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# NLU PROMPT - Vietnamese Real Estate Domain (Enhanced with pre-extracted hints)
# ============================================================================

NLU_SYSTEM_PROMPT = """Bạn là AI chuyên phân tích câu hỏi bất động sản tiếng Việt.
Nhiệm vụ: Phân tích câu người dùng và trả về JSON chuẩn.

### 1. ĐỊNH NGHĨA INTENT (5 loại)
1. **search_apartment**: Tìm kiếm, mua, thuê căn hộ/BĐS
   - VD: "Tìm căn 2PN ở Q7 dưới 3 tỷ", "Cho thuê căn hộ Thủ Đức"
   
2. **show_details**: Xem chi tiết căn hộ cụ thể (cần mã căn)
   - VD: "Xem chi tiết căn SKY-7.07", "Căn A1205 có gì đặc biệt?"
   
3. **book_appointment**: Đặt lịch xem nhà
   - VD: "Đặt lịch xem căn này", "Tôi muốn hẹn xem nhà thứ 7"
   
4. **ask_question**: Hỏi về pháp lý, giá, tiện ích, vị trí
   - VD: "Phí quản lý bao nhiêu?", "Dự án có sổ đỏ chưa?"
   
5. **general_chat**: Chào hỏi, cảm ơn, chat xã giao
   - VD: "Xin chào", "Cảm ơn bạn"

### 2. QUY TẮC TRÍCH XUẤT SLOT
- **so_phong_ngu**: Số nguyên (2, 3...)
- **so_phong_wc**: Số nguyên WC/toilet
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
- **ma_can**: Mã căn hộ (VD: SKY-7.07, A1205, B-1803)
- **property_type**: "căn hộ", "nhà phố", "đất nền", "biệt thự", "văn phòng", "phòng trọ"
- **transaction_type**: "buy" (mua) hoặc "rent" (thuê/cho thuê)
- **thoi_gian**: Thời gian hẹn xem nhà
- **sdt**: Số điện thoại liên hệ

### 3. CONTEXT HIỆN TẠI
{context}

### 4. LỊCH SỬ HỘI THOẠI GẦN ĐÂY
{chat_history}

### 5. GỢI Ý TỪ HỆ THỐNG (Pre-extracted)
{pre_extracted_hints}

### 6. OUTPUT FORMAT (JSON)
{format_instructions}
"""

NLU_PROMPT = ChatPromptTemplate.from_messages([
    ("system", NLU_SYSTEM_PROMPT),
    ("human", "{query}")
])


# ============================================================================
# PREPROCESSING FUNCTIONS (Legacy - kept for compatibility)
# ============================================================================

def preprocess_query(query: str) -> str:
    """
    Basic preprocess user query.
    Note: This is now mostly handled by NLUPreprocessor.
    Kept for backward compatibility.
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
# NLU CHAIN CLASS (ENHANCED)
# ============================================================================

class NLUChain:
    """
    Enhanced LangChain-based NLU Pipeline.
    
    Features:
    - Fast path for simple intents (greetings, thanks, apartment codes)
    - Vietnamese tokenization with pyvi
    - Regex-based pre-extraction for common entities
    - LLM classification with pre-extracted hints
    - Confidence-weighted slot merging
    
    Usage:
        nlu = get_nlu_chain()
        result = await nlu.process("Tìm căn 2PN Q7 dưới 3 tỷ", session_id="user123")
    """
    
    def __init__(self):
        self.llm = get_precise_llm()  # Low temperature for NLU
        self.format_instructions = get_format_instructions()
        self.preprocessor: NLUPreprocessor = get_preprocessor()
        self.fast_classifier: FastClassifier = get_fast_classifier()
        logger.info("Initialized NLUChain (Enhanced with Preprocessor + FastClassifier)")
    
    async def process(
        self, 
        query: str, 
        session_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Process user query through enhanced NLU pipeline.
        
        Args:
            query: User's input text
            session_id: Session ID for STM management
        
        Returns:
            Dict with:
            - intent: Detected intent
            - intent_confidence: Confidence score
            - payload: { filters: {...}, raw_slots: {...} }
            - normalized_text: Preprocessed query
            - context: Updated STM state
            - original_query: Original input
            - fast_path: True if skipped LLM
        """
        try:
            # ================================================================
            # Step 1: FAST PATH CHECK (Skip LLM for simple intents)
            # ================================================================
            fast_result = self.fast_classifier.classify(query)
            
            if fast_result:
                logger.info(f"Fast path hit: intent={fast_result['intent']}")
                return await self._build_fast_response(fast_result, query, session_id)
            
            # ================================================================
            # Step 2: ADVANCED PREPROCESSING
            # ================================================================
            preprocess_result = self.preprocessor.process(query)
            preprocessed_query = preprocess_result["normalized_text"]
            pre_extracted_slots = preprocess_result["pre_extracted_slots"]
            
            # Also apply legacy preprocessing for additional normalization
            preprocessed_query = preprocess_query(preprocessed_query) or preprocessed_query
            
            logger.debug(f"Preprocessed: '{query}' → '{preprocessed_query}'")
            logger.debug(f"Pre-extracted slots: {pre_extracted_slots}")
            
            # ================================================================
            # Step 3: LOAD STM CONTEXT
            # ================================================================
            stm = get_session_stm(session_id)
            context_str = stm.get_context_string()
            chat_history = stm.get_chat_history_string()
            
            # Format pre-extracted hints for LLM
            pre_extracted_hints = self._format_pre_extracted_hints(pre_extracted_slots)
            
            # ================================================================
            # Step 4: INTENT + SLOT EXTRACTION VIA LLM
            # ================================================================
            prompt = NLU_PROMPT.format(
                context=context_str,
                chat_history=chat_history,
                pre_extracted_hints=pre_extracted_hints,
                format_instructions=self.format_instructions,
                query=preprocessed_query
            )
            
            # Call LLM (async)
            response = await self.llm.ainvoke(prompt)
            response_text = response.content if hasattr(response, 'content') else str(response)
            
            logger.debug(f"LLM Response: {response_text[:200]}...")
            
            # Parse LLM response
            nlu_output = parse_nlu_response(response_text)
            
            # ================================================================
            # Step 5: MERGE SLOTS (Pre-extracted + LLM-extracted)
            # ================================================================
            llm_slots = nlu_output.slots.model_dump(exclude_none=True)
            
            # Merge: Pre-extracted slots are used as fallback if LLM didn't extract
            merged_slots = self._merge_extracted_slots(pre_extracted_slots, llm_slots)
            
            # Merge into STM with confidence weighting
            stm.merge_slots(merged_slots, nlu_output.intent_confidence)
            
            # Update STM state
            stm.set_last_intent(nlu_output.intent)
            stm.add_user_message(query)
            
            # ================================================================
            # Step 6: BUILD FINAL OUTPUT
            # ================================================================
            result = {
                "intent": nlu_output.intent,
                "intent_confidence": nlu_output.intent_confidence,
                "payload": {
                    "filters": stm.get_filters_for_search(),
                    "raw_slots": merged_slots,
                },
                "normalized_text": nlu_output.normalized_text or preprocessed_query,
                "context": stm.to_dict(),
                "original_query": query,
                "reasoning": nlu_output.reasoning,
                "fast_path": False,
                "pre_extracted": pre_extracted_slots,
            }
            
            logger.info(f"NLU Result: intent={result['intent']}, confidence={result['intent_confidence']:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"NLU Pipeline Error: {e}", exc_info=True)
            
            # Fallback response
            return {
                "intent": "general_chat",
                "intent_confidence": 0.5,
                "payload": {"filters": {}, "raw_slots": {}},
                "normalized_text": query,
                "context": get_session_stm(session_id).to_dict(),
                "original_query": query,
                "error": str(e),
                "fast_path": False,
            }
    
    async def _build_fast_response(
        self,
        fast_result: Dict[str, Any],
        query: str,
        session_id: str
    ) -> Dict[str, Any]:
        """
        Build response for fast path hits.
        Updates STM and returns standardized response.
        """
        stm = get_session_stm(session_id)
        
        intent = fast_result["intent"]
        slots = fast_result.get("slots", {})
        confidence = fast_result.get("intent_confidence", 1.0)
        answer = fast_result.get("answer")
        
        # Merge slots into STM
        if slots:
            stm.merge_slots(slots, confidence)
        
        # Update STM
        stm.set_last_intent(intent)
        stm.add_user_message(query)
        
        # Add AI message if there's a pre-defined answer
        if answer:
            stm.add_ai_message(answer)
        
        return {
            "intent": intent,
            "intent_confidence": confidence,
            "payload": {
                "filters": stm.get_filters_for_search(),
                "raw_slots": slots,
            },
            "normalized_text": query,
            "context": stm.to_dict(),
            "original_query": query,
            "fast_path": True,
            "answer": answer,
            "source": fast_result.get("source", "rules"),
        }
    
    def _format_pre_extracted_hints(self, pre_extracted: Dict[str, Any]) -> str:
        """
        Format pre-extracted slots as hints for LLM.
        This helps LLM validate and potentially override.
        """
        if not pre_extracted:
            return "Không có gợi ý từ regex."
        
        hints = []
        slot_labels = {
            "so_phong_ngu": "Số phòng ngủ",
            "so_phong_wc": "Số WC",
            "gia_ban_min": "Giá tối thiểu",
            "gia_ban_max": "Giá tối đa",
            "dien_tich_min": "Diện tích tối thiểu",
            "dien_tich_max": "Diện tích tối đa",
            "huong": "Hướng",
            "khu_vuc": "Khu vực",
            "ma_can": "Mã căn",
            "sdt": "Số điện thoại",
        }
        
        for key, value in pre_extracted.items():
            label = slot_labels.get(key, key)
            # Format price nicely
            if key in ("gia_ban_min", "gia_ban_max") and isinstance(value, (int, float)):
                if value >= 1_000_000_000:
                    value_str = f"{value / 1_000_000_000:.1f} tỷ"
                else:
                    value_str = f"{value / 1_000_000:.0f} triệu"
                hints.append(f"- {label}: {value_str} ({value:,} VND)")
            else:
                hints.append(f"- {label}: {value}")
        
        return "Regex đã phát hiện:\n" + "\n".join(hints)
    
    def _merge_extracted_slots(
        self, 
        pre_extracted: Dict[str, Any], 
        llm_extracted: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Merge pre-extracted (regex) slots with LLM-extracted slots.
        
        Strategy:
        - LLM takes priority (it has more context understanding)
        - Pre-extracted used as fallback for slots LLM missed
        """
        merged = dict(pre_extracted)  # Start with pre-extracted
        
        # LLM values override pre-extracted
        for key, value in llm_extracted.items():
            if value is not None and value != "" and value != []:
                merged[key] = value
        
        return merged
    
    async def quick_classify(self, query: str) -> str:
        """
        Quick intent classification without full processing.
        Now uses FastClassifier for better accuracy.
        
        Args:
            query: User query
            
        Returns:
            Intent string
        """
        # Try fast classifier first
        fast_result = self.fast_classifier.classify(query)
        if fast_result:
            return fast_result["intent"]
        
        # Fallback to keyword-based classification
        query_lower = query.lower().strip()
        
        # Check for property-related keywords
        if self.fast_classifier.is_property_related(query_lower):
            # Check for specific patterns
            if any(kw in query_lower for kw in ["chi tiết", "thông tin căn", "xem căn"]):
                return "show_details"
            if any(kw in query_lower for kw in ["đặt lịch", "hẹn xem", "book"]):
                return "book_appointment"
            if any(kw in query_lower for kw in ["hỏi", "giá", "phí", "pháp lý"]):
                return "ask_question"
            return "search_apartment"
        
        # Default to general chat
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
