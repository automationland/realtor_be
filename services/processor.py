from core.language_detector import detect_language
from core.normalizer import normalize_text
from core.tokenizer import tokenize
from nlu.intent_classifier import classify_intent
from nlu.payload_extractor import extract_payload
from nlu.context_manager import context_manager

async def process_nlu(text: str) -> dict:
    language = detect_language(text)
    normalized_text = normalize_text(text)
    _tokens = tokenize(normalized_text)

    ai_result = await classify_intent(normalized_text)

    intent = ai_result.get("intent", "casual")
    confidence = 1.0 
    ai_slots = ai_result.get("slots", {})

    raw_payload = extract_payload(intent, normalized_text)

    if isinstance(raw_payload, dict):
        full_payload_data = {**raw_payload, **ai_slots}
    else:
        full_payload_data = ai_slots

    final_payload = context_manager.merge(full_payload_data)

    return {
        "intent": intent,
        "confidence": confidence,
        "payload": final_payload,
        "language": language,
        "normalized_text": normalized_text,
        "ai_response": ai_result.get("answer") 
    }