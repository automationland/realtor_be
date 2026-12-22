from app.application.housing.saved_listings import SavedListingFallback


class FakeWebListings:
    def __init__(self, rows):
        self.rows = rows
        self.terms = None
        self.limit = None

    def random_candidates_for_area(self, terms, limit):
        self.terms = terms
        self.limit = limit
        return self.rows


class FakeUow:
    def __init__(self, repo):
        self.web_listings = repo

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass


def listing(id, *, address='Đường Trần Phú, Đà Nẵng', title='Bán nhà riêng tại Đà Nẵng', snippet=None):
    return {
        'id': id,
        'title': title,
        'url': f'https://example.vn/house-{id}',
        'domain': 'example.vn',
        'snippet': snippet or f'{title}, {address}',
        'image_urls': [f'https://cdn.example.vn/house-{id}.jpg'],
        'price_vnd': 2_000_000_000,
        'price_text': '2 tỷ',
        'area_m2': 50,
        'bedrooms': 2,
        'category': 'house',
        'address': address,
        'location': None,
        'fetched_at': None,
    }


def test_saved_fallback_returns_area_matches_up_to_limit():
    repo = FakeWebListings(
        [
            listing(1),
            listing(2),
            listing(3),
            listing(4, address='12 Nguyễn Trãi, Hà Nội', title='Bán nhà riêng tại Hà Nội'),
        ]
    )
    fallback = SavedListingFallback(lambda: FakeUow(repo))

    results = fallback.for_area('Đà Nẵng', 'Tìm vài căn ở Đà Nẵng', limit=10)

    assert len(results) == 3
    assert all('Đà Nẵng' in item['location_evidence']['evidence_text'] for item in results)
    assert [item['search_rank'] for item in results] == [1, 2, 3]
    assert repo.limit == 250
    assert 'Đà Nẵng' in repo.terms
    assert 'Da Nang' in repo.terms
    assert len(fallback.for_area('Đà Nẵng', 'Tìm vài căn ở Đà Nẵng', limit=2)) == 2


def test_saved_fallback_skips_excluded_urls_and_ranks_pinned_then_newest():
    from datetime import UTC, datetime

    old, new, pinned = listing(1), listing(2), listing(3, address='12 Trần Phú, Hải Châu, Đà Nẵng')
    old['fetched_at'] = datetime(2026, 12, 1, tzinfo=UTC)
    new['fetched_at'] = datetime(2026, 12, 10, tzinfo=UTC)
    pinned['fetched_at'] = datetime(2026, 11, 1, tzinfo=UTC)
    pinned['location'] = {'lat': 16.07, 'lng': 108.22, 'source': 'geocode'}
    skipped = listing(4)
    fallback = SavedListingFallback(lambda: FakeUow(FakeWebListings([old, new, pinned, skipped])))

    results = fallback.for_area('Đà Nẵng', 'Tìm nhà ở Đà Nẵng', limit=10, exclude_urls={skipped['url']})

    assert [item['id'] for item in results] == ['saved-3', 'saved-2', 'saved-1']
    assert results[0]['coordinates']['precision'] == 'address'


def test_saved_fallback_does_not_return_other_city_or_unmatched_budget():
    expensive = listing(5)
    expensive['price_vnd'] = 2_000_000_000
    repo = FakeWebListings(
        [
            listing(4, address='12 Nguyễn Trãi, Hà Nội', title='Bán nhà riêng tại Hà Nội'),
            expensive,
        ]
    )
    fallback = SavedListingFallback(lambda: FakeUow(repo))

    results = fallback.for_area('Đà Nẵng', 'Tìm nhà ở Đà Nẵng, dưới 1 tỷ')

    assert results == []


def test_saved_fallback_keeps_geocoded_street_as_street_level_pin():
    street = listing(1, address='Đường Hoàng Diệu, Phường Hòa Cường, Quận Hải Châu, Đà Nẵng')
    street['location'] = {'lat': 16.0632, 'lng': 108.218, 'source': 'geocode'}
    house = listing(2, address='12 Trần Phú, Hải Châu, Đà Nẵng')
    house['location'] = {'lat': 16.07, 'lng': 108.22, 'source': 'geocode'}
    guessed = listing(3)
    guessed['location'] = {'lat': 16.16, 'lng': 108.13, 'source': 'project'}
    fallback = SavedListingFallback(lambda: FakeUow(FakeWebListings([street, house, guessed])))

    results = {item['id']: item for item in fallback.for_area('Đà Nẵng', 'Nhà Đà Nẵng', limit=3)}

    assert results['saved-1']['coordinates']['precision'] == 'street'
    assert results['saved-2']['coordinates']['precision'] == 'address'
    assert results['saved-3']['coordinates'] is None
