import re

GREETING_PATTERNS = [
    r"\b(xin )?chào( bạn| ad| shop| em| anh| chị)?\b",
    r"\b(hi|hello|hallo|hey|hey bạn)\b",
    r"\b(alo|ê|này|dạ|dạo)\b",
    r"\b(em chào|anh chào|chị chào)\b"
]

THANKS_PATTERNS = [
    r"\b(cảm|cam) ơn\b",
    r"\bthanks?\b",
    r"\bok(ie)? tks\b"
]

CONTACT_PATTERNS = [
    r"\b(hotline|sđt|số điện thoại|phone|điện thoại)\b",
    r"\b(liên hệ|gọi điện|gọi cho)\b",
    r"\b(địa chỉ|văn phòng|nơi|ở đâu|nằm ở)\b",
    r"\b(muốn nói chuyện|muốn liên lạc|muốn hỏi)\b"
]

PRICE_PATTERNS = [
    r"(giá|bảng giá|chi phí)( thế nào| bao nhiêu)?",
    r"(bao nhiêu tiền|giá bao nhiêu|tốn bao nhiêu)",
    r"(rẻ|mắc|có rẻ hơn|tìm giá rẻ)"
]