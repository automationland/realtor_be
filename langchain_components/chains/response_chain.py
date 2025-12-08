"""
Response Chain - Layer 1.3: NLG + Packaging + STM Update
========================================================
Generates natural language responses based on action from Decision Layer.

Responsibilities:
1. Call appropriate API (Qdrant search, DB, Booking)
2. Generate natural language response (NLG)
3. Package results (messages + apartments + session_update)
4. Update STM state
"""

from typing import Dict, Any, List, Optional

from langchain_core.prompts import ChatPromptTemplate

from langchain_components.llm import get_llm
from langchain_components.memory import get_session_stm, ConversationSTM
from langchain_components.chains.decision_chain import ActionType, DecisionOutput
from langchain_components.retrievers.qdrant_retriever import get_apartment_retriever

from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# NLG TEMPLATES
# ============================================================================

# Static templates for simple responses
NLG_TEMPLATES = {
    ActionType.NO_RESULT: (
        "Hiện tại em chưa tìm được căn nào phù hợp với tiêu chí của anh/chị. "
        "Anh/chị có muốn điều chỉnh yêu cầu không ạ? "
        "Ví dụ: tăng ngân sách, đổi khu vực, hoặc giảm số phòng ngủ."
    ),
    ActionType.ASK_REPHRASE: (
        "Anh/chị mô tả lại giúp em rõ hơn được không ạ? "
        "Em muốn hiểu chính xác yêu cầu để tư vấn tốt nhất."
    ),
}

# Prompt for generating search results response
SEARCH_RESULT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """Bạn là chuyên viên tư vấn bất động sản chuyên nghiệp tại Việt Nam.

Nhiệm vụ: Giới thiệu các căn hộ tìm được cho khách hàng.

Yêu cầu:
- Giới thiệu ngắn gọn từng căn (mã căn, tòa, số phòng, giá, diện tích)
- Highlight điểm nổi bật nếu có (view đẹp, giá tốt, đầy đủ nội thất...)
- Nếu có nhiều căn, gợi ý 1-2 căn phù hợp nhất
- Hỏi khách muốn xem chi tiết căn nào
- Giọng văn thân thiện, chuyên nghiệp

### KẾT QUẢ TÌM KIẾM ({result_count} căn):
{search_results}
"""),
    ("human", "{query}")
])

# Prompt for smalltalk/general chat
SMALLTALK_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """Bạn là chuyên viên tư vấn bất động sản tại Việt Nam.

Phong cách:
- Thân thiện, nhiệt tình
- Tiếng Việt tự nhiên
- Sẵn sàng hỗ trợ tìm kiếm BĐS

Hãy trả lời ngắn gọn và gợi ý khách hàng về việc tìm kiếm bất động sản nếu phù hợp.
"""),
    ("human", "{query}")
])

# Prompt for RAG/Question answering
RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """Bạn là chuyên viên tư vấn bất động sản tại Việt Nam.

Nhiệm vụ: Trả lời câu hỏi của khách dựa trên thông tin có sẵn.

### THÔNG TIN THAM KHẢO:
{context}

Yêu cầu:
- Trả lời dựa trên thông tin có sẵn
- Nếu không có thông tin, nói rõ và đề xuất hỏi thêm
- Giọng văn chuyên nghiệp, dễ hiểu
"""),
    ("human", "{query}")
])


# ============================================================================
# RESPONSE GENERATOR
# ============================================================================

