"""
LangChain Sales Agent - Main Orchestrator
==========================================
Combines: NLU Chain → Decision Engine → Response Generator

Implements the 3-layer architecture:
- Layer 1.1: Understanding (NLU + Context Merge)
- Layer 1.2: Decision (Dialog Management)
- Layer 1.3: Response (NLG + Packaging + STM Update)
"""

from typing import Dict, Any, Optional
import time

from langchain_components.chains.nlu_chain import get_nlu_chain, NLUChain
from langchain_components.chains.decision_chain import get_decision_engine, DecisionEngine
from langchain_components.chains.response_chain import get_response_generator, ResponseGenerator
from langchain_components.memory import get_session_stm, clear_session_stm

from utils.logger import get_logger

logger = get_logger(__name__)


class LangChainSalesAgent:
    """
    Main agent orchestrating the 3-layer architecture.
    
    Flow:
    1. User message → NLU Chain (Layer 1.1)
       - Intent classification
       - Slot extraction
       - Context merge with STM
    
    2. NLU Result → Decision Engine (Layer 1.2)
       - Check required slots
       - Determine action (SEARCH, ASK_SLOT, etc.)
    
    3. Decision → Response Generator (Layer 1.3)
       - Execute action (Qdrant search, etc.)
       - Generate natural language response
       - Update STM
    
    Usage:
        agent = get_sales_agent()
        response = await agent.process_message("Tìm căn 2PN Q7 dưới 3 tỷ", session_id="user123")
    """
    
    def __init__(self):
        self.nlu_chain: NLUChain = get_nlu_chain()
        self.decision_engine: DecisionEngine = get_decision_engine()
        self.response_generator: ResponseGenerator = get_response_generator()
        logger.info("Initialized LangChainSalesAgent")
    
    async def process_message(
        self,
        message: str,
        session_id: str = "default"
    ) -> Dict[str, Any]:
        """
        Process user message through the full pipeline.
        
        Args:
            message: User's input message
            session_id: Session ID for conversation tracking
        
        Returns:
            Response dict with:
            - messages: List of response messages
            - apartments: List of apartment data (if any)
            - session_update: Updated session state
            - debug: Debug information (optional)
        """
        start_time = time.time()
        
        try:
            # ================================================================
            # Layer 1.1: Understanding (NLU + Context Merge)
            # ================================================================
            logger.info(f"[Session {session_id}] Processing: {message[:50]}...")
            
            nlu_result = await self.nlu_chain.process(message, session_id)
            
            nlu_time = time.time() - start_time
            logger.debug(f"NLU completed in {nlu_time:.2f}s: intent={nlu_result.get('intent')}")
            
            # ================================================================
            # Layer 1.2: Decision (Dialog Management)
            # ================================================================
            decision = self.decision_engine.decide(nlu_result)
            
            decision_time = time.time() - start_time - nlu_time
            logger.debug(f"Decision completed in {decision_time:.4f}s: action={decision.action}")
            
            # ================================================================
            # Layer 1.3: Response (NLG + Packaging + STM Update)
            # ================================================================
            response = await self.response_generator.generate(
                decision=decision,
                nlu_result=nlu_result,
                session_id=session_id
            )
            
            total_time = time.time() - start_time
            logger.info(f"[Session {session_id}] Response generated in {total_time:.2f}s")
            
            # Add debug info
            response["debug"] = {
                "intent": nlu_result.get("intent"),
                "intent_confidence": nlu_result.get("intent_confidence"),
                "action": decision.action.value,
                "action_payload": decision.payload,
                "filters": nlu_result.get("payload", {}).get("filters", {}),
                "processing_time_ms": int(total_time * 1000),
                "nlu_time_ms": int(nlu_time * 1000),
            }
            
            return response
            
        except Exception as e:
            logger.error(f"[Session {session_id}] Error processing message: {e}", exc_info=True)
            
            # Return error response
            return {
                "messages": [{
                    "type": "text",
                    "content": "Xin lỗi, em gặp sự cố khi xử lý yêu cầu. Anh/chị vui lòng thử lại."
                }],
                "apartments": [],
                "session_update": {
                    "dialog_state": "IDLE",
                    "slots": {},
                    "missing_slots": [],
                },
                "error": str(e),
                "debug": {
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                }
            }
    
    def reset_session(self, session_id: str):
        """
        Reset session memory.
        
        Args:
            session_id: Session ID to reset
        """
        clear_session_stm(session_id)
        logger.info(f"Reset session: {session_id}")
    
    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        """
        Get current session state.
        
        Args:
            session_id: Session ID
        
        Returns:
            Session state dict
        """
        stm = get_session_stm(session_id)
        return stm.to_dict()
    
    async def quick_response(
        self,
        message: str,
        session_id: str = "default"
    ) -> str:
        """
        Quick response - returns just the text response.
        Useful for simple integrations.
        
        Args:
            message: User message
            session_id: Session ID
        
        Returns:
            Response text string
        """
        result = await self.process_message(message, session_id)
        
        messages = result.get("messages", [])
        if messages:
            return messages[0].get("content", "")
        
        return "Xin lỗi, em không thể xử lý yêu cầu này."


# ============================================================================
# SINGLETON
# ============================================================================

_agent: Optional[LangChainSalesAgent] = None


def get_sales_agent() -> LangChainSalesAgent:
    """
    Get singleton sales agent instance.
    
    Returns:
        LangChainSalesAgent instance
    """
    global _agent
    if _agent is None:
        _agent = LangChainSalesAgent()
    return _agent


def reset_sales_agent():
    """Reset sales agent (for testing)."""
    global _agent
    _agent = None


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

async def chat(
    message: str, 
    session_id: str = "default"
) -> Dict[str, Any]:
    """
    Convenience function for chat.
    
    Args:
        message: User message
        session_id: Session ID
    
    Returns:
        Full response dict
    
    Example:
        response = await chat("Tìm căn 2PN Q7", "user123")
    """
    agent = get_sales_agent()
    return await agent.process_message(message, session_id)


async def quick_chat(
    message: str,
    session_id: str = "default"
) -> str:
    """
    Convenience function for quick text response.
    
    Args:
        message: User message
        session_id: Session ID
    
    Returns:
        Response text
    
    Example:
        text = await quick_chat("Xin chào")
    """
    agent = get_sales_agent()
    return await agent.quick_response(message, session_id)



