from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Dict, Any
from nlu.intent_classifier import IntentClassifier
from models.nlu_schemas import NLURequest, NLUPayload
from utils.logger import get_logger

router = APIRouter()
intent_classifier = IntentClassifier()
logger = get_logger(__name__)


@router.post("/nlu/parse", response_model=NLUPayload)
async def parse_text(body: NLURequest, request: Request):
    try:
        if len(body.text) > 500:
            raise HTTPException(status_code=400, detail="Text too long (max 500 chars)")

        result = await intent_classifier.classify_intent(body.text)

        response_payload = result.get("slots", {}) or result.get("filters", {})

        return NLUPayload(
            intent=result.get("intent", "casual"),
            confidence=result.get("confidence", 0.7),
            payload=response_payload,
            language="vi",
            normalized_text=result.get("normalized_query", body.text)
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        logger.error(f"NLU Parse error: {e}")
        raise HTTPException(status_code=500, detail=f"NLU processing failed: {str(e)}")