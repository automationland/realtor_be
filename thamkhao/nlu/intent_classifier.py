"""
Intent Classifier - Determine user's intent from input

Intent Categories:
- search_apartment: User wants to search for properties
- show_details: User wants to see detailed information
- book_appointment: User wants to schedule a viewing/consultation
- ask_question: User has general questions
- general_conversation: Casual conversation
"""

from typing import Dict, Any, List
import re

class IntentClassifier:
    """Classifies user intent using pattern matching and/or ML"""
    
    def __init__(self):
        """Initialize intent classifier"""
        self.intents = self._load_intent_patterns()
    
    def _load_intent_patterns(self) -> Dict[str, List[str]]:
        """
        Load intent patterns for rule-based classification
        
        Returns:
            Dictionary mapping intents to trigger patterns
        """
        return {
            "search_apartment": [
                r"tìm.*căn",
                r"tìm.*hộ",
                r"tìm.*nhà",
                r"tìm.*phòng",
                r"có.*căn",
                r"có.*phòng ngủ",
                r"giá.*tỷ",
                r"view.*sông",
            ],
            "show_details": [
                r"hiển thị.*chi tiết",
                r"xem.*danh sách",
                r"show.*details",
                r"liệt kê",
                r"cho.*xem.*tất cả",
            ],
            "book_appointment": [
                r"đặt.*lịch",
                r"book.*appointment",
                r"hẹn.*xem",
                r"tư vấn.*trực tiếp",
                r"gặp.*nhân viên",
            ],
            "ask_question": [
                r"thế nào",
                r"như thế nào",
                r"có phải",
                r".*\?$",  # Ends with question mark
            ],
            "general_conversation": [
                r"^xin chào",
                r"^chào",
                r"^hello",
                r"cảm ơn",
                r"thank you",
            ]
        }
    
    def classify(self, text: str) -> Dict[str, Any]:
        """
        Classify user intent
        
        Args:
            text: Preprocessed user input
            
        Returns:
            Dict with intent and confidence score
        """
        if not text:
            return {
                "intent": "general_conversation",
                "confidence": 0.5
            }
        
        # Rule-based classification
        intent_scores = {}
        
        for intent, patterns in self.intents.items():
            score = 0
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    score += 1
            
            if score > 0:
                intent_scores[intent] = score / len(patterns)
        
        # Get highest scoring intent
        if intent_scores:
            best_intent = max(intent_scores.items(), key=lambda x: x[1])
            return {
                "intent": best_intent[0],
                "confidence": best_intent[1],
                "all_scores": intent_scores
            }
        
        # Default fallback
        return {
            "intent": "general_conversation",
            "confidence": 0.3
        }
    
    def classify_with_gemini(self, text: str) -> Dict[str, Any]:
        """
        Alternative: Use Gemini AI for intent classification
        
        This can provide more accurate results but requires API calls
        """
        # TODO: Implement Gemini-based classification
        # This would be more flexible and accurate than rule-based
        pass

