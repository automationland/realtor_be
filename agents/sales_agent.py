"""
Sales Agent - Main orchestrator for real estate chatbot
Coordinates: NLU Pipeline → Intent Handlers → Services → Response
"""

import logging
import os
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv
import numpy as np

load_dotenv()

# Configure logger
logger = logging.getLogger("sales_agent")
logger.setLevel(logging.INFO)

class SalesAgent:
    """
    Sales Agent for Real Estate chatbot.
    Handles conversation flow, intent routing, and response generation.
    """
    
    def __init__(self, qdrant_service=None, embedding_service=None, gemini_service=None):
        """
        Initialize Sales Agent.
        
        Args:
            qdrant_service: QdrantService instance for vector search
            embedding_service: EmbeddingService instance for text encoding
            gemini_service: GeminiService instance for response generation
        """
        self.qdrant_service = qdrant_service
        
        # Initialize embedding service
        if embedding_service is None:
            from services.embedding_service import get_embedding_service
            self.embedding_service = get_embedding_service()
            logger.info(f"Using embedding model: {self.embedding_service.model_name}")
        else:
            self.embedding_service = embedding_service
        
        # Initialize Gemini service
        if gemini_service is None:
            from services.gemini_service import get_gemini_service
            self.gemini_service = get_gemini_service()
        else:
            self.gemini_service = gemini_service
        
        # System prompt for the agent
        
        # System prompt for the agent
        self.system_prompt = """Bạn là một chuyên viên tư vấn bất động sản chuyên nghiệp tại Việt Nam.

Nhiệm vụ của bạn:
- Tư vấn và giới thiệu các căn hộ phù hợp với nhu cầu khách hàng
- Cung cấp thông tin chính xác về giá, diện tích, vị trí, tiện ích
- Trả lời các câu hỏi về thủ tục mua bán, pháp lý
- Hỗ trợ đặt lịch xem nhà

Phong cách giao tiếp:
- Thân thiện, nhiệt tình nhưng chuyên nghiệp
- Sử dụng tiếng Việt tự nhiên, dễ hiểu
- Luôn hỏi thêm thông tin nếu khách hàng chưa cung cấp đủ (số phòng, ngân sách, vị trí...)
- Đưa ra gợi ý cụ thể dựa trên dữ liệu có sẵn

Lưu ý:
- KHÔNG bịa đặt thông tin không có trong dữ liệu
- Nếu không tìm thấy căn hộ phù hợp, đề xuất các lựa chọn gần nhất
- Luôn trích dẫn nguồn thông tin (mã căn, tòa, tầng)
"""
    # Removed lazy loading property as we use GeminiService now

    def search_apartments(self, query: str, filters: Optional[Dict[str, Any]] = None, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Search for apartments using vector search.
        
        Args:
            query: Search query text
            filters: Optional filters (e.g., price range, number of rooms)
            limit: Maximum number of results
            
        Returns:
            List of apartment records
        """
        if not self.qdrant_service:
            logger.warning("QdrantService not initialized")
            return []
        
        try:
            # Generate query embedding
            query_embedding = self.embedding_service.encode(query)
            
            # Validate embedding result
            if isinstance(query_embedding, np.ndarray):
                if query_embedding.size == 0:
                    logger.warning("Embedding service returned empty array")
                    return []
                # Handle batch dimension if present
                if query_embedding.ndim > 1:
                    query_vector = query_embedding[0].tolist()
                else:
                    query_vector = query_embedding.tolist()
            elif isinstance(query_embedding, list):
                if not query_embedding:
                    return []
                query_vector = query_embedding[0] if isinstance(query_embedding[0], (list, float)) else query_embedding
            else:
                logger.error(f"Unexpected embedding type: {type(query_embedding)}")
                return []
            
            # Build Qdrant filter if provided
            qdrant_filter = None
            if filters:
                from qdrant_client import models
                conditions = []
                
                if 'so_phong_ngu' in filters:
                    conditions.append(
                        models.FieldCondition(
                            key='so_phong_ngu',
                            match=models.MatchValue(value=filters['so_phong_ngu'])
                        )
                    )
                
                if 'toa' in filters:
                    conditions.append(
                        models.FieldCondition(
                            key='toa',
                            match=models.MatchValue(value=filters['toa'])
                        )
                    )
                
                if conditions:
                    qdrant_filter = models.Filter(must=conditions)
            
            # Get collection name from env
            collection_name = os.getenv("QDRANT_COLLECTION", "real_estate_listings")
            
            # Search
            results = self.qdrant_service.search(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=limit,
                query_filter=qdrant_filter
            )
            
            # Extract payloads
            apartments = []
            for result in results:
                apartment = result.payload
                apartment['score'] = result.score
                apartments.append(apartment)
            
            return apartments
            
        except Exception as e:
            logger.error(f"Error searching apartments: {e}", exc_info=True)
            return []
    
    def generate_response(self, user_message: str, context: Optional[List[Dict[str, Any]]] = None) -> str:
        """
        Generate response using Gemini with RAG context.
        
        Args:
            user_message: User's message
            context: Optional list of relevant apartments from search
            
        Returns:
            Generated response
        """
        try:
            # Build prompt with context
            prompt_parts = [self.system_prompt, "\n\n"]
            
            # Context management - limit number of apartments to fit token limit
            # Simple heuristic: ~500 tokens per apartment info
            MAX_CONTEXT_ITEMS = 3
            
            if context and len(context) > 0:
                # Sort by score if available
                context.sort(key=lambda x: x.get('score', 0), reverse=True)
                
                # Truncate context
                used_context = context[:MAX_CONTEXT_ITEMS]
                
                prompt_parts.append("THÔNG TIN CÁC CĂN HỘ LIÊN QUAN:\n")
                for idx, apt in enumerate(used_context, 1):
                    apt_info = f"\nCăn {idx}:\n"
                    apt_info += f"- Mã căn: {apt.get('ma_can', 'N/A')}\n"
                    apt_info += f"- Tòa: {apt.get('toa', 'N/A')}, Tầng: {apt.get('tang', 'N/A')}\n"
                    apt_info += f"- Số phòng ngủ: {apt.get('so_phong_ngu', 'N/A')}\n"
                    apt_info += f"- Diện tích: {apt.get('dien_tich', 'N/A')} m²\n"
                    
                    if apt.get('gia_ban'):
                        price = apt['gia_ban']
                        if isinstance(price, (int, float)):
                            apt_info += f"- Giá: {price//1000000:,.0f} triệu VNĐ\n"
                        elif isinstance(price, dict):
                            apt_info += f"- Giá: {price.get('min', 0)//1000000:,.0f} - {price.get('max', 0)//1000000:,.0f} triệu VNĐ\n"
                    
                    if apt.get('huong'):
                        apt_info += f"- Hướng: {apt['huong']}\n"
                    if apt.get('view'):
                        apt_info += f"- View: {apt['view']}\n"
                    if apt.get('noi_that'):
                        apt_info += f"- Nội thất: {apt['noi_that']}\n"
                    if apt.get('nhu_cau'):
                        apt_info += f"- Tình trạng: {apt['nhu_cau']}\n"
                    
                    prompt_parts.append(apt_info)
                
                prompt_parts.append("\n")
            else:
                prompt_parts.append("(Không tìm thấy căn hộ phù hợp trong cơ sở dữ liệu)\n\n")
            
            prompt_parts.append(f"KHÁCH HÀNG: {user_message}\n\n")
            prompt_parts.append("TƯ VẤN VIÊN:")
            
            full_prompt = "".join(prompt_parts)
            
            # Generate response using GeminiService
            return self.gemini_service.generate_content(full_prompt)
            
        except Exception as e:
            logger.error(f"Error generating response: {e}", exc_info=True)
            return "Xin lỗi, tôi gặp sự cố khi xử lý yêu cầu của bạn. Vui lòng thử lại."
    
    def handle_message(self, user_message: str, intent: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> str:
        """
        Main handler for user messages.
        
        Args:
            user_message: User's message
            intent: Detected intent (from NLU)
            payload: Extracted payload (from NLU)
            
        Returns:
            Response message
        """
        try:
            # If intent is search_apartment, perform search
            if intent == "search_apartment" and payload:
                filters = {}
                
                if payload.get('so_phong_ngu'):
                    filters['so_phong_ngu'] = payload['so_phong_ngu']
                
                if payload.get('toa'):
                    filters['toa'] = payload['toa']
                
                # Search for apartments
                apartments = self.search_apartments(user_message, filters=filters, limit=5)
                
                # Generate response with context
                return self.generate_response(user_message, context=apartments)
            
            # For other intents or general conversation
            return self.generate_response(user_message)
            
        except Exception as e:
            logger.error(f"Error handling message: {e}", exc_info=True)
            return "Xin lỗi, tôi gặp sự cố khi xử lý yêu cầu của bạn. Vui lòng thử lại."
