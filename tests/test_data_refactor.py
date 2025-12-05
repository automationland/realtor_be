import unittest
from unittest.mock import MagicMock, patch, mock_open
import os
import sys
import tempfile
import shutil

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.qdrant_service import get_qdrant_service, QdrantService
from services.data_service import DataService
from models.data_models import ScanDataResponse

class TestDataRefactor(unittest.TestCase):
    
    def setUp(self):
        # Reset singleton
        import services.qdrant_service
        services.qdrant_service._qdrant_service_instance = None
        
    def test_qdrant_singleton(self):
        """Test that get_qdrant_service returns the same instance."""
        s1 = get_qdrant_service()
        s2 = get_qdrant_service()
        self.assertIs(s1, s2)
        self.assertIsInstance(s1, QdrantService)

    def test_qdrant_lazy_init(self):
        """Test that QdrantClient is not initialized until accessed."""
        service = get_qdrant_service()
        self.assertIsNone(service._client)
        
        # Mock QdrantClient
        with patch('services.qdrant_service.QdrantClient') as MockClient:
            _ = service.client
            MockClient.assert_called_once()
            self.assertIsNotNone(service._client)

    @patch('services.data_service.openpyxl.load_workbook')
    @patch('services.data_service.pd.read_excel')
    def test_data_service_process_path(self, mock_read_excel, mock_load_workbook):
        """Test DataService.process_excel_upload with file path."""
        service = DataService()
        
        # Mock Excel processing
        mock_wb = MagicMock()
        mock_wb.sheetnames = ['Sheet1']
        mock_load_workbook.return_value = mock_wb
        
        mock_df = MagicMock()
        mock_df.columns = ['Mã căn', 'Giá bán']
        mock_df.iterrows.return_value = []
        mock_read_excel.return_value = mock_df
        
        # Create a dummy file
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"dummy content")
            tmp_path = tmp.name
            
        try:
            result = service.process_excel_upload(tmp_path, "test.xlsx")
            self.assertEqual(result['message'], "Successfully processed test.xlsx")
        finally:
            os.unlink(tmp_path)

if __name__ == '__main__':
    unittest.main()
