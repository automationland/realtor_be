import unittest
from unittest.mock import MagicMock, patch
import os
import sys

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.sales_agent import SalesAgent

class TestSalesAgentLazyInit(unittest.TestCase):
    
    def setUp(self):
        # Mock services to avoid real initialization
        self.mock_qdrant = MagicMock()
        self.mock_embedding = MagicMock()
        
    def test_lazy_initialization(self):
        """Test that Gemini is not initialized in constructor."""
        with patch('agents.sales_agent.genai') as mock_genai:
            # Set API key environment variable
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test_key"}):
                agent = SalesAgent(
                    qdrant_service=self.mock_qdrant,
                    embedding_service=self.mock_embedding
                )
                
                # Check that model is not initialized yet
                self.assertIsNone(agent._model)
                mock_genai.configure.assert_not_called()
                mock_genai.GenerativeModel.assert_not_called()
                
                # Access model property -> should trigger initialization
                model = agent.model
                
                # Verify initialization happened
                mock_genai.configure.assert_called_once_with(api_key="test_key")
                mock_genai.GenerativeModel.assert_called_once_with('gemini-1.5-flash')
                self.assertIsNotNone(model)

    def test_dependency_injection(self):
        """Test that we can inject a mock model."""
        mock_model = MagicMock()
        
        agent = SalesAgent(
            qdrant_service=self.mock_qdrant,
            embedding_service=self.mock_embedding,
            gemini_model=mock_model
        )
        
        # Check that injected model is used
        self.assertEqual(agent.model, mock_model)
        
        # Verify no genai calls were made (even if we access model)
        with patch('agents.sales_agent.genai') as mock_genai:
            _ = agent.model
            mock_genai.configure.assert_not_called()

    def test_missing_api_key(self):
        """Test error when API key is missing."""
        with patch.dict(os.environ, {}, clear=True):
            agent = SalesAgent(
                qdrant_service=self.mock_qdrant,
                embedding_service=self.mock_embedding
            )
            
            # Constructor should be fine
            self.assertIsNone(agent._model)
            
            # Accessing model should raise ValueError
            with self.assertRaises(ValueError) as cm:
                _ = agent.model
            
            self.assertIn("GEMINI_API_KEY not found", str(cm.exception))

if __name__ == '__main__':
    unittest.main()
