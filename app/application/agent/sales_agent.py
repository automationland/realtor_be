"""
Sales Agent - Main orchestrator for real estate chatbot
Coordinates: LangChain Agent (LangGraph) -> Tool Calling -> Services
"""

import logging
from typing import Dict, Any, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
# Direct import as requested/verified
from langchain.agents import create_agent 
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage

# Import tools
from app.application.agent.tools import get_tools_list
from app.infrastructure.config import get_settings

# Configure logger
logger = logging.getLogger("sales_agent")
logger.setLevel(logging.INFO)

class SalesAgent:
    """
    Sales Agent for Real Estate chatbot using LangChain create_agent (LangGraph backend).
    Handles conversation flow via Tool Calling.
    """
    
    def __init__(self, qdrant_service=None, embedding_service=None, gemini_service=None):
        """
        Initialize Sales Agent.
        """
        # Tools
        self.tools = get_tools_list()
        
        # LLM
        settings = get_settings()
        model_name = settings.gemini_model
        api_key = settings.gemini_api_key
        
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=0,
        )
        
        # System Prompt
        self.raw_system_prompt = """Bạn là trợ lý AI tư vấn bất động sản chuyên nghiệp tại Việt Nam.

Nhiệm vụ của bạn:
- Phân tích yêu cầu của người dùng.
- Quyết định tool phù hợp nhất để xử lý.
- Không trả lời dựa trên suy đoán nếu cần dữ liệu → phải gọi tool.
- Khi tool trả kết quả, hãy giải thích mạch lạc và đưa gợi ý thêm.
- Khi user thiếu thông tin để gọi tool → hãy hỏi bổ sung.

Nguyên tắc chọn tool:
1. `search_listings`: Khi tìm căn theo tiêu chí (khu vực, giá, phòng ngủ...). Ví dụ: "Tìm căn 2PN dưới 3 tỷ".
2. `get_listing_details`: Khi xem chi tiết theo ID hoặc ngữ cảnh cụ thể. Ví dụ: "Cho xem chi tiết căn TD-2210".
3. `compare_listings`: Khi so sánh 2-3 căn. Ví dụ: "So sánh căn A và B".
4. `suggest_similar_listings`: Khi muốn gợi ý căn giống. Ví dụ: "Tìm căn giống căn này".
5. `book_appointment`: Khi đặt lịch xem nhà. Ví dụ: "Đặt lịch xem căn này sáng mai".

Tránh:
- Không bịa đặt dữ liệu.
- Không đưa số liệu nếu không có từ tool hoặc context.
"""
        # Memory
        self.checkpointer = MemorySaver()
        
        # Setup Agent
        self._setup_agent()

    def _setup_agent(self):
        """Setup Agent using create_agent"""
        try:
            # Using create_agent exactly as in docs
            self.agent = create_agent(
                model=self.llm,
                tools=self.tools,
                system_prompt=SystemMessage(content=self.raw_system_prompt),
                checkpointer=self.checkpointer
            )
        except TypeError as e:
            # Fallback if system_prompt arg name differs in this version despite update
            logger.error(f"Failed to create agent with system_prompt: {e}")
            # Try 'prompt' or 'messages_modifier' as fallback strategies if needed
            # But we expect this to work now.
            raise e

    async def process_message(self, message: str, session_id: str = "default") -> Dict[str, Any]:
        """
        Process user message (API compatibility wrapper).
        """
        response_text = self.handle_message(message, session_id=session_id)
        
        return {
            "messages": [{
                "type": "text",
                "content": response_text
            }],
            "apartments": [], 
            "session_update": {
                "dialog_state": "IDLE"
            },
            "debug": {}
        }

    def handle_message(self, user_message: str, session_id: str = "default", intent: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> str:
        """
        Main handler for user messages.
        """
        try:
            config = {"configurable": {"thread_id": session_id}}
            
            # Invoke agent
            response = self.agent.invoke(
                {"messages": [{"role": "user", "content": user_message}]},
                config=config
            )
            
            # Extract output
            # LangGraph/create_agent returns state['messages'] list
            if response and "messages" in response and len(response["messages"]) > 0:
                last_msg = response["messages"][-1]
                content = last_msg.content
                if isinstance(content, list):
                    # Handle multimodal/block content (e.g. from Anthropic/Google)
                    text_parts = [block.get("text", "") for block in content if block.get("type") == "text"]
                    return "".join(text_parts)
                return content
                
            return "Xin lỗi, tôi không nhận được phản hồi từ hệ thống."
            
        except Exception as e:
            logger.error(f"Error handling message: {e}", exc_info=True)
            return f"Xin lỗi, có lỗi xảy ra: {str(e)}"

    def reset_session(self, session_id: str):
        pass 
    
    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        return {}
    
    async def quick_response(self, message: str, session_id: str = "default") -> str:
        return self.handle_message(message, session_id=session_id)

# Singleton
_agent_instance = None
def get_sales_agent():
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = SalesAgent()
    return _agent_instance
