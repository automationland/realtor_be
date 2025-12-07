"""
LangChain LLM Wrapper for Gemini
================================
Provides LangChain-compatible interface for Google Gemini.
Maps to existing GeminiService configuration.
"""

import os
from typing import Optional
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.language_models import BaseChatModel

load_dotenv()

# Logger
from utils.logger import get_logger
logger = get_logger(__name__)


def get_langchain_llm(
    model_name: Optional[str] = None,
    temperature: float = 0.7,
    api_key: Optional[str] = None,
    max_output_tokens: int = 2048,
) -> BaseChatModel:
    """
    Get LangChain-compatible Gemini LLM.
    
    Args:
        model_name: Gemini model name (default from env GEMINI_MODEL_NAME)
        temperature: Temperature for generation (0.0 - 1.0)
        api_key: API key (default from env GEMINI_API_KEY)
        max_output_tokens: Maximum tokens in response
    
    Returns:
        ChatGoogleGenerativeAI instance
    
    Example:
        >>> llm = get_langchain_llm(temperature=0.3)
        >>> response = await llm.ainvoke("Hello")
    """
    _model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
    _api_key = api_key or os.getenv("GEMINI_API_KEY")
    
    if not _api_key:
        raise ValueError("GEMINI_API_KEY not found in environment variables")
    
    llm = ChatGoogleGenerativeAI(
        model=_model_name,
        google_api_key=_api_key,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        convert_system_message_to_human=True,  # Gemini compatibility
    )
    
    logger.info(f"Initialized LangChain LLM: {_model_name}")
    return llm


# Singleton instances for different use cases
_llm_default: Optional[BaseChatModel] = None
_llm_precise: Optional[BaseChatModel] = None  # For NLU (low temperature)


def get_llm() -> BaseChatModel:
    """
    Get singleton default LLM instance.
    Temperature: 0.7 (balanced)
    """
    global _llm_default
    if _llm_default is None:
        _llm_default = get_langchain_llm(temperature=0.7)
    return _llm_default


def get_precise_llm() -> BaseChatModel:
    """
    Get singleton precise LLM instance for NLU tasks.
    Temperature: 0.2 (more deterministic)
    """
    global _llm_precise
    if _llm_precise is None:
        _llm_precise = get_langchain_llm(temperature=0.2)
    return _llm_precise


def reset_llm_instances():
    """Reset singleton instances (useful for testing)."""
    global _llm_default, _llm_precise
    _llm_default = None
    _llm_precise = None