class ResponseGenerator:
    """
    Generates responses based on action from Decision Layer.
    Implements workflow 1.3.
    
    Output format:
    {
        "messages": [{"type": "text", "content": "..."}],
        "apartments": [...],
        "session_update": {"dialog_state": "...", "slots": {...}}
    }
    """
    
    def __init__(self):
        self.llm = get_llm()
        self.retriever = get_apartment_retriever()
        logger.info("Initialized ResponseGenerator")
    
    async def generate(
        self,
        decision: DecisionOutput,
        nlu_result: Dict[str, Any],
        session_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Generate response based on decision.
        
        Args:
            decision: Output from Decision Engine
            nlu_result: Output from NLU Chain
            session_id: Session ID for STM
        
        Returns:
            Response dict with messages, apartments, session_update
        """
        stm = get_session_stm(session_id)
        query = nlu_result.get("original_query", "")
        
        logger.info(f"Generating response for action: {decision.action}")
        
        # Route by action
        handlers = {
            ActionType.ASK_SLOT: self._handle_ask_slot,
            ActionType.SEARCH_LISTINGS: self._handle_search,
            ActionType.SHOW_DETAILS: self._handle_show_details,
            ActionType.BOOK_APPOINTMENT: self._handle_book_appointment,
            ActionType.RAG_LOOKUP: self._handle_rag_lookup,
            ActionType.NO_RESULT: self._handle_no_result,
            ActionType.ASK_REPHRASE: self._handle_ask_rephrase,
            ActionType.SMALLTALK: self._handle_smalltalk,
            ActionType.PRESENT_RESULTS: self._handle_present_results,
        }
        
        handler = handlers.get(decision.action, self._handle_smalltalk)
        
        try:
            return await handler(decision, query, stm)
        except Exception as e:
            logger.error(f"Error in response handler: {e}", exc_info=True)
            return self._build_error_response(str(e), stm)
    
    # =========================================================================
    # ACTION HANDLERS
    # =========================================================================
    
    async def _handle_ask_slot(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle ASK_SLOT action."""
        question = decision.payload.get(
            "question", 
            "Anh/chị vui lòng cung cấp thêm thông tin ạ."
        )
        
        stm.update_dialog_state("COLLECTING")
        stm.set_missing_slots(decision.payload.get("all_missing", []))
        stm.add_ai_message(question)
        
        return {
            "messages": [{"type": "text", "content": question}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_search(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle SEARCH_LISTINGS action with soft price filter fallback."""
        filters = decision.payload.get("filters", {})
        
        # Use STM filters if decision filters are empty
        if not filters:
            filters = stm.get_filters_for_search()
        
        logger.info(f"Searching with filters: {filters}")
        
        # Retrieve apartments (async)
        docs = await self.retriever.aretrieve(query, filters=filters)
        
        # SOFT FILTER: If no results and has price filter, try without price
        relaxed_filters = None
        if not docs and (filters.get("gia_ban_min") or filters.get("gia_ban_max")):
            relaxed_filters = {k: v for k, v in filters.items() 
                              if k not in ("gia_ban_min", "gia_ban_max")}
            
            if relaxed_filters:
                logger.info(f"No results with price filter, trying without price: {relaxed_filters}")
                docs = await self.retriever.aretrieve(query, filters=relaxed_filters)
        
        if not docs:
            return await self._handle_no_result(decision, query, stm)
        
        # Format search results for prompt
        search_results = "\n\n".join([
            f"**Căn {i+1}:**\n{doc.page_content}"
            for i, doc in enumerate(docs[:5])
        ])
        
        # Add note if price filter was relaxed
        price_note = ""
        if relaxed_filters is not None:
            gia_min = filters.get("gia_ban_min")
            gia_max = filters.get("gia_ban_max")
            if gia_min and gia_max:
                price_note = f"\n\n⚠️ **Lưu ý**: Không tìm thấy căn trong khoảng giá {gia_min/1e9:.1f}-{gia_max/1e9:.1f} tỷ. Em đang hiển thị các căn phù hợp tiêu chí khác (chưa có thông tin giá cụ thể)."
            elif gia_max:
                price_note = f"\n\n⚠️ **Lưu ý**: Không tìm thấy căn dưới {gia_max/1e9:.1f} tỷ. Em đang hiển thị các căn phù hợp tiêu chí khác."
        
        # Generate response via LLM
        prompt = SEARCH_RESULT_PROMPT.format(
            search_results=search_results,
            result_count=len(docs),
            query=query
        )
        
        response = await self.llm.ainvoke(prompt)
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        # Append price note if applicable
        if price_note:
            response_text += price_note
        
        # Update STM
        stm.update_dialog_state("PRESENTING")
        stm.set_missing_slots([])
        stm.add_ai_message(response_text)
        
        # Extract apartment data for frontend
        apartments = [
            {k: v for k, v in doc.metadata.items() if k != "point_id"}
            for doc in docs[:5]
        ]
        
        return {
            "messages": [{"type": "text", "content": response_text}],
            "apartments": apartments,
            "session_update": stm.to_dict(),
            "filter_relaxed": relaxed_filters is not None,
        }
    
    async def _handle_show_details(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle SHOW_DETAILS action."""
        ma_can = decision.payload.get("ma_can")
        
        # Get apartment details
        doc = await self.retriever.get_by_ma_can(ma_can)
        
        if not doc:
            return {
                "messages": [{
                    "type": "text", 
                    "content": f"Xin lỗi, em không tìm thấy căn {ma_can}. Anh/chị kiểm tra lại mã căn giúp em nhé."
                }],
                "apartments": [],
                "session_update": stm.to_dict()
            }
        
        apt = doc.metadata
        
        # Build detailed response
        detail_parts = [f"**Chi tiết căn {apt.get('ma_can', ma_can)}:**"]
        
        if apt.get("toa"):
            detail_parts.append(f"- Tòa: {apt['toa']}")
        if apt.get("tang"):
            detail_parts.append(f"- Tầng: {apt['tang']}")
        if apt.get("so_phong_ngu"):
            detail_parts.append(f"- Số phòng ngủ: {apt['so_phong_ngu']}")
        if apt.get("so_phong_wc"):
            detail_parts.append(f"- Số phòng WC: {apt['so_phong_wc']}")
        if apt.get("dien_tich"):
            detail_parts.append(f"- Diện tích: {apt['dien_tich']} m²")
        
        if apt.get("gia_ban"):
            price = apt["gia_ban"]
            if isinstance(price, (int, float)) and price > 0:
                if price >= 1_000_000_000:
                    detail_parts.append(f"- Giá: {price/1_000_000_000:.2f} tỷ VNĐ")
                else:
                    detail_parts.append(f"- Giá: {price/1_000_000:,.0f} triệu VNĐ")
        
        if apt.get("huong"):
            detail_parts.append(f"- Hướng: {apt['huong']}")
        if apt.get("view"):
            detail_parts.append(f"- View: {apt['view']}")
        if apt.get("noi_that"):
            detail_parts.append(f"- Nội thất: {apt['noi_that']}")
        if apt.get("nhu_cau"):
            detail_parts.append(f"- Tình trạng: {apt['nhu_cau']}")
        
        detail_parts.append("\nAnh/chị có muốn đặt lịch xem căn này không ạ?")
        
        detail_text = "\n".join(detail_parts)
        
        # Update STM
        stm.update_dialog_state("DETAIL")
        stm.set_last_viewed(ma_can)
        stm.add_ai_message(detail_text)
        
        return {
            "messages": [{"type": "text", "content": detail_text}],
            "apartments": [{k: v for k, v in apt.items() if k != "point_id"}],
            "session_update": stm.to_dict()
        }
    
    async def _handle_book_appointment(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle BOOK_APPOINTMENT action."""
        ma_can = decision.payload.get("ma_can")
        thoi_gian = decision.payload.get("thoi_gian")
        sdt = decision.payload.get("sdt")
        
        # TODO: Call actual booking API here
        # For now, just confirm
        
        msg = (
            f"✅ Em đã ghi nhận lịch hẹn xem căn **{ma_can}**\n"
            f"- Thời gian: {thoi_gian}\n"
            f"- Số điện thoại: {sdt}\n\n"
            f"Em sẽ liên hệ anh/chị để xác nhận trước giờ hẹn. "
            f"Cảm ơn anh/chị đã quan tâm!"
        )
        
        # Update STM
        stm.update_dialog_state("BOOKED")
        stm.state.last_booking = ma_can
        stm.add_ai_message(msg)
        
        return {
            "messages": [{"type": "text", "content": msg}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_rag_lookup(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle RAG_LOOKUP action for FAQ/knowledge queries."""
        topic = decision.payload.get("topic", "general")
        du_an = decision.payload.get("du_an")
        
        # Build search query
        search_query = query
        if du_an:
            search_query = f"{du_an} {query}"
        
        # Search for relevant information
        docs = await self.retriever.aretrieve(search_query, filters={})
        
        context = ""
        if docs:
            context = "\n\n".join([doc.page_content for doc in docs[:3]])
        else:
            context = "Không tìm thấy thông tin liên quan trong cơ sở dữ liệu."
        
        # Generate response via LLM
        prompt = RAG_PROMPT.format(context=context, query=query)
        response = await self.llm.ainvoke(prompt)
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        # Update STM
        stm.update_dialog_state("ANSWERED")
        stm.add_ai_message(response_text)
        
        return {
            "messages": [{"type": "text", "content": response_text}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_no_result(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle NO_RESULT action."""
        msg = NLG_TEMPLATES[ActionType.NO_RESULT]
        
        stm.update_dialog_state("COLLECTING")
        stm.add_ai_message(msg)
        
        return {
            "messages": [{"type": "text", "content": msg}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_ask_rephrase(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle ASK_REPHRASE action."""
        msg = NLG_TEMPLATES[ActionType.ASK_REPHRASE]
        
        stm.update_dialog_state("COLLECTING")
        stm.add_ai_message(msg)
        
        return {
            "messages": [{"type": "text", "content": msg}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_smalltalk(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle SMALLTALK action."""
        prompt = SMALLTALK_PROMPT.format(query=query)
        response = await self.llm.ainvoke(prompt)
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        stm.update_dialog_state("IDLE")
        stm.add_ai_message(response_text)
        
        return {
            "messages": [{"type": "text", "content": response_text}],
            "apartments": [],
            "session_update": stm.to_dict()
        }
    
    async def _handle_present_results(
        self, 
        decision: DecisionOutput, 
        query: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Handle PRESENT_RESULTS action (alias for search results display)."""
        # Reuse search handler
        return await self._handle_search(decision, query, stm)
    
    def _build_error_response(
        self, 
        error: str, 
        stm: ConversationSTM
    ) -> Dict[str, Any]:
        """Build error response."""
        msg = "Xin lỗi, em gặp sự cố khi xử lý yêu cầu. Anh/chị vui lòng thử lại sau."
        
        stm.add_ai_message(msg)
        
        return {
            "messages": [{"type": "text", "content": msg}],
            "apartments": [],
            "session_update": stm.to_dict(),
            "error": error
        }


# ============================================================================
# SINGLETON
# ============================================================================

_response_generator: Optional[ResponseGenerator] = None


def get_response_generator() -> ResponseGenerator:
    """Get singleton response generator instance."""
    global _response_generator
    if _response_generator is None:
        _response_generator = ResponseGenerator()
    return _response_generator


def reset_response_generator():
    """Reset response generator (for testing)."""
    global _response_generator
    _response_generator = None






