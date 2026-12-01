#!/usr/bin/env python3
"""
Unit tests for NLU Chain - Intent and Slot extraction.

Usage:
    cd backend
    python -m tests.test_nlu_chain
"""

import os
import sys
import io
import asyncio
import uuid

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from langchain_components.chains.nlu_chain import NLUChain
from langchain_components.memory import get_session_stm, clear_session_stm


class TestNLUChain:
    """Test cases for NLU Chain."""

    def __init__(self):
        self.nlu_chain = NLUChain()
        self.results = []

    async def test_search_intent(self):
        """Test detection of search_apartment intent."""
        session_id = f"test-search-{uuid.uuid4().hex[:8]}"
        message = "Tôi muốn tìm căn hộ 2 phòng ngủ ở Quận 7"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            
            intent = result.get("intent")
            confidence = result.get("intent_confidence", 0)
            
            if intent != "search_apartment":
                return False, f"Expected intent 'search_apartment', got '{intent}'"
            
            return True, f"Intent: {intent}, confidence: {confidence:.2f}"
        finally:
            clear_session_stm(session_id)

    async def test_slot_extraction_via_result(self):
        """Test that slots are extracted and returned in result payload."""
        session_id = f"test-slots-{uuid.uuid4().hex[:8]}"
        message = "Tìm căn hộ 2 phòng ngủ, giá dưới 3 tỷ, ở Quận 7"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            
            # Get slots from result payload filters (merged from STM)
            filters = result.get("payload", {}).get("filters", {})
            raw_slots = result.get("payload", {}).get("raw_slots", {})
            
            checks = []
            
            # Check so_phong_ngu (in either filters or raw_slots)
            so_phong_ngu = filters.get("so_phong_ngu") or raw_slots.get("so_phong_ngu")
            if so_phong_ngu == 2:
                checks.append("so_phong_ngu ✓")
            else:
                checks.append(f"so_phong_ngu: expected 2, got {so_phong_ngu}")
            
            # Check gia_ban_max
            gia_ban_max = filters.get("gia_ban_max") or raw_slots.get("gia_ban_max")
            if gia_ban_max:
                checks.append("gia_ban_max ✓")
            else:
                checks.append("gia_ban_max: missing")
            
            # Check khu_vuc
            khu_vuc = filters.get("khu_vuc") or raw_slots.get("khu_vuc")
            if khu_vuc and "7" in str(khu_vuc):
                checks.append("khu_vuc ✓")
            else:
                checks.append(f"khu_vuc: expected 'Quận 7', got {khu_vuc}")
            
            all_good = all("✓" in c for c in checks)
            return all_good, ", ".join(checks)
        finally:
            clear_session_stm(session_id)

    async def test_greeting_or_search_intent(self):
        """Test detection of greeting that includes search context."""
        session_id = f"test-greet-{uuid.uuid4().hex[:8]}"
        message = "Xin chào, tôi cần tư vấn mua nhà"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            intent = result.get("intent")
            
            # Both greeting and search_apartment are acceptable
            if intent in ["greeting", "general_chat", "search_apartment"]:
                return True, f"Intent: {intent}"
            
            return False, f"Expected 'greeting' or 'search_apartment', got '{intent}'"
        finally:
            clear_session_stm(session_id)

    async def test_ask_question_intent(self):
        """Test detection of ask_question intent."""
        session_id = f"test-ask-{uuid.uuid4().hex[:8]}"
        message = "Căn này giá bao nhiêu?"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            intent = result.get("intent")
            
            # Could be ask_question, show_details, or search_apartment
            if intent in ["ask_question", "show_details", "search_apartment"]:
                return True, f"Intent: {intent}"
            
            return False, f"Expected question-related intent, got '{intent}'"
        finally:
            clear_session_stm(session_id)

    async def test_context_preservation(self):
        """Test that context is preserved across messages via same session."""
        session_id = f"test-context-{uuid.uuid4().hex[:8]}"
        
        try:
            # First message - sets so_phong_ngu
            msg1 = "Tìm căn hộ 2 phòng ngủ"
            result1 = await self.nlu_chain.process(msg1, session_id)
            
            # Get STM for this session
            stm = get_session_stm(session_id)
            
            # Check first slot was set
            if stm.state.slots.so_phong_ngu != 2:
                return False, f"First slot not set: {stm.state.slots.so_phong_ngu}"
            
            # Second message - sets khu_vuc (should preserve so_phong_ngu)
            msg2 = "Ở Quận 7"
            result2 = await self.nlu_chain.process(msg2, session_id)
            
            # Check both slots are now present in STM
            has_rooms = stm.state.slots.so_phong_ngu == 2
            has_location = stm.state.slots.khu_vuc and "7" in str(stm.state.slots.khu_vuc)
            
            if has_rooms and has_location:
                return True, f"Context preserved: so_phong_ngu={stm.state.slots.so_phong_ngu}, khu_vuc={stm.state.slots.khu_vuc}"
            
            return False, f"Context not preserved: rooms={has_rooms} ({stm.state.slots.so_phong_ngu}), location={has_location} ({stm.state.slots.khu_vuc})"
        finally:
            clear_session_stm(session_id)

    async def test_price_extraction(self):
        """Test extraction of price information."""
        session_id = f"test-price-{uuid.uuid4().hex[:8]}"
        message = "Tìm căn hộ giá khoảng 2 đến 3 tỷ"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            
            # Get STM for this session
            stm = get_session_stm(session_id)
            
            # Check if price was extracted (either min, max, or both)
            has_min = stm.state.slots.gia_ban_min is not None
            has_max = stm.state.slots.gia_ban_max is not None
            
            # Also check in result payload
            filters = result.get("payload", {}).get("filters", {})
            raw_slots = result.get("payload", {}).get("raw_slots", {})
            
            has_min_result = filters.get("gia_ban_min") or raw_slots.get("gia_ban_min")
            has_max_result = filters.get("gia_ban_max") or raw_slots.get("gia_ban_max")
            
            if has_min or has_max or has_min_result or has_max_result:
                return True, f"Price extracted: STM(min={stm.state.slots.gia_ban_min}, max={stm.state.slots.gia_ban_max}), Result(min={has_min_result}, max={has_max_result})"
            
            return False, "Price not extracted"
        finally:
            clear_session_stm(session_id)

    async def test_payload_structure(self):
        """Test that NLU result contains proper payload structure."""
        session_id = f"test-payload-{uuid.uuid4().hex[:8]}"
        message = "Tìm căn hộ 2 phòng ngủ Quận 7"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            
            # Check result structure
            if "intent" not in result:
                return False, "Missing 'intent' in result"
            
            if "intent_confidence" not in result and "confidence" not in result:
                return False, "Missing confidence in result"
            
            if "payload" not in result:
                return False, "Missing 'payload' in result"
            
            payload = result["payload"]
            if "filters" not in payload:
                return False, "Missing 'filters' in payload"
            
            return True, f"Result structure valid: intent={result['intent']}"
        finally:
            clear_session_stm(session_id)

    async def test_result_context_includes_slots(self):
        """Test that result context includes updated slots."""
        session_id = f"test-result-ctx-{uuid.uuid4().hex[:8]}"
        message = "Tìm căn hộ 2 phòng ngủ, giá 3 tỷ, Quận 7"
        
        try:
            result = await self.nlu_chain.process(message, session_id)
            
            context = result.get("context", {})
            slots = context.get("slots", {})
            
            if not slots:
                return False, "No slots in result context"
            
            # At least one slot should be present
            slot_count = len([v for v in slots.values() if v is not None])
            
            if slot_count >= 1:
                return True, f"Context has {slot_count} slots: {slots}"
            
            return False, f"Not enough slots: {slots}"
        finally:
            clear_session_stm(session_id)

    def run_all_tests(self):
        """Run all tests and collect results."""
        tests = [
            ("Search intent detection", self.test_search_intent),
            ("Slot extraction via result", self.test_slot_extraction_via_result),
            ("Greeting/search intent", self.test_greeting_or_search_intent),
            ("Ask question intent", self.test_ask_question_intent),
            ("Context preservation", self.test_context_preservation),
            ("Price extraction", self.test_price_extraction),
            ("Payload structure", self.test_payload_structure),
            ("Result context slots", self.test_result_context_includes_slots),
        ]
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        for name, test_func in tests:
            try:
                passed, message = loop.run_until_complete(test_func())
                self.results.append((name, passed, message))
            except Exception as e:
                self.results.append((name, False, str(e)))
        
        loop.close()
        return self.results


def main():
    print("=" * 60)
    print("Testing NLU Chain")
    print("=" * 60)
    
    test_suite = TestNLUChain()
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
        print("All NLU Chain tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    main()
