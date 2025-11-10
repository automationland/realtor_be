"""
NLU Pipeline - Orchestrates the complete NLU processing flow

Flow:
1. Preprocess: Clean and normalize input text
2. Intent Classification: Determine user's intent
3. Slot Extraction: Extract entities and parameters
4. Normalization: Standardize extracted values
5. Context Merger: Merge with conversation context
"""

from typing import Dict, Any, Optional, List
from .preprocess import Preprocessor
from .intent_classifier import IntentClassifier
from .slot_extractor import SlotExtractor
from .normalizer import Normalizer
from .context_merger import ContextMerger

class NLUPipeline:
    """
    Complete NLU pipeline that processes user input through multiple stages
    """
    
    def __init__(self):
        """Initialize all NLU components"""
        self.preprocessor = Preprocessor()
        self.intent_classifier = IntentClassifier()
        self.slot_extractor = SlotExtractor()
        self.normalizer = Normalizer()
        self.context_merger = ContextMerger()
    
    def process(
        self, 
        message: str, 
        user_id: str,
        session_id: Optional[str] = None,
        conversation_context: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Process user message through complete NLU pipeline
        
        Args:
            message: Raw user input
            user_id: User identifier
            session_id: Session identifier
            conversation_context: Previous conversation history
            
        Returns:
            Dict containing:
            - intent: Classified intent
            - slots: Extracted and normalized slots
            - confidence: Confidence scores
            - context: Merged context
        """
        try:
            # Step 1: Preprocess
            preprocessed = self.preprocessor.process(message)
            
            # Step 2: Classify Intent
            intent_result = self.intent_classifier.classify(preprocessed)
            
            # Step 3: Extract Slots
            slots = self.slot_extractor.extract(
                text=preprocessed,
                intent=intent_result["intent"]
            )
            
            # Step 4: Normalize Slots
            normalized_slots = self.normalizer.normalize(slots)
            
            # Step 5: Merge with Context
            if conversation_context:
                merged_result = self.context_merger.merge(
                    current_slots=normalized_slots,
                    context=conversation_context,
                    user_id=user_id,
                    session_id=session_id
                )
            else:
                merged_result = {
                    "slots": normalized_slots,
                    "context_used": False
                }
            
            # Compile final result
            result = {
                "intent": intent_result["intent"],
                "confidence": intent_result.get("confidence", 1.0),
                "slots": merged_result["slots"],
                "original_message": message,
                "preprocessed_message": preprocessed,
                "context_used": merged_result.get("context_used", False),
                "pipeline_version": "1.0.0"
            }
            
            return result
            
        except Exception as e:
            print(f"Error in NLU pipeline: {e}")
            # Return safe fallback
            return {
                "intent": "general_conversation",
                "confidence": 0.0,
                "slots": {},
                "original_message": message,
                "error": str(e)
            }
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """Get information about pipeline components"""
        return {
            "components": [
                "Preprocessor",
                "IntentClassifier", 
                "SlotExtractor",
                "Normalizer",
                "ContextMerger"
            ],
            "version": "1.0.0",
            "status": "active"
        }

