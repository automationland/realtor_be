import asyncio

from app.application.property.project_addresses import _queries, locate, research
from app.domain.entities import WebHit

HIT = WebHit(title='Dự án X', url='https://example.com/x', snippet='Dự án X tại Phường An Phú, TP Thủ Đức', domain='x')


class Search:
    def __init__(self, hits=(HIT,)):
        self.hits, self.queries = list(hits), []

    def search(self, query, max_results):
        self.queries.append(query)
        return self.hits


class Geo:
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    async def geocode(self, query):
        self.asked.append(query)
        return self.answers.get(query)


ADDRESS = {
    'address': '12 Đường Song Hành, Phường An Phú, TP Thủ Đức, TP Hồ Chí Minh',
    'ward': 'Phường An Phú',
    'district': 'TP Thủ Đức',
    'province': 'TP Hồ Chí Minh',
    'confidence': 0.9,
}


def test_queries_go_from_full_address_to_named_places_to_ward_to_district():
    q = _queries(ADDRESS)
    # "12 Đường Song Hành" carries a house number, so it is not tried as a named place
    assert [level for level, *_ in q] == ['address', 'ward', 'district']
    assert q[1][2] == 'an phu'
    estate = _queries(
        {
            'address': 'Vinhomes Ocean Park 3, xã Nghĩa Trụ, huyện Văn Giang',
            'ward': 'xã Nghĩa Trụ',
            'district': 'huyện Văn Giang',
            'province': 'Hưng Yên',
        }
    )
    assert ('place', 'Vinhomes Ocean Park 3, Hưng Yên', 'vinhomes ocean park 3') in estate
    assert _queries({'province': 'Hà Nội'}) == []


def test_pin_comes_from_the_most_precise_part_that_geocodes_and_names_the_right_ward():
    geo = Geo(
        {
            # a house in the next ward: rejected
            ADDRESS['address']: {'lat': 10.80, 'lon': 106.73, 'display_name': '21 Võ Trường Toản, Phường Thảo Điền'},
            'Phường An Phú, TP Thủ Đức, TP Hồ Chí Minh': {
                'lat': 10.8,
                'lon': 106.75,
                'display_name': 'Phường An Phú, Thành phố Hồ Chí Minh',
            },
        }
    )
    r = asyncio.run(locate(1, 'Dự án X_Tt', Search(), lambda name, hits: ADDRESS, [geo]))
    assert r.level == 'ward' and r.location['lat'] == 10.8
    assert geo.asked[0] == ADDRESS['address']
    assert r.notes[0].startswith('rejected address match')


def test_unsure_or_missing_addresses_are_never_geocoded():
    geo = Geo({})
    low = asyncio.run(locate(1, 'X', Search(), lambda *_: {**ADDRESS, 'confidence': 0.3}, [geo]))
    none = asyncio.run(locate(1, 'X', Search(hits=[]), lambda *_: ADDRESS, [geo]))
    assert low.location is None and none.location is None and geo.asked == []
    assert none.notes == ['no web results']


class Listings:
    def __init__(self):
        self.addresses, self.locations = {}, {}

    def projects_without_location(self):
        return [(5, 'Dự án X'), (6, 'Dự án Y')]

    def set_project_address(self, pid, **kw):
        self.addresses[pid] = kw

    def set_location(self, pid, lat, lng, source):
        self.locations[pid] = (lat, lng, source)


class Uow:
    def __init__(self, listings):
        self.listings = listings

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def commit(self):
        pass


def test_dry_run_saves_nothing_and_apply_saves_address_and_pin():
    listings = Listings()
    geo = Geo(
        {ADDRESS['address']: {'lat': 10.8, 'lon': 106.75, 'display_name': 'Song Hành, An Phú, Thành phố Hồ Chí Minh'}}
    )
    read = lambda name, hits: ADDRESS if name == 'Dự án X' else None  # noqa: E731
    dry = asyncio.run(research(lambda: Uow(listings), Search(), read, [geo]))
    assert dry['located'] == 1 and listings.locations == {}
    asyncio.run(research(lambda: Uow(listings), Search(), read, [geo], apply=True))
    assert listings.locations == {5: (10.8, 106.75, 'web_address:address')}
    assert listings.addresses[5]['ward'] == 'Phường An Phú'


def test_same_street_name_in_another_province_is_rejected():
    address = {
        'address': 'đường Trần Hưng Đạo, thị trấn An Thới, huyện Phú Quốc, tỉnh Kiên Giang',
        'ward': 'thị trấn An Thới',
        'district': 'huyện Phú Quốc',
        'province': 'tỉnh Kiên Giang',
        'confidence': 0.9,
    }
    wrong = {'lat': 22.8, 'lon': 104.98, 'display_name': 'Đường Trần Hưng Đạo, Hà Giang 1, Hà Giang, Tuyên Quang'}
    right = {'lat': 10.02, 'lon': 104.01, 'display_name': 'Thị trấn An Thới, Phú Quốc, Tỉnh An Giang'}
    geo = Geo({q: wrong for q in ('đường Trần Hưng Đạo, thị trấn An Thới, tỉnh Kiên Giang', address['address'])})
    geo.answers['thị trấn An Thới, huyện Phú Quốc, tỉnh Kiên Giang'] = right
    r = asyncio.run(locate(1, 'Meyhomes', Search(), None, [geo], known=address))
    assert r.level == 'ward' and r.location is right  # An Giang counts: Kiên Giang merged into it in 2025
