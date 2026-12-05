"""
Chat Router - /api/v1/chat
==========================
Main gateway for conversational interface using LangChain.

Endpoints:
- POST /api/v1/chat - Main chat endpoint
- POST /api/v1/chat/reset - Reset session
- GET /api/v1/chat/session/{session_id} - Get session state
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any
import uuid

from app.interfaces.api.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatMessage,
    SessionState,
    DebugInfo,
    ResetSessionRequest,
    ResetSessionResponse,
    SessionStateResponse,
)
from app.application.agent.sales_agent import get_sales_agent
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Main chat endpoint.
    
    Processes message through LangChain pipeline:
    1. NLU (Layer 1.1) - Intent + Slot extraction
    2. Decision (Layer 1.2) - Action determination
    3. Response (Layer 1.3) - Natural language generation
    
    Args:
        request: ChatRequest with message and optional session_id
    
    Returns:
        ChatResponse with messages, apartments, and session_update
    """
    try:
        # Generate session ID if not provided
        session_id = request.session_id or str(uuid.uuid4())
        
        logger.info(f"[Chat] Session: {session_id}, Message: {request.message[:50]}...")
        
        # Get sales agent
        agent = get_sales_agent()
        
        # Process message through pipeline
        result = await agent.process_message(
            message=request.message,
            session_id=session_id
        )
        
        # Convert to response model
        messages = [
            ChatMessage(
                type=m.get("type", "text"),
                content=m.get("content", ""),
                metadata=m.get("metadata")
            )
            for m in result.get("messages", [])
        ]
        
        session_update_data = result.get("session_update", {})
        session_update = SessionState(
            dialog_state=session_update_data.get("dialog_state", "IDLE"),
            slots=session_update_data.get("slots", {}),
            missing_slots=session_update_data.get("missing_slots", []),
            last_intent=session_update_data.get("last_intent"),
            last_viewed=session_update_data.get("last_viewed"),
            last_booking=session_update_data.get("last_booking"),
        )
        
        debug_data = result.get("debug", {})
        debug = DebugInfo(
            intent=debug_data.get("intent"),
            intent_confidence=debug_data.get("intent_confidence"),
            action=debug_data.get("action"),
            action_payload=debug_data.get("action_payload"),
            filters=debug_data.get("filters"),
            processing_time_ms=debug_data.get("processing_time_ms"),
            nlu_time_ms=debug_data.get("nlu_time_ms"),
        ) if debug_data else None
        
        return ChatResponse(
            messages=messages,
            apartments=result.get("apartments", []),
            session_update=session_update,
            session_id=session_id,
            debug=debug
        )
        
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Chat processing failed: {str(e)}"
        )


@router.post("/chat/reset", response_model=ResetSessionResponse)
async def reset_chat(request: ResetSessionRequest) -> ResetSessionResponse:
    """
    Reset chat session.
    
    Clears all session state including:
    - Conversation history
    - Collected slots
    - Dialog state
    
    Args:
        request: ResetSessionRequest with session_id
    
    Returns:
        Confirmation message
    """
    try:
        agent = get_sales_agent()
        agent.reset_session(request.session_id)
        
        logger.info(f"Reset session: {request.session_id}")
        
        return ResetSessionResponse(
            status="ok",
            message=f"Session {request.session_id} has been reset",
            session_id=request.session_id
        )
        
    except Exception as e:
        logger.error(f"Reset error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to reset session: {str(e)}"
        )


@router.get("/chat/session/{session_id}", response_model=SessionStateResponse)
async def get_session(session_id: str) -> SessionStateResponse:
    """
    Get current session state.
    
    Args:
        session_id: Session ID to query
    
    Returns:
        Current session state
    """
    try:
        agent = get_sales_agent()
        state_data = agent.get_session_state(session_id)
        
        state = SessionState(
            dialog_state=state_data.get("dialog_state", "IDLE"),
            slots=state_data.get("slots", {}),
            missing_slots=state_data.get("missing_slots", []),
            last_intent=state_data.get("last_intent"),
            last_viewed=state_data.get("last_viewed"),
            last_booking=state_data.get("last_booking"),
        )
        
        return SessionStateResponse(
            session_id=session_id,
            state=state
        )
        
    except Exception as e:
        logger.error(f"Get session error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get session state: {str(e)}"
        )


@router.post("/chat/quick")
async def quick_chat(request: ChatRequest) -> Dict[str, str]:
    """
    Quick chat endpoint - returns just text response.
    
    Useful for simple integrations that only need the response text.
    
    Args:
        request: ChatRequest with message
    
    Returns:
        Dict with response text
    """
    try:
        session_id = request.session_id or str(uuid.uuid4())
        
        agent = get_sales_agent()
        response_text = await agent.quick_response(
            message=request.message,
            session_id=session_id
        )
        
        return {
            "response": response_text,
            "session_id": session_id
        }
        
    except Exception as e:
        logger.error(f"Quick chat error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Quick chat failed: {str(e)}"
        )
