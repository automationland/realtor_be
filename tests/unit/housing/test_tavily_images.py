import json
from unittest.mock import MagicMock, patch

from app.infrastructure.websearch.tavily import TavilySearch


def test_listing_images_are_not_filled_from_query_wide_images():
    payload = {
        'results': [
            {
                'title': 'Nhà bán',
                'url': 'https://example.vn/listing/house',
                'content': 'Địa chỉ tin nhà',
                'images': [],
            },
            {
                'title': 'Căn hộ bán',
                'url': 'https://example.vn/listing/apartment',
                'content': 'Địa chỉ tin căn hộ',
                'images': [{'url': 'https://cdn.example.vn/listing/apartment.jpg'}],
            },
        ],
        'images': [{'url': 'https://cdn.example.vn/homepage/hero.jpg'}],
    }
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(payload).encode()

    with patch('urllib.request.urlopen', return_value=response):
        results = TavilySearch('test-key').search('nhà Bình Thạnh', 3)

    assert results[0].images == []
    assert results[1].images == ['https://cdn.example.vn/listing/apartment.jpg']
