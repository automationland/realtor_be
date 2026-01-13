#!/usr/bin/env python3
"""
Unit tests for STM (Short-Term Memory) - Conversation state management.

Usage:
    cd backend
    python -m tests.test_memory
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

from langchain_components.memory import ConversationSTM, STMSlots, get_session_stm, clear_session_stm


class TestMemory:
    """Test cases for Conversation STM."""

    def __init__(self):
        self.results = []

    def test_stm_initialization(self):
        """Test STM initializes with empty state."""
        stm = ConversationSTM()
        
        if stm.state.slots is None:
            return False, "Slots should not be None"
        
        if stm.state.dialog_state != "IDLE":
            return False, f"Expected dialog_state 'IDLE', got '{stm.state.dialog_state}'"
        
        return True, "STM initialized correctly"

    def test_merge_slots(self):
        """Test merging slots into STM."""
        stm = ConversationSTM()
        
        new_slots = {
            "so_phong_ngu": 2,
            "khu_vuc": "Quận 7"
        }
        
        # Use merge_slots() instead of update_slots()
        stm.merge_slots(new_slots)
        
        if stm.state.slots.so_phong_ngu != 2:
            return False, f"so_phong_ngu not updated: {stm.state.slots.so_phong_ngu}"
        
        if stm.state.slots.khu_vuc != "Quận 7":
            return False, f"khu_vuc not updated: {stm.state.slots.khu_vuc}"
        
        return True, "Slots merged correctly"

    def test_slot_merge_preserves_existing(self):
        """Test merging new slots preserves existing slots."""
        stm = ConversationSTM()
        
        # First merge
        stm.merge_slots({"so_phong_ngu": 2})
        
        # Second merge (should preserve so_phong_ngu)
        stm.merge_slots({"khu_vuc": "Quận 7"})
        
        # Both should exist
        if stm.state.slots.so_phong_ngu != 2:
            return False, "First slot was overwritten"
        
        if stm.state.slots.khu_vuc != "Quận 7":
            return False, "Second slot not added"
        
        return True, "Slots merged correctly, existing preserved"

    def test_slot_override(self):
        """Test that new value overrides old value for same slot."""
        stm = ConversationSTM()
        
        stm.merge_slots({"so_phong_ngu": 2})
        stm.merge_slots({"so_phong_ngu": 3})
        
        if stm.state.slots.so_phong_ngu != 3:
            return False, f"Slot not overridden: {stm.state.slots.so_phong_ngu}"
        
        return True, "Slot override works (NEWEST WINS)"

    def test_add_messages(self):
        """Test adding messages to conversation history."""
        stm = ConversationSTM()
        
        # Use add_user_message and add_ai_message
        stm.add_user_message("Tôi muốn tìm căn hộ")
        stm.add_ai_message("Vâng, bạn cần căn hộ như thế nào?")
        
        history = stm.get_chat_history()
        
        if len(history) != 2:
            return False, f"Expected 2 messages, got {len(history)}"
        
        return True, f"Chat history: {len(history)} messages"

    def test_get_context_string(self):
        """Test getting context as formatted string for LLM."""
        stm = ConversationSTM()
        
        stm.merge_slots({"so_phong_ngu": 2, "khu_vuc": "Quận 7"})
        stm.add_user_message("Tìm căn hộ 2PN Quận 7")
        
        context = stm.get_context_string()
        
        if not isinstance(context, str):
            return False, f"Expected string, got {type(context)}"
        
        # Context should contain slots info
        if "2" not in context and "Quận 7" not in context:
            return False, "Context missing slot information"
        
        return True, f"Context string generated successfully"

    def test_get_filters_for_search(self):
        """Test converting slots to search filters."""
        stm = ConversationSTM()
        
        stm.merge_slots({
            "so_phong_ngu": 2,
            "khu_vuc": "Quận 7",
            "gia_ban_max": 3000000000
        })
        
        filters = stm.get_filters_for_search()
        
        if filters.get("so_phong_ngu") != 2:
            return False, f"so_phong_ngu missing: {filters}"
        
        if filters.get("khu_vuc") != "Quận 7":
            return False, f"khu_vuc missing: {filters}"
        
        if filters.get("gia_ban_max") != 3000000000:
            return False, f"gia_ban_max missing: {filters}"
        
        return True, f"Filters: {filters}"

    def test_clear_slot(self):
        """Test clearing a specific slot."""
        stm = ConversationSTM()
        
        stm.merge_slots({"so_phong_ngu": 2, "khu_vuc": "Quận 7"})
        stm.clear_slot("khu_vuc")
        
        if stm.state.slots.so_phong_ngu != 2:
            return False, "so_phong_ngu was incorrectly cleared"
        
        if stm.state.slots.khu_vuc is not None:
            return False, f"khu_vuc not cleared: {stm.state.slots.khu_vuc}"
        
        return True, "Single slot cleared successfully"

    def test_reset(self):
        """Test resetting STM to initial state."""
        stm = ConversationSTM()
        
        stm.merge_slots({"so_phong_ngu": 2, "khu_vuc": "Quận 7"})
        stm.add_user_message("Test message")
        stm.update_dialog_state("COLLECTING")
        
        stm.reset()
        
        if stm.state.slots.so_phong_ngu is not None:
            return False, "Slots not cleared after reset"
        
        if stm.state.dialog_state != "IDLE":
            return False, f"Dialog state not reset: {stm.state.dialog_state}"
        
        if len(stm.get_chat_history()) != 0:
            return False, "Chat history not cleared"
        
        return True, "STM reset successfully"

    def test_dialog_state_transition(self):
        """Test dialog state transitions."""
        stm = ConversationSTM()
        
        # Initial state
        if stm.state.dialog_state != "IDLE":
            return False, f"Initial state should be IDLE, got {stm.state.dialog_state}"
        
        # Transition to COLLECTING
        stm.update_dialog_state("COLLECTING")
        
        if stm.state.dialog_state != "COLLECTING":
            return False, "State transition failed"
        
        # Transition to PRESENTING
        stm.update_dialog_state("PRESENTING")
        
        if stm.state.dialog_state != "PRESENTING":
            return False, "Second transition failed"
        
        return True, "Dialog state transitions work"

    def test_last_intent_tracking(self):
        """Test tracking of last intent."""
        stm = ConversationSTM()
        
        stm.set_last_intent("search_apartment")
        
        if stm.state.last_intent != "search_apartment":
            return False, f"Last intent not tracked: {stm.state.last_intent}"
        
        return True, "Last intent tracked"

    def test_to_dict(self):
        """Test converting STM state to dictionary."""
        stm = ConversationSTM()
        
        stm.merge_slots({"so_phong_ngu": 2, "khu_vuc": "Quận 7"})
        stm.update_dialog_state("COLLECTING")
        stm.set_last_intent("search_apartment")
        
        state_dict = stm.to_dict()
        
        if "slots" not in state_dict:
            return False, "Missing slots in dict"
        
        if "dialog_state" not in state_dict:
            return False, "Missing dialog_state in dict"
        
        if state_dict["dialog_state"] != "COLLECTING":
            return False, f"Wrong dialog_state: {state_dict['dialog_state']}"
        
        return True, "to_dict() works correctly"

    def test_session_management(self):
        """Test session-based STM management."""
        session_id = "test_session_123"
        
        # Get session STM
        stm = get_session_stm(session_id)
        stm.merge_slots({"so_phong_ngu": 3})
        
        # Get same session again
        stm2 = get_session_stm(session_id)
        
        if stm2.state.slots.so_phong_ngu != 3:
            return False, "Session not preserved"
        
        # Clear session
        clear_session_stm(session_id)
        
        # New session should be empty
        stm3 = get_session_stm(session_id)
        
        if stm3.state.slots.so_phong_ngu is not None:
            return False, "Session not cleared properly"
        
        return True, "Session management works"

    def run_all_tests(self):
        """Run all tests and collect results."""
        tests = [
            ("STM initialization", self.test_stm_initialization),
            ("Merge slots", self.test_merge_slots),
            ("Slot merge preserves existing", self.test_slot_merge_preserves_existing),
            ("Slot override", self.test_slot_override),
            ("Add messages", self.test_add_messages),
            ("Get context string", self.test_get_context_string),
            ("Get filters for search", self.test_get_filters_for_search),
            ("Clear slot", self.test_clear_slot),
            ("Reset STM", self.test_reset),
            ("Dialog state transition", self.test_dialog_state_transition),
            ("Last intent tracking", self.test_last_intent_tracking),
            ("to_dict()", self.test_to_dict),
            ("Session management", self.test_session_management),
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
    print("Testing STM (Short-Term Memory)")
    print("=" * 60)
    
    test_suite = TestMemory()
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
        print("All STM tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    main()
