"""
Gemini Service Module
=====================

Service for interacting with Google's Gemini API.
Includes retry logic, token management, and error handling.
"""

import logging
import os
from typing import Optional, List, Dict, Any
import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from dotenv import load_dotenv

load_dotenv()

# Configure logger
logger = logging.getLogger("gemini_service")
logger.setLevel(logging.INFO)

class GeminiService:
    """
    Service for interacting with Gemini API.
    Wraps google.generativeai with retry logic and safety features.
    """
    
    def __init__(self, model_name: str = "gemini-1.5-flash", api_key: Optional[str] = None):
        """
        Initialize Gemini Service.
        
        Args:
            model_name: Gemini model name (default: gemini-1.5-flash)
            api_key: API key (default: from env GEMINI_API_KEY)
        """
        self.model_name = model_name
        self._api_key = api_key or os.getenv("GEMINI_API_KEY")
        self._model = None
        
        # Default safety settings
        self.safety_settings = {
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        }
        
        # Default generation config
        self.generation_config = genai.types.GenerationConfig(
            temperature=0.7,
            top_p=0.8,
            top_k=40,
            max_output_tokens=2048,
        )

    @property
    def model(self):
        """Lazy load Gemini model."""
        if self._model is None:
            self._initialize_model()
        return self._model
    
    def _initialize_model(self):
        """Initialize Gemini model."""
        if not self._api_key:
            raise ValueError("GEMINI_API_KEY not found in environment")
        
        try:
            genai.configure(api_key=self._api_key)
            self._model = genai.GenerativeModel(
                model_name=self.model_name,
                safety_settings=self.safety_settings,
                generation_config=self.generation_config
            )
            logger.info(f"✓ Initialized Gemini model: {self.model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True
    )
    def generate_content(self, prompt: str) -> str:
        """
        Generate content from prompt with retry logic.
        
        Args:
            prompt: Input prompt
            
        Returns:
            Generated text response
        """
        try:
            # Check token count (estimation)
            # Note: This is a blocking call, but useful for safety. 
            # Can be skipped if performance is critical.
            # token_count = self.model.count_tokens(prompt)
            # logger.debug(f"Input tokens: {token_count.total_tokens}")
            
            response = self.model.generate_content(prompt)
            
            if not response.parts:
                logger.warning("Gemini returned empty response parts")
                return ""
                
            return response.text
            
        except Exception as e:
            logger.error(f"Error generating content: {e}")
            raise

    def count_tokens(self, text: str) -> int:
        """
        Count tokens in text.
        
        Args:
            text: Input text
            
        Returns:
            Number of tokens
        """
        try:
            return self.model.count_tokens(text).total_tokens
        except Exception as e:
            logger.warning(f"Error counting tokens: {e}")
            # Fallback estimation: ~4 chars per token
            return len(text) // 4

# Singleton instance
_gemini_service_instance = None

def get_gemini_service(model_name: str = "gemini-1.5-flash") -> GeminiService:
    """Get or create singleton GeminiService."""
    global _gemini_service_instance
    
    if _gemini_service_instance is None:
        _gemini_service_instance = GeminiService(model_name=model_name)
    
    return _gemini_service_instance