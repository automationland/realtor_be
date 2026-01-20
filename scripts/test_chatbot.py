"""
Quick test - Verify chatbot can use search tool
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.agents.sales_agent import get_sales_agent

def test_chatbot_search():
    """Test chatbot with search query"""
    print("="*60)
    print("Testing Chatbot with PostgreSQL Search")
    print("="*60)
    
    agent = get_sales_agent()
    
    # Test queries
    queries = [
        "Tìm căn hộ 2 phòng ngủ tại Quận 7 giá dưới 4 tỷ",
        "Có căn nào diện tích trên 70m2 không?",
        "Tìm căn 3 phòng ngủ"
    ]
    
    for i, query in enumerate(queries, 1):
        print(f"\n{'='*60}")
        print(f"Query {i}: {query}")
        print("="*60)
        
        try:
            response = agent.handle_message(query, session_id="test_session")
            print(f"\nResponse:\n{response}")
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
    
    print(f"\n{'='*60}")
    print("Test completed!")
    print("="*60)

if __name__ == "__main__":
    test_chatbot_search()
