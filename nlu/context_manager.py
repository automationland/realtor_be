"""
Context Merger - Merge with conversation context
"""
# TODO: Implement ContextMerger class

from collections import deque
from typing import Dict, Any


class ContextManager:
    def __init__(self, max_history: int = 5):
        self.history = deque(maxlen=max_history)

    def merge(self, current_payload: Dict[str, Any]) -> Dict[str, Any]:
        merged: Dict[str, Any] = {}

        for ctx in self.history:
            for k, v in ctx.items():
                if v is not None:
                    merged[k] = v

        for k, v in current_payload.items():
            if v is not None:
                merged[k] = v

        self.history.append(merged)

        return merged
    
    def reset(self):
        self.history.clear()
    
    def get_context(self) -> Dict[str, Any]:
        return dict(self.history[-1]) if self.history else {}


context_manager = ContextManager()
