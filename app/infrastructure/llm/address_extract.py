"""Read a real-estate project's address out of web search snippets with a small Gemini model."""

import json
import logging
import time

from google import genai
from google.genai import types

from app.domain.entities import WebHit

_PROMPT = """Dưới đây là kết quả tìm kiếm web về dự án bất động sản "{name}".
Chỉ dựa vào nội dung bên dưới, cho biết dự án này nằm ở đâu. Không đoán; nếu các nguồn không nói rõ
hoặc nói về dự án khác thì để trống và confidence thấp.
Trả về JSON đúng dạng:
{{"address": "địa chỉ đầy đủ nhất mà nguồn ghi (đường, phường/xã, quận/huyện, tỉnh/thành)",
  "ward": "phường/xã", "district": "quận/huyện/thị xã (nếu có)", "province": "tỉnh/thành phố",
  "confidence": 0.0-1.0, "source_url": "url nguồn chứa địa chỉ"}}

{snippets}"""


def _snippets(hits: list[WebHit]) -> str:
    return '\n\n'.join(f'[{i + 1}] {h.title}\n{h.url}\n{h.snippet}' for i, h in enumerate(hits[:6]))


log = logging.getLogger(__name__)


class GeminiAddressReader:
    """Tries each key, and each model with it; a busy (5xx) model is retried briefly, an out-of-quota one skipped."""

    def __init__(self, api_keys: str | list[str], models: str | list[str], retries: int = 2, pause_s: float = 4.0):
        keys = [k for k in ([api_keys] if isinstance(api_keys, str) else api_keys) if k]
        if not keys:
            raise ValueError('GEMINI_API_KEY is empty')
        options = types.HttpOptions(timeout=30_000, retry_options=types.HttpRetryOptions(attempts=1))
        self._clients = [genai.Client(api_key=k, http_options=options) for k in dict.fromkeys(keys)]
        self._models = [models] if isinstance(models, str) else list(dict.fromkeys(models))
        self._retries, self._pause_s = retries, pause_s

    def _ask(self, prompt: str):
        last: Exception | None = None
        for key_no, client in enumerate(self._clients, 1):
            for model in self._models:
                for attempt in range(self._retries + 1):
                    try:
                        return client.models.generate_content(
                            model=model,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                temperature=0, max_output_tokens=512, response_mime_type='application/json'
                            ),
                        )
                    except Exception as e:  # google.genai raises APIError subclasses with a numeric code
                        last = e
                        code = getattr(e, 'code', None)
                        log.info('address reader key %d %s try %d: %s', key_no, model, attempt + 1, str(e)[:100])
                        if code == 429:
                            break  # quota: next model, then next key
                        if code not in (500, 502, 503, 504):
                            raise
                        time.sleep(self._pause_s * (attempt + 1))
        raise last or RuntimeError('no model configured')

    def __call__(self, name: str, hits: list[WebHit]) -> dict | None:
        reply = self._ask(_PROMPT.format(name=name, snippets=_snippets(hits)))
        try:
            data = json.loads(reply.text or '')
        except ValueError:
            return None
        if isinstance(data, list):
            data = data[0] if data else None
        return data if isinstance(data, dict) else None
