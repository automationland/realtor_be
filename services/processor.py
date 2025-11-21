from nlu.payload_extractor import extract_payload
from nlu.context_manager import context_manager
from core.normalizer import normalize_query
from nlu.intent_classifier import IntentClassifier
from typing import Dict, Any
from utils.logger import get_logger

logger = get_logger(__name__)

_intent_classifier = IntentClassifier()


async def process_nlu(text: str) -> dict:
    """
    Top-level NLU processing pipeline for backward-compatibility code paths.
    Returns a dictionary summarizing intent, payload, language, normalized_text.
    """
    language = "vi"  
    normalized = normalize_query(text)
    normalized_text = normalized.get("normalized_query", text)

    ai_result = await _intent_classifier.classify_intent(normalized_text)

    intent = ai_result.get("intent", "casual")
    confidence = ai_result.get("confidence", 1.0)
    ai_slots = ai_result.get("slots", {})

    raw_payload = extract_payload(intent, normalized_text)

    if isinstance(raw_payload, dict):
        full_payload_data = {**raw_payload, **ai_slots}
    else:
        full_payload_data = ai_slots

    final_payload = context_manager.merge({"slots": full_payload_data, "intent": intent})

    return {
        "intent": intent,
        "confidence": confidence,
        "payload": final_payload.get("slots", {}),
        "language": language,
        "normalized_text": normalized_text,
        "ai_response": ai_result.get("answer")
    }