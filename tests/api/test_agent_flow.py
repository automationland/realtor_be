
# tests/test_agent_flow.py
import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.application.agent.sales_agent import SalesAgent

def test_search_flow():
    print("\n--- Testing Search Flow ---")
    agent = SalesAgent()
    query = "Tìm cho tôi căn 2 phòng ngủ ở Thủ Đức giá dưới 3 tỷ"
    print(f"User: {query}")
    response = agent.handle_message(query)
    print(f"Agent: {response}")

def test_details_flow():
    print("\n--- Testing Details Flow ---")
    agent = SalesAgent()
    query = "Cho tôi xem chi tiết căn TD-2210"
    print(f"User: {query}")
    response = agent.handle_message(query)
    print(f"Agent: {response}")

def test_booking_flow():
    print("\n--- Testing Booking Flow ---")
    agent = SalesAgent()
    query = "Đặt lịch xem căn TD-2210 vào 9h sáng mai, số điện thoại 0909123456"
    print(f"User: {query}")
    response = agent.handle_message(query)
    print(f"Agent: {response}")

if __name__ == "__main__":
    test_search_flow()
    test_details_flow()
    test_booking_flow()
