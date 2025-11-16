import regex as re
from typing import Tuple

INTENT_PATTERNS = {
    "search_apartment": [
        r"\btìm\b.*\bcăn\b",
        r"phòng ngủ",
        r"căn hộ.*từ",
        r"căn.*dưới",
    ],
    "show_details": [
        r"xem chi tiết",
        r"\bchi tiết\b",
        r"căn\s+[a-zA-Z]\d{3,5}",
    ],
    "book_appointment": [
        r"\bđặt lịch\b",
        r"xem căn.*(mai|ngày mai|cuối tuần)",
        r"hẹn xem",
    ],
    "ask_question": [
        r"bao nhiêu",
        r"giá.*căn",
        r"diện tích.*bao nhiêu",
    ],
}


def classify_intent(text: str) -> Tuple[str, float]:
    for intent, patterns in INTENT_PATTERNS.items():
        for p in patterns:
            if re.search(p, text):
                # tạm thời cho 0.9, sau này dùng model sẽ là prob thực
                return intent, 0.9

    # fallback
    return "general_conversation", 0.6
