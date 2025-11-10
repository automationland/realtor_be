"""
Chat Router - Main gateway for conversational interface
Handles unified chat endpoint that processes NLU and orchestrates responses
"""

from fastapi import APIRouter, HTTPException
from models.schemas import ChatRequest, ChatResponse, HealthCheck
from agents.sales_agent import SalesAgent
from datetime import datetime

router = APIRouter(prefix="/api/v1", tags=["chat"])

# Initialize sales agent
sales_agent = SalesAgent()

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Unified chat endpoint that handles conversation and search
    
    Flow:
    1. Receive user message
    2. Pass through NLU pipeline (intent classification, slot extraction, normalization)
    3. Sales agent orchestrates appropriate handler
    4. Return structured response
    """
    try:
        if not request.message.strip():
            raise HTTPException(status_code=400, detail="Message cannot be empty")
        
        # Process query using sales agent (which uses NLU pipeline internally)
        result = sales_agent.process_user_query(
            message=request.message,
            user_id=request.user_id,
            session_id=request.session_id
        )
        
        return ChatResponse(**result)
        
    except Exception as e:
        print(f"Error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint for monitoring system status"""
    try:
        # TODO: Implement actual health checks for all services
        services = {
            "nlu_pipeline": "healthy",
            "sales_agent": "healthy",
            "gemini_service": "healthy",
            "qdrant_service": "healthy",
            "mongo_service": "healthy",
        }
        
        overall_status = "healthy" if all(s == "healthy" for s in services.values()) else "degraded"
        
        return HealthCheck(
            status=overall_status,
            timestamp=datetime.now(),
            version="1.0.0",
            services=services
        )
        
    except Exception as e:
        print(f"Error in health check: {e}")
        return HealthCheck(
            status="error",
            timestamp=datetime.now(),
            version="1.0.0",
            services={"error": str(e)}
        )

