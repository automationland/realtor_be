"""
LangChain Components for Real Estate AI Chatbot
Implements 3-layer architecture:
- Layer 1.1: Understanding (NLU + Context Merge)
- Layer 1.2: Decision (Dialog Management)
- Layer 1.3: Response (NLG + Packaging + STM Update)
"""

from langchain_components.llm import get_llm
from langchain_components.memory import ConversationSTM, get_session_stm

__all__ = [
    "get_llm",
    "ConversationSTM",
    "get_session_stm",
]







