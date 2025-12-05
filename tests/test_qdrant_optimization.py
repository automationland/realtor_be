import unittest
from unittest.mock import MagicMock, patch, call, ANY
import os
import sys
import json
import tempfile
import numpy as np

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.qdrant_service import get_qdrant_service, QdrantService

class TestQdrantOptimization(unittest.TestCase):
    
    def setUp(self):
        # Reset singleton
        import services.qdrant_service
        services.qdrant_service._qdrant_service_instance = None
        
        self.mock_client = MagicMock()
        with patch('services.qdrant_service.QdrantClient', return_value=self.mock_client):
            self.service = get_qdrant_service()
            # Force client init
            _ = self.service.client

    def test_create_collection_vector_size_check(self):
        """Test that vector size mismatch logs a warning."""
        # Mock existing collection with different size
        mock_collection = MagicMock()
        mock_collection.name = "test_collection"
        self.mock_client.get_collections.return_value.collections = [mock_collection]
        
        mock_info = MagicMock()
        mock_info.config.params.vectors.size = 1024
        self.mock_client.get_collection.return_value = mock_info
        
        with self.assertLogs('qdrant_service', level='WARNING') as cm:
            self.service.create_collection_if_not_exists("test_collection", vector_size=768)
            self.assertTrue(any("vector size" in log for log in cm.output))

    def test_create_payload_index_existence_check(self):
        """Test that index creation is skipped if it already exists."""
        # Mock existing index
        mock_info = MagicMock()
        mock_info.payload_schema = {'existing_field': {}}
        self.mock_client.get_collection.return_value = mock_info
        
        self.service.create_payload_index("test_collection", "existing_field")
        
        # Should not call create_payload_index
        self.mock_client.create_payload_index.assert_not_called()
        
    def test_upload_from_json_batching(self):
        """Test that upload_from_json uses batching."""
        # Create dummy JSON file
        data = {
            "data": [{"id": i, "text": f"item {i}"} for i in range(15)]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False, encoding='utf-8') as tmp:
            json.dump(data, tmp)
            tmp_path = tmp.name
            
        try:
            # Mock embedding model
            mock_embedding_model = MagicMock()
            mock_embedding_model.vector_dimension = 768
            # Return dummy vectors
            mock_embedding_model.encode_batch.side_effect = lambda texts, **kwargs: np.array([[0.1]*768 for _ in texts])
            
            # Mock upsert to avoid actual API call
            self.service.upsert_points = MagicMock()
            
            # Run upload with small batch size
            self.service.upload_from_json(tmp_path, "test_collection", embedding_model=mock_embedding_model, batch_size=5)
            
            # Should have called upsert 3 times (15 items / 5 batch size)
            self.assertEqual(self.service.upsert_points.call_count, 3)
            
            # Verify wait=False was used
            self.service.upsert_points.assert_called_with("test_collection", ANY, wait=False)
            
        finally:
            os.unlink(tmp_path)

if __name__ == '__main__':
    unittest.main()
