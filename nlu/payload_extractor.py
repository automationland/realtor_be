from typing import Dict, Any

from nlu.entity_extractors import (
    extract_bedroom,
    extract_price,
    extract_direction,
    extract_apartment_code,
    extract_phone,
)
import dateparser
import regex as re


def extract_datetime(text: str):
    try:
       dt = dateparser.parse(
           text,
           languages=["vi"],
           settings={"TIMEZONE": "Asia/Ho_Chi_Minh", "RETURN_AS_TIMEZONE_AWARE": True},
       )
       return dt.isoformat() if dt else None
    except Exception:
        return None

def extract_payload(intent: str, text: str) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}

    if intent == "search_apartment":
        payload["so_phong_ngu"] = extract_bedroom(text)
        payload["gia_ban"] = extract_price(text)
        payload["huong"] = extract_direction(text)

    elif intent == "show_details":
        payload["ma_can_ho"] = extract_apartment_code(text)
        import regex as re

        m = re.search(r"tòa\s+([a-zA-Z0-9]+)", text)
        payload["toa"] = m.group(1).upper() if m else None

    elif intent == "book_appointment":
        payload["ma_can_ho"] = extract_apartment_code(text)
        payload["thoi_gian"] = extract_datetime(text)
        payload["sdt"] = extract_phone(text)


        m = re.search(r"(tôi tên|em tên|anh tên|chị tên)\s+([\p{L}\s]+)", text)
        payload["ten_khach"] = m.group(2).strip().title() if m else None

    elif intent == "ask_question":
        topic = None
        if "giá" in text:
            topic = "gia_ban"
        elif "diện tích" in text:
            topic = "dien_tich"
        elif "phí" in text or "phí quản lý" in text:
            topic = "phi_quan_ly"

        payload["chu_de"] = topic
        payload["ma_can_ho"] = extract_apartment_code(text)

    return payload
