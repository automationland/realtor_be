"""HTTP contracts for photo listings, independent of live search availability."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application.housing.web_search import HousingWebSearch, SearchUnavailable
from app.interfaces.api.public import listings


class Provider:
    async def search(self, query, *, limit):
        return [
            {
                'title': f'Bán nhà riêng {area}, Hà Nội',
                'url': f'https://example.vn/house-{index}',
                'snippet': f'Nhà {area}, Hà Nội, giá 6,7 tỷ · 35 m² · 191,43 tr/m²',
                'source_domain': 'example.vn',
                'search_rank': index + 1,
                'images': [f'https://cdn.example.vn/house-{index}.jpg'],
            }
            for index, area in enumerate(['Hoàn Kiếm', 'Ba Đình', 'Tây Hồ'])
        ]


class NoGeocoder:
    async def geocode(self, query):
        return None


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(listings, 'housing_web_search', HousingWebSearch(Provider(), NoGeocoder()))
    monkeypatch.setattr(listings, 'web_provider', SimpleNamespace(last_used='test'))
    monkeypatch.setattr(listings, 'get_settings', lambda: SimpleNamespace(web_listing_save_on_search=False))
    monkeypatch.setattr(listings, 'saved_listing_fallback', SimpleNamespace(for_area=lambda *a, **k: []))
    monkeypatch.setattr(listings, 'parcels_by_url', lambda uow, urls: {})

    async def no_boundary(area):
        return None

    monkeypatch.setattr(listings, 'boundary_for', no_boundary)
    app = FastAPI()
    app.include_router(listings.router)
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(('area', 'count'), [('Hà Nội', 3), ('Hoàn Kiếm Hà Nội', 1)])
def test_hanoi_photo_results_are_returned_even_when_house_coordinates_are_missing(client, area, count):
    response = client.get('/api/v1/listings/search', params={'q': f'Tìm nhà tại {area}', 'limit': 3})
    assert response.status_code == 200
    data = response.json()
    assert data['total_found'] == count
    assert all(row['images'] and row['coordinates'] is None for row in data['results'])
    assert all(row['price_vnd'] == 6_700_000_000 for row in data['results'])
    assert data['retrieval']['requested_area'] == area
    assert data['retrieval']['returned_count'] == count
    assert all(row['location_evidence']['source_url'] == row['url'] for row in data['results'])
    assert all(row['address'] is None for row in data['results'])


def test_ward_and_city_are_both_required_with_a_traceable_reason_for_rejection(client, monkeypatch):
    class ScopedProvider:
        async def search(self, query, *, limit):
            return [
                {
                    'title': 'Bán nhà tại phường Phương Liệt, Hà Nội',
                    'address': address,
                    'snippet': address,
                    'source_domain': 'example.vn',
                    'url': f'https://example.vn/own-house-{index}',
                    'search_rank': index + 1,
                    'images': [f'https://cdn.example.vn/own-house-{index}.jpg'],
                }
                for index, address in enumerate(
                    [
                        '16 Hoàng Văn Thái, phường Phương Liệt, Hà Nội',
                        '12 Đường A, phường Khương Trung, Hà Nội',
                        '12 Đường A, phường Phương Liệt, Đà Nẵng',
                    ]
                )
            ]

    monkeypatch.setattr(listings, 'housing_web_search', HousingWebSearch(ScopedProvider(), NoGeocoder()))
    response = client.get(
        '/api/v1/listings/search',
        params={
            'q': 'Tìm nhà tại phường Phương Liệt, Hà Nội, Việt Nam',
            'limit': 10,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data['retrieval']['requested_area'] == 'phường Phương Liệt, Hà Nội'
    assert data['retrieval']['excluded_counts']['location_unconfirmed'] == 2
    assert len(data['results']) == 1
    assert data['results'][0]['location_evidence']['evidence_text'] == data['results'][0]['address']
    assert data['results'][0]['location_evidence']['source_url'] == data['results'][0]['url']


def test_search_failure_is_reported_as_failure_instead_of_no_listings(client, monkeypatch):
    class FailingProvider:
        async def search(self, query, *, limit):
            raise SearchUnavailable('Nguồn tìm kiếm tạm thời không phản hồi')

    monkeypatch.setattr(listings, 'housing_web_search', HousingWebSearch(FailingProvider(), NoGeocoder()))
    response = client.get('/api/v1/listings/search', params={'q': 'Tìm nhà tại Hà Nội'})
    assert response.status_code == 502
    assert 'không phản hồi' in response.json()['detail']


def test_successful_empty_search_uses_area_scoped_saved_listings(client, monkeypatch):
    from datetime import UTC, datetime

    async def empty_search(query, limit):
        return {
            'query': query,
            'source': 'test',
            'fallback_status': 'pending',
            'fallback_message': 'pending',
            'total_found': 0,
            'fetched_at': datetime.now(UTC),
            'results': [],
            'retrieval': {
                'requested_area': 'Đà Nẵng',
                'provider_query': query,
                'candidate_count': 0,
                'raw_count': 0,
                'returned_count': 0,
                'excluded_counts': {},
            },
        }

    class SavedFallback:
        requested = None

        def for_area(self, area, query, limit, exclude_urls=None):
            self.requested = (area, query, limit)
            return [
                {
                    'id': f'saved-{index}',
                    'title': f'Bán nhà tại Đà Nẵng {index}',
                    'url': f'https://example.vn/da-nang-{index}',
                    'snippet': 'Tin đã lưu',
                    'source_domain': 'example.vn',
                    'search_rank': index,
                    'images': [f'https://cdn.example.vn/house-{index}.jpg'],
                    'location_evidence': {
                        'requested_area': 'Đà Nẵng',
                        'matched_parts': ['da nang'],
                        'source_field': 'address',
                        'evidence_text': 'Đà Nẵng',
                        'source_url': f'https://example.vn/da-nang-{index}',
                    },
                }
                for index in (1, 2)
            ]

    fallback = SavedFallback()
    monkeypatch.setattr(listings, 'housing_web_search', SimpleNamespace(search=empty_search))
    monkeypatch.setattr(listings, 'saved_listing_fallback', fallback)

    response = client.get('/api/v1/listings/search', params={'q': 'Tìm căn nhà ở Đà Nẵng', 'limit': 10})

    assert response.status_code == 200
    data = response.json()
    assert len(data['results']) == 2
    assert data['fallback_status'] == 'postgres_random'
    assert data['source'] == 'postgresql_random_saved'
    assert data['retrieval']['returned_count'] == 2
    assert fallback.requested == ('Đà Nẵng', 'Tìm căn nhà ở Đà Nẵng', 3)


def _saved(index, area='Hà Nội'):
    return {
        'id': f'saved-{index}',
        'title': f'Bán nhà riêng {area} {index}',
        'url': f'https://saved.example.vn/house-{index}',
        'snippet': 'Tin đã lưu',
        'source_domain': 'saved.example.vn',
        'search_rank': index,
        'images': [f'https://cdn.example.vn/saved-{index}.jpg'],
    }


class _RecordingFallback:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def for_area(self, area, query, limit, exclude_urls=None):
        self.calls.append((area, limit, set(exclude_urls or ())))
        return self.rows[:limit]


def test_few_web_results_are_topped_up_with_saved_listings(client, monkeypatch):
    class OneResult:
        async def search(self, query, *, limit):
            return (await Provider().search(query, limit=limit))[:1]

    fallback = _RecordingFallback([_saved(1), _saved(2), _saved(3)])
    monkeypatch.setattr(listings, 'housing_web_search', HousingWebSearch(OneResult(), NoGeocoder()))
    monkeypatch.setattr(listings, 'saved_listing_fallback', fallback)

    data = client.get('/api/v1/listings/search', params={'q': 'Tìm nhà tại Hà Nội', 'limit': 10}).json()

    assert [item['id'] for item in data['results']] == ['web-1', 'saved-1', 'saved-2']
    assert data['fallback_status'] == 'web_plus_saved'
    assert data['source'] == 'test+postgresql_saved'
    assert data['total_found'] == 3
    assert fallback.calls[0][1] == 2
    assert 'https://example.vn/house-0' in fallback.calls[0][2]


def test_enough_web_results_do_not_touch_saved_listings(client, monkeypatch):
    fallback = _RecordingFallback([_saved(1)])
    monkeypatch.setattr(listings, 'saved_listing_fallback', fallback)

    data = client.get('/api/v1/listings/search', params={'q': 'Tìm nhà tại Hà Nội', 'limit': 3}).json()

    assert len(data['results']) == 3
    assert data['fallback_status'] == 'pending'
    assert fallback.calls == []


def test_web_outage_serves_saved_listings_instead_of_an_error(client, monkeypatch):
    class FailingProvider:
        async def search(self, query, *, limit):
            raise SearchUnavailable('quota exceeded')

    monkeypatch.setattr(listings, 'housing_web_search', HousingWebSearch(FailingProvider(), NoGeocoder()))
    monkeypatch.setattr(listings, 'saved_listing_fallback', _RecordingFallback([_saved(1), _saved(2)]))

    response = client.get('/api/v1/listings/search', params={'q': 'Tìm nhà tại Hà Nội'})

    assert response.status_code == 200
    data = response.json()
    assert data['fallback_status'] == 'saved_only'
    assert data['source'] == 'postgresql_saved'
    assert [item['id'] for item in data['results']] == ['saved-1', 'saved-2']


def test_listing_with_a_drawn_parcel_carries_it(client, monkeypatch):
    feature = {
        'type': 'Feature',
        'geometry': {'type': 'Polygon', 'coordinates': []},
        'properties': {'parcel_no': '607'},
    }
    monkeypatch.setattr(listings, 'parcels_by_url', lambda uow, urls: {'https://example.vn/house-1': feature})

    data = client.get('/api/v1/listings/search', params={'q': 'Tìm nhà tại Hà Nội', 'limit': 3}).json()

    with_parcel = [item for item in data['results'] if item.get('parcel')]
    assert [item['url'] for item in with_parcel] == ['https://example.vn/house-1']
    assert with_parcel[0]['parcel']['properties']['parcel_no'] == '607'
