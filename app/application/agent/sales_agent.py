"""
Sales Agent - Main orchestrator for real estate chatbot
Coordinates: LangChain Agent (LangGraph) -> Tool Calling -> Services
"""

import asyncio
import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Dict, Any, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
# Direct import as requested/verified
from langchain.agents import create_agent 
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage

# Import tools
from app.application.agent.tools import get_tools_list
from app.application.agent.tools.faq_tools import search_project_faq
from app.infrastructure.config import get_settings

# Configure logger
logger = logging.getLogger("sales_agent")
logger.setLevel(logging.INFO)

_SYSTEM_PROMPT_PATH = Path(__file__).with_name("prompts") / "sales_agent_system.md"


def _load_system_prompt() -> str:
    try:
        return _SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Không đọc được system prompt: {_SYSTEM_PROMPT_PATH}") from exc

_PROJECT_ALIASES = {
    "VINHOMES-GREEN-PARADISE": ("vinhomes green paradise", "green paradise"),
    "VINHOMES-HAI-VAN-BAY": ("vinhomes hai van bay", "hai van bay"),
    "VINHOMES-SAI-GON-PARK": ("vinhomes sai gon park", "sai gon park"),
    "QTOPIA-PHUOC-HAI": ("qtopia phuoc hai", "qtopia"),
    "LA-PURA": ("la pura", "lapura"),
}
_FAQ_TERMS = (
    "tien ich", "phap ly", "chinh sach", "thanh toan", "ban giao", "phi ",
    "vi tri", "tien do", "khi nao", "bao gom", "dieu kien", "quy trinh",
    "so huu", "dien tich", "chu dau tu", "mat bang", "cam ket", "cong dong",
)
_LISTING_TERMS = (
    "tim can", "tim nha", "danh sach can", "ma can", "so sanh can", "dat lich",
    "ban do", "tren map", "can nao", "con can nao", "loc can",
)


def _plain_text(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    return re.sub(r"\s+", " ", "".join(c for c in normalized if unicodedata.category(c) != "Mn")).strip()


def _project_faq_request(message: str) -> tuple[str, str] | None:
    """Return project-scoped FAQ query when the user clearly asks project info."""
    text = _plain_text(message)
    if any(term in text for term in ("ccmg", "on thi", "chung chi moi gioi", "thi chung chi")):
        return None
    if any(term in text for term in _LISTING_TERMS):
        return None
    project_code = next(
        (
            code
            for code, aliases in _PROJECT_ALIASES.items()
            if any(alias in text for alias in aliases)
        ),
        None,
    )
    if not project_code or not ("?" in message or any(term in text for term in _FAQ_TERMS)):
        return None
    return project_code, message


def _verified_project_faq_answer(message: str) -> str | None:
    faq_request = _project_faq_request(message)
    if faq_request is None:
        return None
    project_code, query = faq_request
    try:
        result = _lookup_project_faq(query, project_code)
    except (TypeError, ValueError):
        result = {'status': 'retrieval_error'}
    matches = result.get('results', [])
    if result.get('status') in {'ambiguous', 'ambiguous_preview'}:
        options = result.get('clarify', [])
        if options:
            return 'Mình tìm thấy vài mục liên quan. Anh/chị muốn hỏi mục nào?\n' + '\n'.join(
                f'• {option}' for option in options
            )
        return 'Anh/chị muốn hỏi cụ thể tiện ích, pháp lý, chính sách hay chi phí nào của dự án?'
    if result.get('status') not in {'matched', 'preview_unverified'} or not matches:
        return (
            "Mình chưa tìm thấy FAQ đã xác minh phù hợp cho dự án này nên sẽ không suy đoán. "
            "Bạn có thể hỏi rõ thêm hoặc để nhân viên tư vấn kiểm tra giúp."
        )
    match = matches[0]
    warning = f"⚠️ {result['warning']}\n\n" if result.get('status') == 'preview_unverified' else ''
    return (
        f"{warning}{match['answer']}\n\n"
        f"Nguồn: {match['source']}, {match['topic']}, câu {match['faq_code']}. "
        f"Phiên bản nguồn: {match['source_version'] or 'chưa ghi nhận'}."
    )


def _lookup_project_faq(query: str, project_code: str) -> dict:
    return json.loads(search_project_faq.invoke({'query': query, 'project_code': project_code}))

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
        
        # Load the prompt from a separate editable text resource.
        self.raw_system_prompt = _load_system_prompt()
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
        # The agent's LangChain invocation is synchronous. Keep provider retries
        # from blocking FastAPI's event loop and unrelated UI/API requests.
        response_text = await asyncio.to_thread(
            self.handle_message,
            message,
            session_id=session_id,
        )
        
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
            faq_answer = _verified_project_faq_answer(user_message)
            if faq_answer is not None:
                return faq_answer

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
        return await asyncio.to_thread(
            self.handle_message,
            message,
            session_id=session_id,
        )

# Singleton
_agent_instance = None
def get_sales_agent():
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = SalesAgent()
    return _agent_instance
