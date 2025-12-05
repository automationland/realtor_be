import unittest
from unittest.mock import MagicMock, patch
import os
import sys
import threading
import numpy as np

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.embedding_service import get_embedding_service, EmbeddingService

class TestEmbeddingServiceFixes(unittest.TestCase):
    
    def setUp(self):
        # Reset singleton
        import services.embedding_service
        services.embedding_service._embedding_service_instance = None
        
        # Mock sentence_transformers module if not present
        if 'sentence_transformers' not in sys.modules:
            mock_module = MagicMock()
            sys.modules['sentence_transformers'] = mock_module
            self.mock_st_module = mock_module
        else:
            self.mock_st_module = None

    def tearDown(self):
        if self.mock_st_module:
            del sys.modules['sentence_transformers']
        
    def test_singleton_thread_safety(self):
        """Test that get_embedding_service is thread-safe."""
        instances = []
        
        def get_instance():
            import time
            time.sleep(0.01) # Simulate delay
            instances.append(get_embedding_service())
            
        threads = [threading.Thread(target=get_instance) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
            
        # All instances should be the same object
        first_instance = instances[0]
        for inst in instances[1:]:
            self.assertIs(inst, first_instance)

    def test_input_truncation(self):
        """Test that long inputs are truncated."""
        # Mock SentenceTransformer globally
        with patch('sentence_transformers.SentenceTransformer') as MockModel:
            mock_model_instance = MockModel.return_value
            # Mock encode to return dummy embedding
            mock_model_instance.encode.return_value = np.array([[0.1]*10])
            mock_model_instance.max_seq_length = 10
            
            service = get_embedding_service()
            # Force load model
            _ = service.model
            
            # Very long string
            long_text = "a" * 10000
            service.encode(long_text)
            
            # Check called args
            args, kwargs = mock_model_instance.encode.call_args
            input_text = args[0][0]
            
            # Should be truncated (heuristic limit is max_seq_length * 10)
            expected_limit = service.max_seq_length * 10
            self.assertLessEqual(len(input_text), expected_limit)

    def test_return_type_consistency(self):
        """Test that encode always returns numpy array."""
        with patch('sentence_transformers.SentenceTransformer') as MockModel:
            mock_model_instance = MockModel.return_value
            
            # Mock encode to return numpy array for initialization (dimension check)
            # and list for actual call (to test conversion)
            def encode_side_effect(texts, **kwargs):
                if texts == ["test"]:
                    return np.array([[0.1, 0.2]])
                return [[0.1, 0.2]]
            
            mock_model_instance.encode.side_effect = encode_side_effect
            
            service = get_embedding_service()
            _ = service.model
            
            result = service.encode("test")
            self.assertIsInstance(result, np.ndarray)
            
    def test_safe_import_torch(self):
        """Test fallback when torch is missing."""
        with patch.dict(sys.modules, {'torch': None}):
            service = EmbeddingService(device=None)
            self.assertEqual(service.device, "cpu")

if __name__ == '__main__':
    unittest.main()
