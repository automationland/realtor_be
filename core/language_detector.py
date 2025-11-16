from langdetect import detect, DetectorFactory

DetectorFactory.seed = 0  # For consistent results across runs

def detect_language(text: str) -> str:
    try:
        language = detect(text)
        if language == 'vi':
            return 'vi'
        return "en"
    except Exception:
        return "vn"