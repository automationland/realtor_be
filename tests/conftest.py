import pytest
from fastapi.testclient import TestClient
from main import app

@pytest.fixture
def client():
    """FastAPI test client"""
    return TestClient(app)

@pytest.fixture
def sample_text():
    """Sample Vietnamese real estate query"""
    return "Tôi muốn tìm căn hộ 2 phòng ngủ dưới 3 tỷ ở Quận 1"

@pytest.fixture
def sample_query_greeting():
    return "Chào bạn"

@pytest.fixture
def sample_query_search():
    return "Tìm căn hộ 3PN ở Thảo Điền"