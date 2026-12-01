
import os
import sys

# Add project root to path
# We assume this script is in backend/tests, so project root is ../.. relative to this file?
# Actually if we run from root, backend is in path.
# But let's follow the robust pattern:
curr_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(curr_dir, '..')
sys.path.append(backend_dir)

from dotenv import load_dotenv
load_dotenv()

from app.application.agent.sales_agent import get_sales_agent

def test_agent_flow():
    print("--- TESTING ESTATE AGENT WITH MEMORY (SalesAgent) ---")
    
    agent = get_sales_agent()
    thread_id = "test_search_flow_001"
    
    # Test 1: Search Listings (Initial Query)
    print("\n--- Test 1: Search Listings ---")
    question1 = "Tìm giúp tôi căn hộ 2 phòng ngủ giá dưới 3 tỷ"
    print(f"User: {question1}")
    try:
        # SalesAgent.handle_message uses session_id which maps to thread_id
        response1 = agent.handle_message(question1, session_id=thread_id)
        print(f"Agent: {response1}\n")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test 2: RAG / General Info (Context/Independent)
    print("--- Test 2: General Info / Context ---")
    question2 = "Dự án The Filmore có tiện ích gì?"
    print(f"User: {question2}")
    try:
        response2 = agent.handle_message(question2, session_id=thread_id)
        print(f"Agent: {response2}\n")
    except Exception as e:
        print(f"Error: {e}")

    # Test 3: Short-term Memory (Context Recall)
    print("--- Test 3: Short-term Memory (Context) ---")
    question3 = "Những căn đó có nội thất hoàn thiện không?" 
    print(f"User: {question3}")
    try:
        response3 = agent.handle_message(question3, session_id=thread_id)
        print(f"Agent: {response3}\n")
    except Exception as e:
        print(f"Error: {e}")

    print("\n--- Test Completed ---")

if __name__ == "__main__":
    test_agent_flow()
