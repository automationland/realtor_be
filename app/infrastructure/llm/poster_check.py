"""Ask a small Gemini vision model whether an image is a unit's info poster: one yes/no per image."""

from google import genai
from google.genai import types

from app.infrastructure.ocr.image_facts import to_jpeg

_PROMPT = (
    'Ảnh này có phải phiếu thông tin của căn "{code}" không? Phiếu thông tin là ảnh quảng cáo in rõ mã căn '
    '"{code}" kèm giá và diện tích (có thể có mặt bằng căn hoặc phối cảnh). KHÔNG tính: bảng tính giá dạng '
    'bảng, văn bản chính sách, ảnh phối cảnh hay mặt bằng không in mã căn này. Chỉ trả lời CO hoặc KHONG.'
)


class GeminiPosterCheck:
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ValueError('GEMINI_API_KEY is empty')
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def __call__(self, image: bytes, code: str) -> bool:
        reply = self._client.models.generate_content(
            model=self._model,
            contents=[
                types.Part.from_bytes(data=to_jpeg(image, max_side=768, quality=75), mime_type='image/jpeg'),
                _PROMPT.format(code=code),
            ],
            config=types.GenerateContentConfig(temperature=0, max_output_tokens=256),
        )
        return (reply.text or '').strip().upper().startswith('CO')
