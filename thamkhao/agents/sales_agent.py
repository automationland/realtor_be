"""
Sales Agent - Main orchestrator for real estate conversations

Responsibilities:
1. Receive processed NLU results
2. Determine appropriate action based on intent
3. Orchestrate calls to appropriate services
4. Format and return responses
5. Manage conversation flow
"""

from typing import Dict, Any, Optional
import uuid
from nlu.pipeline import NLUPipeline
from services.gemini_service import GeminiService
from services.qdrant_service import QdrantService
from services.listings_service import ListingsService
from utils.formatters import format_apartment_results

class SalesAgent:
    """
    Main orchestrator that coordinates NLU pipeline and business logic
    
    Flow:
    User Input -> NLU Pipeline -> Intent Handler -> Response
    """
    
    def __init__(self):
        """Initialize sales agent with required services"""
        # Initialize NLU pipeline
        self.nlu_pipeline = NLUPipeline()
        
        # Initialize services
        self.gemini_service = GeminiService()
        self.qdrant_service = QdrantService()
        self.listings_service = ListingsService()
        
        # System prompt for conversation
        self.system_prompt = """
        You are an intelligent Real Estate Sales Agent AI for Vietnam market.
        
        CAPABILITIES:
        - Search apartments with filters (price, bedrooms, direction, view, etc.)
        - Provide detailed apartment information
        - Schedule property viewings and consultations
        - Answer general real estate questions
        - Remember conversation context
        
        RESPONSE RULES:
        1. Always respond in Vietnamese unless user speaks English
        2. Be professional but friendly
        3. Provide specific apartment details when available
        4. Use appropriate emojis (🏠, 💰, 📍, ✨)
        5. Ask clarifying questions when search criteria are unclear
        """
    
    def process_user_query(
        self,
        message: str,
        user_id: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process user query through complete pipeline
        
        Args:
            message: User's message
            user_id: User identifier
            session_id: Session identifier
            
        Returns:
            Structured response
        """
        try:
            # Generate session ID if not provided
            session_id = session_id or str(uuid.uuid4())
            
            # Get conversation context from Qdrant
            conversation_context = self._get_conversation_context(user_id, session_id)
            
            # Process through NLU pipeline
            nlu_result = self.nlu_pipeline.process(
                message=message,
                user_id=user_id,
                session_id=session_id,
                conversation_context=conversation_context
            )
            
            # Route to appropriate handler based on intent
            intent = nlu_result.get("intent")
            
            if intent == "search_apartment":
                response = self._handle_search_apartment(
                    message, nlu_result, user_id, session_id, conversation_context
                )
            elif intent == "show_details":
                response = self._handle_show_details(
                    message, nlu_result, user_id, session_id
                )
            elif intent == "book_appointment":
                response = self._handle_book_appointment(
                    message, nlu_result, user_id, session_id
                )
            elif intent == "ask_question":
                response = self._handle_question(
                    message, nlu_result, user_id, session_id, conversation_context
                )
            else:  # general_conversation
                response = self._handle_general_conversation(
                    message, nlu_result, user_id, session_id, conversation_context
                )
            
            # Store conversation in Qdrant
            self._store_conversation(message, response, user_id, session_id)
            
            return response
            
        except Exception as e:
            print(f"Error in sales agent: {e}")
            return {
                "message": "Xin lỗi, tôi đang gặp sự cố kỹ thuật. Vui lòng thử lại! 🔧",
                "success": False,
                "error": str(e),
                "user_id": user_id,
                "session_id": session_id
            }
    
    def _get_conversation_context(self, user_id: str, session_id: str) -> list:
        """Retrieve conversation context from Qdrant"""
        try:
            context = self.qdrant_service.get_conversation_context(
                user_id=user_id,
                session_id=session_id,
                limit=5
            )
            return context
        except Exception as e:
            print(f"Error getting conversation context: {e}")
            return []
    
    def _handle_search_apartment(
        self,
        message: str,
        nlu_result: Dict,
        user_id: str,
        session_id: str,
        conversation_context: list
    ) -> Dict[str, Any]:
        """
        Handle apartment search intent
        
        Uses extracted slots to search listings database
        """
        try:
            slots = nlu_result.get("slots", {})
            
            # Search for apartments using listings service
            # TODO: Implement actual search
            results = []  # self.listings_service.search(filters=slots)
            
            if results:
                response_message = format_apartment_results(results)
            else:
                response_message = """
                🏠 Không tìm thấy căn hộ nào phù hợp với yêu cầu của bạn.
                
                Hãy thử:
                ✨ Mở rộng khoảng giá
                ✨ Thay đổi số phòng ngủ
                ✨ Xem xét các hướng khác
                """
            
            return {
                "message": response_message,
                "success": True,
                "type": "apartment_search",
                "search_results": results,
                "filters_used": slots,
                "results_count": len(results),
                "user_id": user_id,
                "session_id": session_id
            }
            
        except Exception as e:
            print(f"Error handling apartment search: {e}")
            return {
                "message": "Xin lỗi, có lỗi khi tìm kiếm căn hộ. Vui lòng thử lại! 🔧",
                "success": False,
                "error": str(e),
                "user_id": user_id,
                "session_id": session_id
            }
    
    def _handle_show_details(
        self,
        message: str,
        nlu_result: Dict,
        user_id: str,
        session_id: str
    ) -> Dict[str, Any]:
        """Handle show details intent"""
        # TODO: Implement show details logic
        return {
            "message": "Đang hiển thị chi tiết...",
            "success": True,
            "type": "show_details",
            "user_id": user_id,
            "session_id": session_id
        }
    
    def _handle_book_appointment(
        self,
        message: str,
        nlu_result: Dict,
        user_id: str,
        session_id: str
    ) -> Dict[str, Any]:
        """Handle appointment booking intent"""
        # TODO: Implement appointment booking logic
        return {
            "message": "Tôi sẽ giúp bạn đặt lịch xem nhà. Bạn muốn xem vào thời gian nào?",
            "success": True,
            "type": "book_appointment",
            "user_id": user_id,
            "session_id": session_id
        }
    
    def _handle_question(
        self,
        message: str,
        nlu_result: Dict,
        user_id: str,
        session_id: str,
        conversation_context: list
    ) -> Dict[str, Any]:
        """Handle question/inquiry intent"""
        # Use Gemini to answer questions
        # TODO: Implement question answering with context
        return {
            "message": "Tôi sẽ trả lời câu hỏi của bạn...",
            "success": True,
            "type": "question",
            "user_id": user_id,
            "session_id": session_id
        }
    
    def _handle_general_conversation(
        self,
        message: str,
        nlu_result: Dict,
        user_id: str,
        session_id: str,
        conversation_context: list
    ) -> Dict[str, Any]:
        """Handle general conversation"""
        try:
            # Use Gemini for conversational response
            # TODO: Format context and get Gemini response
            response_text = "Xin chào! Tôi có thể giúp gì cho bạn về bất động sản?"
            
            return {
                "message": response_text,
                "success": True,
                "type": "general_conversation",
                "has_context": len(conversation_context) > 0,
                "user_id": user_id,
                "session_id": session_id
            }
            
        except Exception as e:
            print(f"Error in general conversation: {e}")
            return {
                "message": "Xin lỗi, tôi không thể xử lý yêu cầu ngay bây giờ.",
                "success": False,
                "error": str(e),
                "user_id": user_id,
                "session_id": session_id
            }
    
    def _store_conversation(
        self,
        user_message: str,
        agent_response: Dict,
        user_id: str,
        session_id: str
    ):
        """Store conversation in Qdrant"""
        try:
            # Store user message
            self.qdrant_service.add_conversation_memory(
                text=user_message,
                user_id=user_id,
                session_id=session_id,
                role="user"
            )
            
            # Store agent response
            self.qdrant_service.add_conversation_memory(
                text=agent_response.get("message", ""),
                user_id=user_id,
                session_id=session_id,
                role="assistant",
                metadata=agent_response
            )
        except Exception as e:
            print(f"Error storing conversation: {e}")

