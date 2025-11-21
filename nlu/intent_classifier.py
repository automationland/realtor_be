import json
import re
from typing import Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential
from functools import lru_cache


from services.gemini_service import GeminiService
from config.settings import PROPERTY_KEYWORDS, INTENT_FALLBACK_CASUAL
from utils.logger import get_logger
from core.tokenizer import AdvancedTokenizer
from nlu.rules_classifier import RulesClassifier
from core.exceptions import IntentClassificationError

logger = get_logger(__name__)

class IntentClassifier:
    """Classifier to determine intent and extract entities (slots) simultaneously"""

    def __init__(self):
        self.gemini_service = GeminiService()
        self.tokenizer = AdvancedTokenizer()
        self.rules_classifier = RulesClassifier()
        self.intent_prompt = self._load_intent_prompt()
        self._cache_size = 100

    @lru_cache(maxsize=100)
    def _check_cache(self, query: str) -> tuple[bool, str]:
        """Cache frequently used queries (simple greetings, thanks)"""
        query_lower = query.lower().strip()
        
        # Simple queries that don't need AI
        simple_queries = {
            "chào": "casual",
            "cảm ơn": "casual",
            "hello": "casual",
            "thanks": "casual",
        }
        
        for key, intent in simple_queries.items():
            if key in query_lower:
                return True, intent
        
        return False, ""
    
    async def classify_intent(self, query: str) -> Dict[str, Any]:
        # Check cache first
        cached, intent = self._check_cache(query)
        if cached:
            return {
                "intent": intent,
                "confidence": 1.0,
                "cached": True
            }
    def _load_intent_prompt(self) -> str:
        """Advanced prompt: Request Intent + Slots + Reasoning""" 
        return """
        You are an expert AI in Real Estate (BĐS) in Vietnam.
        Task: Analyze user's spoken sentence and extract structured information (JSON).
        
        ### 1. INTENT DEFINITION
        - casual: Greetings, thanks, chatting not related to real estate.
        - property_search: User wants to search, buy, rent real estate.
        - sales_assistance: User asks about procedures, legal, comparison, market consultation, loans, scheduling.

        ### 2. SLOT EXTRACTION RULES
        Extract the following fields into object "slots":
        - location: (string) District/Commune, City, Project name.
        - property_type: (string) "căn hộ", "nhà phố", "đất nền", "biệt thự", "văn phòng", "phòng trọ".
        - price_min: (number - unit: Billion VND) 
        - price_max: (number - unit: Billion VND)
        - area_min: (number - m2)
        - area_max: (number - m2)
        - transaction_type: (string) "buy" (mua) or "rent" (thuê).
        - action: (string) "schedule" (đặt lịch), "consult" (tư vấn).

        ### 3. OUTPUT FORMAT
        Example: "Lên lịch tư vấn cho tôi căn ở Quận 2"
        {
          "intent": "sales_assistance",
          "slots": {
            "location": "Quận 2",
            "action": "schedule",
            "property_type": "căn hộ"
          },
          "normalized_query": "Lên lịch tư vấn căn hộ Quận 2"
        }
        """

    def _clean_json_text(self, text: str) -> str:
        """Clean JSON string from AI (remove markdown, backticks)"""
        if not text:
            return "{}"
        cleaned = re.sub(r"^```json\s*", "", text, flags=re.MULTILINE)
        cleaned = re.sub(r"^```\s*", "", cleaned, flags=re.MULTILINE)
        cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE)
        return cleaned.strip()
    
    def _looks_like_property_related(self, query: str) -> bool:
        """Check if the question is related to real estate based on keywords"""
        query_lower = query.lower()
        return any(keyword in query_lower for keyword in PROPERTY_KEYWORDS)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _analyze_with_ai(self, query: str) -> Dict[str, Any]:
        """Analyze intent using AI"""
        raw_text = "" 
        try:
            full_prompt = f"{self.intent_prompt}\n\nUSER QUERY: {query}"

            response = await self.gemini_service.generate_content(
                    prompt=full_prompt,
                    temperature=0.2,
                    response_format="json"
            )

            raw_text = response.text if hasattr(response, 'text') else str(response)
            cleaned_text = self._clean_json_text(raw_text)
            data = json.loads(cleaned_text)

            logger.info(f"AI Analysis Success: {data}")
            return data

        except json.JSONDecodeError as e:
            logger.error(f"JSON Decode Error: {e} | Raw Text: {raw_text}")
            if self._looks_like_property_related(query):
                return {"intent": "property_search", "slots": {}, "normalized_query": query}
            return {"intent": "casual", "answer": INTENT_FALLBACK_CASUAL}
        
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}", exc_info=True)
            raise IntentClassificationError(f"Failed to parse AI response: {str(e)}")
    
        except Exception as e:
            logger.error(f"Unexpected error in AI analysis: {e}", exc_info=True)
            raise IntentClassificationError(f"AI analysis failed: {str(e)}")
    
    async def classify_intent(self, query: str) -> Dict[str, Any]:
        """
        Public function to be called from outside (Router/Pipeline)
        """
        
        tokenized_data = None
        try:
           tokenized_data = self.tokenizer.tokenize(query)
           cleaned_query = tokenized_data["segmented_text"]
        except (KeyError, Exception) as e:
            logger.warning(f"Tokenization error: {e}")
            cleaned_query = query.strip()
        
        fast_result = self.rules_classifier.check_rules(cleaned_query)
        if fast_result:
           logger.info(f"Hit Fast Path Rules: {fast_result['intent']}")

           fast_result.update({
               "normalized_query": cleaned_query,
                "original_query": query,
                "query_type": "general",
                "filters": {}
           })
           return fast_result
        
        logger.info("No rule match, switching to AI path...")
        
        if tokenized_data is None:
            tokenized_data = self.tokenizer.tokenize(query)
        segmented_query = tokenized_data.get("segmented_text", cleaned_query)
        
        result = await self._analyze_with_ai(segmented_query)

        final_result = {
            "intent": result.get("intent", "casual"),
            "slots": result.get("slots", {}),
            "confidence": result.get("confidence", 0.7),
            "answer": result.get("answer"),
            "query_type": result.get("query_type", "listing"), 
            "filters": result.get("slots", {}), 
            "normalized_query": result.get("normalized_query", cleaned_query),
            "original_query": query,
            "reasoning": result.get("reasoning", "")
        }
        
        return final_result