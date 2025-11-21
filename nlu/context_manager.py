from typing import Dict, Any, Optional
from utils.logger import get_logger

logger = get_logger(__name__)


class ContextMerger:
    """
    Manages merging information from current sentence into conversation context (history).
    Helps bot 'remember' search criteria across multiple chat turns.
    """

    def merge(self, current_intent: Dict[str, Any], previous_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Merge new slots into old context.
        Args:
            current_intent: Result from IntentClassifier (contains new slots).
            previous_context: Context from client (history).
        Returns:
            Updated Context (new dict, does not mutate previous_context).
        """
        if previous_context is None:
            previous_context = {
                "slots": {},
                "last_intent": None,
                "conversation_stage": "start"
            }

        history_slots = previous_context.get("slots", {}) or {}
        new_slots = current_intent.get("slots") or current_intent.get("payload") or {}

        merged_slots = dict(history_slots)  # copy

        for key, value in new_slots.items():
            if value not in [None, "", [], {}]:
                merged_slots[key] = value
                logger.info(f"Update Context Slot: {key} = {value}")

        new_intent = current_intent.get("intent")
        last_intent = previous_context.get("last_intent")
        if new_intent and new_intent != "casual":
            last_intent = new_intent

        updated_context = {
            "slots": merged_slots,
            "last_intent": last_intent,
            "conversation_stage": self._determine_stage(new_intent, previous_context.get("conversation_stage"))
        }

        return updated_context

    def _determine_stage(self, intent: Optional[str], current_stage: Optional[str]) -> str:
        """Determine conversation stage (Simple logic)"""
        if intent in ["property_search", "search_apartment"]:
            return "searching"
        elif intent in ["sales_assistance", "book_appointment"]:
            return "consulting"
        elif intent in ["show_details"]:
            return "viewing_details"
        return current_stage or "start"


context_manager = ContextMerger()