"""
Gemini Service - Integration with Google Gemini AI

Handles:
- Chat session management
- Prompt generation and sending
- Response processing
- Context management
"""

import google.generativeai as genai
from typing import Optional, Dict, Any, List
from config.settings import GEMINI_API_KEY

# Configure Gemini API
genai.configure(api_key=GEMINI_API_KEY)

class GeminiService:
    """Service for interacting with Google Gemini AI"""
    
    def __init__(self, model_name: str = "gemini-2.0-flash"):
        """
        Initialize Gemini service
        
        Args:
            model_name: Gemini model to use
        """
        self.model_name = model_name
        self.model = None
        self.chat_session = None
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize Gemini model"""
        try:
            self.model = genai.GenerativeModel(self.model_name)
            print(f"✅ Gemini model '{self.model_name}' initialized")
        except Exception as e:
            print(f"❌ Error initializing Gemini model: {e}")
            self.model = None
    
    def start_chat_session(self, history: Optional[List[Dict]] = None):
        """
        Start a new chat session
        
        Args:
            history: Optional conversation history
        """
        try:
            if not self.model:
                self._initialize_model()
            
            self.chat_session = self.model.start_chat(history=history or [])
            return self.chat_session
        except Exception as e:
            print(f"❌ Error starting chat session: {e}")
            return None
    
    def send_message(
        self,
        message: str,
        chat_session: Optional[Any] = None
    ) -> str:
        """
        Send message to Gemini
        
        Args:
            message: Message to send
            chat_session: Optional specific chat session
            
        Returns:
            Gemini's response text
        """
        try:
            session = chat_session or self.chat_session
            
            if not session:
                session = self.start_chat_session()
            
            if not session:
                return "Xin lỗi, tôi không thể xử lý yêu cầu ngay bây giờ."
            
            response = session.send_message(message)
            return response.text
            
        except Exception as e:
            print(f"❌ Error sending message to Gemini: {e}")
            return "Xin lỗi, tôi không thể xử lý yêu cầu ngay bây giờ."
    
    def generate_content(
        self,
        prompt: str,
        **kwargs
    ) -> str:
        """
        Generate content without chat session
        
        Args:
            prompt: Prompt to generate from
            **kwargs: Additional generation parameters
            
        Returns:
            Generated text
        """
        try:
            if not self.model:
                self._initialize_model()
            
            response = self.model.generate_content(prompt, **kwargs)
            return response.text
            
        except Exception as e:
            print(f"❌ Error generating content: {e}")
            return ""
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for text
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        try:
            result = genai.embed_content(
                model="models/embedding-001",
                content=text,
                task_type="retrieval_document"
            )
            return result["embedding"]
            
        except Exception as e:
            print(f"❌ Error generating embedding: {e}")
            return []
    
    def health_check(self) -> bool:
        """Check if Gemini service is healthy"""
        try:
            if not self.model:
                return False
            
            # Try a simple generation
            response = self.model.generate_content("Hello")
            return bool(response.text)
            
        except Exception as e:
            print(f"❌ Gemini health check failed: {e}")
            return False

