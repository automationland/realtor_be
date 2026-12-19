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


def listing(id, *, address='Đường Trần Phú, Đà Nẵng', title='Bán nhà riêng tại Đà Nẵng'):
    return {
        'id': id,
        'title': title,
        'url': f'https://example.vn/house-{id}',
        'domain': 'example.vn',
        'snippet': 'Nhà bán tại Đà Nẵng',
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


def test_saved_fallback_returns_at_most_two_random_candidates_from_requested_area():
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

    assert len(results) == 2
    assert all('Đà Nẵng' in item['location_evidence']['evidence_text'] for item in results)
    assert repo.limit == 250
    assert 'Đà Nẵng' in repo.terms
    assert 'Da Nang' in repo.terms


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
