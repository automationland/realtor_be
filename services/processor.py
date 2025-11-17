from core.language_detector import detect_language
from core.normalizer import normalize_text
from core.tokenizer import tokenize
from nlu.intent_classifier import classify_intent
from nlu.payload_extractor import extract_payload
from nlu.context_manager import context_manager


def process_nlu(text: str) -> dict:
    language = detect_language(text)

    normalized_text = normalize_text(text)

    _tokens = tokenize(normalized_text)

    intent, confidence = classify_intent(normalized_text)

    raw_payload = extract_payload(intent, normalized_text)

    final_payload = context_manager.merge(raw_payload)

    return {
        "intent": intent,
        "confidence": confidence,
        "payload": final_payload,
        "language": language,
        "normalized_text": normalized_text,
    }
