import unittest
from unittest.mock import MagicMock, patch
import os
import sys
import numpy as np

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.sales_agent import SalesAgent

class TestSalesAgentRefactored(unittest.TestCase):
    
    def setUp(self):
        # Mock services
        self.mock_qdrant = MagicMock()
        self.mock_embedding = MagicMock()
        self.mock_gemini_service = MagicMock()
        
    def test_initialization_with_service(self):
        """Test initialization with injected GeminiService."""
        agent = SalesAgent(
            qdrant_service=self.mock_qdrant,
            embedding_service=self.mock_embedding,
            gemini_service=self.mock_gemini_service
        )
        
        self.assertEqual(agent.gemini_service, self.mock_gemini_service)

    def test_search_apartments_fragile_fix(self):
        """Test search_apartments handles various embedding formats."""
        agent = SalesAgent(
            qdrant_service=self.mock_qdrant,
            embedding_service=self.mock_embedding,
            gemini_service=self.mock_gemini_service
        )
        
        # Case 1: 2D numpy array (batch)
        self.mock_embedding.encode.return_value = np.array([[0.1, 0.2, 0.3]])
        agent.search_apartments("query")
        self.mock_qdrant.search.assert_called()
        kwargs = self.mock_qdrant.search.call_args.kwargs
        self.assertEqual(kwargs['query_vector'], [0.1, 0.2, 0.3])
        
        # Case 2: 1D numpy array
        self.mock_embedding.encode.return_value = np.array([0.1, 0.2, 0.3])
        agent.search_apartments("query")
        kwargs = self.mock_qdrant.search.call_args.kwargs
        self.assertEqual(kwargs['query_vector'], [0.1, 0.2, 0.3])

        # Case 3: List of lists
        self.mock_embedding.encode.return_value = [[0.1, 0.2, 0.3]]
        agent.search_apartments("query")
        kwargs = self.mock_qdrant.search.call_args.kwargs
        self.assertEqual(kwargs['query_vector'], [0.1, 0.2, 0.3])

    def test_generate_response_context_truncation(self):
        """Test that context is truncated to MAX_CONTEXT_ITEMS."""
        agent = SalesAgent(
            qdrant_service=self.mock_qdrant,
            embedding_service=self.mock_embedding,
            gemini_service=self.mock_gemini_service
        )
        
        # Create 5 context items
        context = [{'ma_can': f'A{i}', 'score': 0.9} for i in range(5)]
        
        agent.generate_response("query", context=context)
        
        # Check that generate_content was called
        self.mock_gemini_service.generate_content.assert_called()
        call_args = self.mock_gemini_service.generate_content.call_args[0][0]
        
        # Check that only 3 items are in the prompt (MAX_CONTEXT_ITEMS = 3)
        self.assertIn("Căn 1:", call_args)
        self.assertIn("Căn 2:", call_args)
        self.assertIn("Căn 3:", call_args)
        self.assertNotIn("Căn 4:", call_args)

if __name__ == '__main__':
    unittest.main()
