from google import genai
import anyio
from typing import Any, Dict
from config.settings import GEMINI_API_KEY, GEMINI_MODEL_NAME
from utils.logger import get_logger

logger = get_logger(__name__)


class GeminiService:
    def __init__(self):
        try:
            self.client = genai.Client(api_key=GEMINI_API_KEY)
            self.model_name = GEMINI_MODEL_NAME
            logger.info(f"[Gemini] Client initialized (model configured={bool(self.model_name)})")
        except Exception as e:
            logger.error(f"Cannot initialize Gemini Client: {e}")
            raise e

    async def generate_content(
        self,
        prompt: str,
        temperature: float = None,
        max_tokens: int = None,
        response_format: str = "text"
    ) -> Any:
        try:
            response = await anyio.to_thread.run_sync(
                lambda: self.client.models.generate_content(
                    model=self.model_name,
                    contents=[prompt]
                ),
                cancellable=True
            )
            return response
        except Exception as e:
            logger.error(f"Error calling Gemini API: {e}")
            raise e

    async def count_tokens(self, text: str) -> int:
        try:
            result = await anyio.to_thread.run_sync(
                lambda: self.client.models.count_tokens(
                    model=self.model_name,
                    contents=[text]
                ),
                cancellable=True
            )
            return getattr(result, "total_tokens", 0)
        except Exception as e:
            logger.error(f"Error count_tokens: {e}")
            return 0

    def get_model_info(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
            "sdk": "google-genai",
            "api_key_configured": bool(GEMINI_API_KEY),
        }