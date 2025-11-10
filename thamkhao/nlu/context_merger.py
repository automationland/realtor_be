"""
Context Merger - Merge current slots with conversation context

Handles:
- Reference resolution (anaphora)
- Context carryover from previous turns
- Slot value updates and overrides
- Missing slot inference from context
"""

from typing import Dict, Any, List, Optional

class ContextMerger:
    """Merges current extraction results with conversation context"""
    
    def __init__(self):
        """Initialize context merger"""
        self.context_window = 5  # Number of previous turns to consider
    
    def merge(
        self,
        current_slots: Dict[str, Any],
        context: List[Dict[str, Any]],
        user_id: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Merge current slots with conversation context
        
        Args:
            current_slots: Slots extracted from current message
            context: Previous conversation history
            user_id: User identifier
            session_id: Session identifier
            
        Returns:
            Merged slots with context information
        """
        if not context:
            return {
                "slots": current_slots,
                "context_used": False
            }
        
        # Extract previous slots from context
        previous_slots = self._extract_previous_slots(context)
        
        # Merge current with previous (current takes precedence)
        merged_slots = self._merge_slots(previous_slots, current_slots)
        
        # Resolve references
        resolved_slots = self._resolve_references(merged_slots, context)
        
        # Handle implicit modifications
        final_slots = self._handle_modifications(resolved_slots, current_slots, context)
        
        return {
            "slots": final_slots,
            "context_used": True,
            "previous_slots": previous_slots,
            "context_turns_used": len(context)
        }
    
    def _extract_previous_slots(self, context: List[Dict]) -> Dict[str, Any]:
        """
        Extract slots from previous conversation turns
        
        Looks for the most recent search parameters
        """
        previous_slots = {}
        
        # Iterate through context in reverse (most recent first)
        for item in reversed(context):
            # Look for apartment search results
            if item.get("type") == "apartment_search":
                # TODO: Extract slots from previous search
                pass
        
        return previous_slots
    
    def _merge_slots(
        self,
        previous_slots: Dict[str, Any],
        current_slots: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Merge previous and current slots
        
        Current slots override previous ones
        """
        merged = previous_slots.copy()
        merged.update(current_slots)
        return merged
    
    def _resolve_references(
        self,
        slots: Dict[str, Any],
        context: List[Dict]
    ) -> Dict[str, Any]:
        """
        Resolve anaphoric references
        
        Examples:
        - "Tôi muốn căn đó" -> Resolve "đó" to specific apartment from context
        - "Cái rẻ hơn" -> Resolve comparison to previous price
        """
        # TODO: Implement reference resolution
        # This is complex and may require NLP models
        return slots
    
    def _handle_modifications(
        self,
        merged_slots: Dict[str, Any],
        current_slots: Dict[str, Any],
        context: List[Dict]
    ) -> Dict[str, Any]:
        """
        Handle implicit modifications
        
        Examples:
        - "Tăng giá lên 1 tỷ" -> Modify previous price constraint
        - "Thêm 1 phòng ngủ nữa" -> Increment bedroom count
        """
        # TODO: Implement modification handling
        # Detect modification keywords
        # Apply modifications to merged slots
        return merged_slots
    
    def detect_clarification_needed(self, slots: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Detect if clarification is needed
        
        Returns:
            None if no clarification needed
            Dict with clarification questions if needed
        """
        # TODO: Implement clarification detection
        # - Check for ambiguous slots
        # - Check for missing required slots
        # - Check for conflicting requirements
        
        return None

