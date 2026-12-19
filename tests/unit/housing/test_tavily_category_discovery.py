import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.infrastructure.search import tavily_listings


def test_category_search_follows_only_own_individual_detail_with_its_photos(monkeypatch):
    parent = 'https://meeyland.com/ban-nha-rieng-phuong-liet-ha-noi-j12222'
    child = 'https://meeyland.com/ban-nha-rieng-ha-noi/307021669'
    hit = SimpleNamespace(
        url=parent, title='Bán nhà Phương Liệt, Hà Nội', domain='meeyland.com', raw_content='', snippet='Danh mục'
    )
    monkeypatch.setattr(tavily_listings, 'get_settings', lambda: SimpleNamespace(tavily_api_key='test-only'))
    monkeypatch.setattr(tavily_listings.TavilySearch, 'search', lambda *args: [hit])
    enrich = AsyncMock(
        return_value={
            'url': child,
            'title': 'Bán nhà Phương Liệt, Hà Nội',
            'images': ['https://cdn.example.vn/own-house.jpg'],
        }
    )
    monkeypatch.setattr(tavily_listings.listing_page_enricher, 'enrich', enrich)
    results = asyncio.run(tavily_listings.TavilyListingSearch().search('nhà Phương Liệt Hà Nội', limit=3))
    assert results[0]['url'] == child
    assert results[0]['images'] == ['https://cdn.example.vn/own-house.jpg']
    assert enrich.call_args.args[0]['_category'] is True


def test_category_cover_never_becomes_individual_listing(monkeypatch):
    parent = 'https://meeyland.com/ban-nha-rieng-phuong-liet-ha-noi-j12222'
    hit = SimpleNamespace(
        url=parent, title='Bán nhà Phương Liệt', domain='meeyland.com', raw_content='', snippet='Danh mục'
    )
    monkeypatch.setattr(tavily_listings, 'get_settings', lambda: SimpleNamespace(tavily_api_key='test-only'))
    monkeypatch.setattr(tavily_listings.TavilySearch, 'search', lambda *args: [hit])
    monkeypatch.setattr(
        tavily_listings.listing_page_enricher,
        'enrich',
        AsyncMock(
            return_value={
                'url': parent,
                'images': ['https://cdn.example.vn/category-cover.jpg'],
            }
        ),
    )
    assert asyncio.run(tavily_listings.TavilyListingSearch().search('nhà Phương Liệt', limit=3)) == []
