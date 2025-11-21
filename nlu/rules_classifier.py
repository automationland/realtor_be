import re
from typing import Dict, Any, Optional
from config.patterns import GREETING_PATTERNS, THANKS_PATTERNS, CONTACT_PATTERNS

class RulesClassifier:

    def check_rules(self, text: str) -> Optional[Dict[str, Any]]:
       
        text_lower = text.lower().strip()

        if self._match_any(text_lower, GREETING_PATTERNS):
            return {
                "intent": "casual",
                "slots": {},
                "answer": "Hi! I'm your real estate assistant. I can help you find a home or provide investment advice!",
                "confidence": 1.0,
                "source": "rules" 
            }

        if self._match_any(text_lower, THANKS_PATTERNS):
            return {
                "intent": "casual",
                "slots": {},
                "answer": "You're welcome! Feel free to ask if you need any more help.",
                "confidence": 1.0,
                "source": "rules"
            }

        if self._match_any(text_lower, CONTACT_PATTERNS):
            return {
                "intent": "sales_assistance",
                "slots": {"action": "contact_info"},
                "answer": "Hotline: 1900 1008. Office at: District 1, Ho Chi Minh City.",
                "confidence": 1.0,
                "source": "rules"
            }

        return None

    def _match_any(self, text: str, patterns: list) -> bool:
        for pattern in patterns:
            if re.search(pattern, text):
                return True
        return False