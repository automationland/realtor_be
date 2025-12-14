#!/usr/bin/env python3
"""
Unit tests for Decision Chain - Action decision logic.

Usage:
    cd backend
    python -m tests.test_decision_chain
"""

import os
import sys
import io

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from langchain_components.chains.decision_chain import (
    DecisionEngine, 
    DecisionOutput, 
    ActionType
)


class TestDecisionChain:
    """Test cases for Decision Chain."""

    def __init__(self):
        self.decision_engine = DecisionEngine()
        self.results = []

    def test_search_action_with_all_slots(self):
        """Test SEARCH_LISTINGS action when all required slots are filled."""
        # NLU result format: intent, intent_confidence, payload.filters
        nlu_result = {
            "intent": "search_apartment",
            "intent_confidence": 0.95,
            "payload": {
                "filters": {
                    "so_phong_ngu": 2,
                    "gia_ban_max": 3000000000,
                    "khu_vuc": "Quận 7"
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        # Result is DecisionOutput object
        if not isinstance(result, DecisionOutput):
            return False, f"Expected DecisionOutput, got {type(result)}"
        
        if result.action != ActionType.SEARCH_LISTINGS:
            return False, f"Expected action SEARCH_LISTINGS, got '{result.action}'"
        
        return True, f"Action: {result.action.value}"

    def test_ask_slot_action_missing_slots(self):
        """Test ASK_SLOT action when required slots are missing."""
        nlu_result = {
            "intent": "search_apartment",
            "intent_confidence": 0.9,
            "payload": {
                "filters": {}  # No location - khu_vuc or du_an missing
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.ASK_SLOT:
            return False, f"Expected ASK_SLOT, got '{result.action}'"
        
        # Should ask for khu_vuc since it's highest priority missing slot
        slot = result.payload.get("slot")
        if slot != "khu_vuc":
            return False, f"Expected to ask for 'khu_vuc', got '{slot}'"
        
        return True, f"Action: {result.action.value}, asking for: {slot}"

    def test_general_chat_smalltalk(self):
        """Test SMALLTALK action for general_chat intent."""
        nlu_result = {
            "intent": "general_chat",
            "intent_confidence": 0.98,
            "payload": {"filters": {}}
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.SMALLTALK:
            return False, f"Expected SMALLTALK, got '{result.action}'"
        
        return True, f"Action: {result.action.value}"

    def test_low_confidence_rephrase(self):
        """Test ASK_REPHRASE action when confidence is low."""
        nlu_result = {
            "intent": "search_apartment",
            "intent_confidence": 0.3,  # Below threshold (0.6)
            "payload": {"filters": {}}
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.ASK_REPHRASE:
            return False, f"Expected ASK_REPHRASE, got '{result.action}'"
        
        reason = result.payload.get("reason")
        if reason != "low_confidence":
            return False, f"Expected reason 'low_confidence', got '{reason}'"
        
        return True, f"Action: {result.action.value}, reason: {reason}"

    def test_show_details_action(self):
        """Test SHOW_DETAILS action for show_details intent."""
        nlu_result = {
            "intent": "show_details",
            "intent_confidence": 0.92,
            "payload": {
                "filters": {
                    "ma_can": "SKY-2.03"
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.SHOW_DETAILS:
            return False, f"Expected SHOW_DETAILS, got '{result.action}'"
        
        ma_can = result.payload.get("ma_can_ho")
        if ma_can != "SKY-2.03":
            return False, f"Expected ma_can_ho 'SKY-2.03', got '{ma_can}'"
        
        return True, f"Action: {result.action.value}, ma_can_ho: {ma_can}"

    def test_book_appointment_action(self):
        """Test BOOK_APPOINTMENT action when all booking slots present."""
        nlu_result = {
            "intent": "book_appointment",
            "intent_confidence": 0.92,
            "payload": {
                "filters": {
                    "ma_can_ho": "SKY-2.03",
                    "thoi_gian": "2024-01-15 14:00",
                    "sdt": "0901234567"
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.BOOK_APPOINTMENT:
            return False, f"Expected BOOK_APPOINTMENT, got '{result.action}'"
        
        return True, f"Action: {result.action.value}"

    def test_book_appointment_missing_slots(self):
        """Test ASK_SLOT when booking slots are missing."""
        nlu_result = {
            "intent": "book_appointment",
            "intent_confidence": 0.92,
            "payload": {
                "filters": {
                    "ma_can_ho": "SKY-2.03"
                    # Missing thoi_gian and sdt
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.ASK_SLOT:
            return False, f"Expected ASK_SLOT, got '{result.action}'"
        
        slot = result.payload.get("slot")
        if slot not in ["thoi_gian", "sdt"]:
            return False, f"Expected to ask for 'thoi_gian' or 'sdt', got '{slot}'"
        
        return True, f"Action: {result.action.value}, asking for: {slot}"

    def test_ask_question_rag(self):
        """Test RAG_LOOKUP action for ask_question intent."""
        nlu_result = {
            "intent": "ask_question",
            "intent_confidence": 0.88,
            "payload": {
                "filters": {
                    "chu_de": "pháp lý"
                }
            },
            "original_query": "Thủ tục mua căn hộ như thế nào?"
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        if result.action != ActionType.RAG_LOOKUP:
            return False, f"Expected RAG_LOOKUP, got '{result.action}'"
        
        topic = result.payload.get("topic")
        return True, f"Action: {result.action.value}, topic: {topic}"

    def test_filter_extraction_in_payload(self):
        """Test that filters are correctly passed in payload."""
        nlu_result = {
            "intent": "search_apartment",
            "intent_confidence": 0.95,
            "payload": {
                "filters": {
                    "so_phong_ngu": 2,
                    "gia_ban_max": 3000000000,
                    "khu_vuc": "Quận 7",
                    "dien_tich_min": 60
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        filters = result.payload.get("filters", {})
        
        if not filters:
            return False, "No filters in payload"
        
        checks = []
        if filters.get("so_phong_ngu") == 2:
            checks.append("so_phong_ngu ✓")
        if filters.get("gia_ban_max") == 3000000000:
            checks.append("gia_ban_max ✓")
        if filters.get("khu_vuc") == "Quận 7":
            checks.append("khu_vuc ✓")
        
        return len(checks) >= 2, f"Filters: {', '.join(checks)}"

    def test_search_with_du_an_only(self):
        """Test search passes with du_an instead of khu_vuc."""
        nlu_result = {
            "intent": "search_apartment",
            "intent_confidence": 0.95,
            "payload": {
                "filters": {
                    "du_an": "Sky 89"
                    # No khu_vuc, but has du_an
                }
            }
        }
        
        result = self.decision_engine.decide(nlu_result)
        
        # Should SEARCH_LISTINGS because du_an is a valid location identifier
        if result.action != ActionType.SEARCH_LISTINGS:
            return False, f"Expected SEARCH_LISTINGS with du_an, got '{result.action}'"
        
        return True, f"Action: {result.action.value} (du_an accepted as location)"

    def run_all_tests(self):
        """Run all tests and collect results."""
        tests = [
            ("Search with all slots", self.test_search_action_with_all_slots),
            ("Ask slot when missing", self.test_ask_slot_action_missing_slots),
            ("General chat smalltalk", self.test_general_chat_smalltalk),
            ("Low confidence rephrase", self.test_low_confidence_rephrase),
            ("Show details action", self.test_show_details_action),
            ("Book appointment action", self.test_book_appointment_action),
            ("Book appointment missing slots", self.test_book_appointment_missing_slots),
            ("Ask question RAG", self.test_ask_question_rag),
            ("Filter extraction", self.test_filter_extraction_in_payload),
            ("Search with du_an only", self.test_search_with_du_an_only),
        ]
        
        for name, test_func in tests:
            try:
                passed, message = test_func()
                self.results.append((name, passed, message))
            except Exception as e:
                self.results.append((name, False, str(e)))
        
        return self.results


def main():
    print("=" * 60)
    print("Testing Decision Chain")
    print("=" * 60)
    
    test_suite = TestDecisionChain()
    results = test_suite.run_all_tests()
    
    print("\nTest Results:")
    print("-" * 60)
    
    all_passed = True
    for name, passed, message in results:
        status = "PASS ✓" if passed else "FAIL ✗"
        print(f"  {name}: {status}")
        if message:
            print(f"    → {message}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("All Decision Chain tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    main()
