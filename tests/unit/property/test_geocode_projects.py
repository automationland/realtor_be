import pytest

from app.application.property.geocode_projects import clean_name, geocode_projects


@pytest.mark.parametrize(
    'raw,clean',
    [
        ('Charmora City_Tt', 'Charmora City'),
        ('Vinhomes Grand Park_Shop', 'Vinhomes Grand Park'),
        ('Blanca City Thấp Tầng', 'Blanca City'),
        ('Sun Urban City Tt', 'Sun Urban City'),
        ('Masteri Centre Point', 'Masteri Centre Point'),
    ],
)
def test_clean_name(raw, clean):
    assert clean_name(raw) == clean


class FakeListings:
    def __init__(self):
        self.saved = []

    def projects_without_location(self):
        return [(1, 'Alpha_Tt'), (2, 'Beta')]

    def set_location(self, pid, lat, lng, source):
        self.saved.append((pid, lat, lng, source))


class FakeUow:
    def __init__(self, listings):
        self.listings = listings

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def commit(self):
        pass


class FakeGeo:
    async def geocode(self, q):
        return {'lat': 10.0, 'lon': 106.0, 'display_name': q} if q == 'Alpha' else None


async def _run(listings):
    return await geocode_projects(lambda: FakeUow(listings), FakeGeo(), 'test')


def test_geocode_saves_hits_and_reports_misses():
    import asyncio

    listings = FakeListings()
    report = asyncio.run(_run(listings))
    assert listings.saved == [(1, 10.0, 106.0, 'test')]
    assert report['found'] == 1 and report['missed'] == ['Beta']
