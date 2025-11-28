from typing import Dict, Any
from nlu.intent_classifier import IntentClassifier
from nlu.context_manager import ContextMerger  
from utils.logger import get_logger

logger = get_logger(__name__)

class NLUPipeline:
    def __init__(self):
        self.intent_classifier = IntentClassifier()
        self.context_merger = ContextMerger() # <--- Init

    async def process_query(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Run the entire NLU pipeline:
        1. Determine Intent (Gemini)
        2. Merge Context (Memory)
        """
        try:
            intent_result = await self.intent_classifier.classify_intent(query)
            
            updated_context = self.context_merger.merge(intent_result, context)
            
            final_result = {
                "intent": intent_result.get("intent"),
                "confidence": intent_result.get("confidence", 0.7),
                "payload": updated_context.get("slots", {}), 
                "context": updated_context, 
                "message": intent_result.get("answer"), 
                "original_query": query
            }

            return final_result

        except Exception as e:
            logger.error(f"Pipeline Error: {e}")
            return {
                "intent": "casual",
                "message": "Sorry, the system is busy. Please try again later!",
                "payload": {},
                "context": context
            }