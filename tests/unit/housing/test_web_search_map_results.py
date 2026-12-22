import asyncio
import json

from app.application.housing.web_search import (
    HousingWebSearch,
    _card_location_address,
    _contains_area,
    _criteria_match,
    _geocode_context,
    _listing_address,
    _listing_facts,
    _matches_property_type,
    _property_photo_urls,
    _requested_area,
    _requested_property_type,
    _search_constraints,
    _street_reference_query,
)
from app.infrastructure.geo.goong import _result_precision
from app.infrastructure.search.listing_page import _parse_page


class SearchProvider:
    def __init__(self, results):
        self.results = results

    async def search(self, query, *, limit):
        return self.results[:limit]


class DistrictGeocoder:
    async def geocode(self, query):
        if 'Phường 26' in query:
            # Simulate a bad geocoder hit in a different district.
            return {
                'lat': 10.79,
                'lon': 106.69,
                'precision': 'address',
                'display_name': 'Phường Tân Định, Quận 1, Thành phố Hồ Chí Minh',
            }
        if 'Bình Thạnh, Thành phố Hồ Chí Minh' in query:
            return {
                'lat': 10.812271,
                'lon': 106.7040393,
                'precision': 'approximate',
                'display_name': 'Quận Bình Thạnh, Thành phố Hồ Chí Minh, Việt Nam',
            }
        return None


class NoGeocoder:
    async def geocode(self, query):
        return None


class StreetGeocoder:
    async def geocode(self, query):
        if 'Nguyễn Xí' not in query:
            return None
        return {
            'lat': 10.813837,
            'lon': 106.7088875,
            'precision': 'address',
            'display_name': 'Nguyễn Xí, Bình Thạnh, Thành phố Hồ Chí Minh',
        }


class ExactAddressGeocoder:
    async def geocode(self, query):
        return {
            'lat': 10.813837,
            'lon': 106.7088875,
            'precision': 'address',
            'display_name': '12 Nguyễn Xí, Phường 26, Quận Bình Thạnh, Thành phố Hồ Chí Minh',
        }


class PropertyPageEnricher:
    async def enrich(self, listing):
        return {'images': listing.get('images', [])}


def test_explicit_hanoi_numbered_alley_address_survives_city_only_metadata():
    snippet = 'Số 2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội. Nhà 6 tầng, giá 12,5 tỷ.'
    assert _listing_address(snippet) == '2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội'

    class RecordingGeocoder:
        queries = []

        async def geocode(self, query):
            self.queries.append(query)
            return None  # No verified match must remain unpinned.

    geo = RecordingGeocoder()
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà Thụy Khuê Hà Nội',
                'url': 'https://example.vn/ban-nha-thuy-khue',
                'snippet': snippet,
                'address': 'Hà Nội',
                'images': ['https://cdn.example.vn/photos/house.jpg'],
            }
        ]
    )
    result = asyncio.run(HousingWebSearch(provider, geo).search('Tìm nhà tại Hà Nội', limit=3))
    listing = result['results'][0]
    assert listing['address'].startswith('2B/39/376 phố Thụy Khuê')
    assert geo.queries and '2B/39/376' in geo.queries[0]
    assert listing['coordinates'] is None


def test_explicit_house_and_alley_address_does_not_include_sales_description():
    text = 'Nhà riêng tại Số nhà 16, ngõ 69B/39 Hoàng Văn Thái, phường Phương Liệt, Hà Nội với diện tích 65m².'
    assert _listing_address(text) == '16 ngõ 69B/39 Hoàng Văn Thái, phường Phương Liệt, Hà Nội'


def test_street_reference_requires_named_street_and_city():
    assert _street_reference_query('2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội') == 'Thụy Khuê, Hà Nội'
    assert _street_reference_query('16 ngõ 69B/39 Hoàng Văn Thái, đường Hoàng Văn Thái, Hà Nội') == (
        'Hoàng Văn Thái, Hà Nội'
    )
    assert _street_reference_query('Hà Nội') is None
    assert _street_reference_query('Tây Hồ, Hà Nội') is None
    address = _listing_address('Địa chỉ: Đường Tây Mỗ, Phường Tây Mỗ, Tp. Hà Nội. Giá bán 6,7 tỷ.')
    assert _street_reference_query(address) == 'Tây Mỗ, Hà Nội'


def test_ten_candidates_keep_independent_photo_detail_and_location():
    sources = [
        {
            'title': f'Bán nhà Hà Nội số {index}',
            'url': f'https://example.vn/ban-nha-{index}',
            'address': f'{index + 1} Phố Huế, Hà Nội',
            'snippet': f'Chi tiết riêng căn {index}',
            'images': [f'https://cdn.example.vn/photos/{index}.jpg'],
            'coordinates': {
                'lat': 21 + index / 1000,
                'lon': 105.85,
                'precision': 'address',
                'display_name': f'{index + 1} Phố Huế, Hà Nội',
            },
        }
        for index in range(10)
    ]
    service = HousingWebSearch(SearchProvider(sources), NoGeocoder())
    result = asyncio.run(service.search('Tìm nhà tại Hà Nội', limit=10))
    assert len(result['results']) == 10
    assert result['results'][9]['images'] == ['https://cdn.example.vn/photos/9.jpg']
    assert result['results'][9]['snippet'] == 'Chi tiết riêng căn 9'
    assert result['results'][9]['coordinates']['lat'] == 21.009


def test_parent_discovery_never_relaxes_requested_ward_filter():
    class ParentDiscovery:
        queries = []

        async def search(self, query, *, limit):
            self.queries.append(query)
            if 'phường Phương Liệt' in query:
                return []
            return [
                {
                    'title': f'Bán nhà {ward}, Hà Nội',
                    'url': f'https://example.vn/ban-nha-{index}',
                    'address': f'12 Đường A, phường {ward}, Hà Nội',
                    'images': [f'https://cdn.example.vn/photos/{index}.jpg'],
                }
                for index, ward in enumerate(['Phương Liệt', 'Khương Trung'])
            ]

    provider = ParentDiscovery()
    response = asyncio.run(
        HousingWebSearch(provider, NoGeocoder()).search(
            'Tìm nhà tại phường Phương Liệt, Hà Nội',
            limit=3,
        )
    )
    assert provider.queries == ['Bán nhà riêng phường Phương Liệt, Hà Nội', 'Bán nhà riêng Hà Nội']
    assert len(response['results']) == 1
    assert response['results'][0]['address'] == '12 Đường A, phường Phương Liệt, Hà Nội'
    assert response['retrieval']['requested_area'] == 'phường Phương Liệt, Hà Nội'
    assert response['retrieval']['excluded_counts']['location_unconfirmed'] == 1
    assert len(response['retrieval']['attempted_queries']) == 2


def test_generic_find_house_does_not_include_pure_land_or_land_in_villa_zone():
    assert _requested_property_type('Tìm nhà tại huyện Đức Trọng, tỉnh Lâm Đồng') == 'house'
    assert not _matches_property_type({'title': 'Chính chủ bán đất vườn Đức Trọng'}, 'house')
    assert not _matches_property_type({'title': 'Bán đất khu biệt thự Đức Trọng'}, 'house')
    assert not _matches_property_type({'title': 'Bán lô biệt thự nghỉ dưỡng Đức Trọng'}, 'house')
    assert _matches_property_type({'title': 'Bán đất có nhà đẹp mặt tiền Nguyễn Thái Bình'}, 'house')


def test_street_reference_is_preserved_as_street_not_promoted_to_house():
    class StreetReference:
        async def geocode(self, query):
            return {
                'lat': 21.0482,
                'lon': 105.8085,
                'precision': 'street',
                'display_name': 'Đường Thụy Khuê, Tây Hồ, Hà Nội',
            }

    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà Thụy Khuê Hà Nội',
                'url': 'https://example.vn/ban-nha-thuy-khue',
                'snippet': 'Số 2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội. Giá 12,5 tỷ.',
                'images': ['https://cdn.example.vn/photos/house.jpg'],
            }
        ]
    )
    service = HousingWebSearch(provider, NoGeocoder(), street_geocoder=StreetReference())
    result = asyncio.run(service.search('Tìm nhà tại Hà Nội', limit=3))
    assert result['results'][0]['coordinates']['precision'] == 'street'


def test_govap_legacy_listing_uses_matching_photon_road_as_approximate_pin():
    class PhotonRoadGeocoder:
        async def geocode(self, query):
            assert query == 'Bùi Quang Là, Hồ Chí Minh'
            return {
                'lat': 10.8351503,
                'lon': 106.6394981,
                'precision': 'approximate',
                'display_name': 'Bùi Quang Là, An Hội Tây, Thành phố Hồ Chí Minh, Việt Nam',
            }

    snippet = (
        'Mua bán nhà đất tại Quận Gò Vấp. 6,5 tỷ · 60 m² · 5 phòng ngủ · '
        'Phường 12 (P. An Hội Tây mới). Đường Bùi Quang Là - P.AHT '
        '(P.12 Gò Vấp cũ) - HCM. Giáp Chợ Tân Sơn - Phường 15 Tân Bình.'
    )
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà siêu phẩm trệt 3 lầu 5pn tại Gò Vấp',
                'url': 'https://example.vn/ban-nha-bui-quang-la',
                'snippet': snippet,
                'images': ['https://cdn.example.vn/photos/house.jpg'],
            }
        ]
    )
    result = asyncio.run(
        HousingWebSearch(
            provider,
            NoGeocoder(),
            fallback_geocoder=PhotonRoadGeocoder(),
            street_geocoder=NoGeocoder(),
        ).search('Tìm nhà tại Thành phố Hồ Chí Minh, Quận Gò Vấp, 5 phòng ngủ', limit=3)
    )
    listing = result['results'][0]
    assert listing['address'] == 'Đường Bùi Quang Là, Phường 12, Quận Gò Vấp, Thành phố Hồ Chí Minh'
    assert listing['coordinates']['precision'] == 'street'
    assert listing['coordinates']['lat'] == 10.8351503


def test_street_adapter_rejects_similar_shop_and_district_centroid(monkeypatch):
    from app.infrastructure.geo.nominatim import NominatimStreetGeocoder

    rows = [
        {'category': 'shop', 'name': 'Đường Thụy Khuê', 'display_name': 'Thụy Khuê, Hà Nội'},
        {'category': 'boundary', 'name': 'Đường Thụy Khuê', 'display_name': 'Thụy Khuê, Hà Nội'},
        {'category': 'highway', 'name': 'Ngõ 69A Phố Hoàng Văn Thái', 'display_name': 'Hà Nội'},
    ]
    monkeypatch.setattr('app.infrastructure.geo.nominatim._nominatim_get', lambda params: rows)
    assert asyncio.run(NominatimStreetGeocoder().geocode('Thụy Khuê, Hà Nội')) is None


def test_budget_around_three_billion_rejects_five_point_one_billion():
    constraints = _search_constraints('Tìm nhà tại Bình Thạnh, giá khoảng 3 tỷ')

    assert _criteria_match(constraints, 3_000_000_000, 2, None) == 'matched'
    assert _criteria_match(constraints, 3_450_000_000, 2, None) == 'matched'
    assert _criteria_match(constraints, 5_100_000_000, 2, None) is None


def test_variable_budgets_support_millions_and_decimal_billions():
    cases = [
        ('Tìm nhà giá 850 triệu', 850_000_000),
        ('Ngân sách khoảng 1,5 tỷ', 1_500_000_000),
        ('Tìm căn hộ tầm 7.2 tỷ', 7_200_000_000),
        ('Mức giá 950tr', 950_000_000),
        ('Tìm nhà Bình Thạnh 7 tỷ', 7_000_000_000),
    ]
    for query, expected in cases:
        constraints = _search_constraints(query)
        assert constraints['price_target_vnd'] == expected
        assert _criteria_match(constraints, expected, None, None) == 'matched'
        assert _criteria_match(constraints, expected * 2, None, None) is None


def test_explicit_price_ceiling_and_range_are_respected():
    ceiling = _search_constraints('Tìm nhà dưới 5 tỷ')
    assert _criteria_match(ceiling, 4_999_000_000, None, None) == 'matched'
    assert _criteria_match(ceiling, 5_000_000_000, None, None) is None

    price_range = _search_constraints('Tìm căn hộ từ 2 tỷ đến 4,5 tỷ')
    assert price_range['price_min_vnd'] == 2_000_000_000
    assert price_range['price_max_vnd'] == 4_500_000_000
    assert _criteria_match(price_range, 3_000_000_000, None, None) == 'matched'
    assert _criteria_match(price_range, 1_900_000_000, None, None) is None
    assert _criteria_match(price_range, 4_600_000_000, None, None) is None

    generated_range = _search_constraints('giá khoảng 2 ty - 4,5 ty')
    assert generated_range['price_min_vnd'] == 2_000_000_000
    assert generated_range['price_max_vnd'] == 4_500_000_000
    assert generated_range['price_target_vnd'] is None


def test_latest_budget_overrides_a_range_from_the_original_search():
    constraints = _search_constraints(
        'Tìm tin tại Bình Thạnh, ngân sách khoảng 1,5 tỷ, yêu cầu ban đầu Tìm căn hộ Bình Thạnh từ 2 tỷ đến 4,5 tỷ'
    )
    assert constraints['price_target_vnd'] == 1_500_000_000
    assert constraints['price_min_vnd'] is None
    assert constraints['price_max_vnd'] is None
    assert _criteria_match(constraints, 1_500_000_000, None, None) == 'matched'
    assert _criteria_match(constraints, 3_000_000_000, None, None) is None


def test_price_per_sqm_is_not_used_as_total_listing_price():
    price_text, price_vnd, _, price_range = _listing_facts('Giá căn hộ 145–220 triệu/m²')
    assert price_text == '145–220 triệu/m²'
    assert price_vnd is None
    assert price_range is None
    budget = _search_constraints('Tìm nhà Bình Thạnh 7 tỷ')
    assert _criteria_match(budget, price_vnd, None, price_range) == 'unverified'


def test_total_price_is_kept_when_a_card_also_shows_price_per_sqm():
    _, price, _, _ = _listing_facts('Nhà 6,7 tỷ · 35 m² · 191,43 tr/m²')
    assert price == 6_700_000_000


def test_hanoi_district_and_city_need_not_be_adjacent_in_listing_address():
    assert _contains_area('Nhà Quận Hoàn Kiếm, thành phố Hà Nội', 'hoàn kiếm hà nội')
    assert not _contains_area('Nhà Quận Ba Đình, thành phố Hà Nội', 'hoàn kiếm hà nội')


def test_photo_listing_is_visible_without_fabricating_map_coordinates():
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà riêng Hoàn Kiếm, Hà Nội',
                'url': 'https://example.vn/house',
                'snippet': 'Nhà 50 m², giá 7 tỷ tại Hoàn Kiếm, Hà Nội',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/hoankiem.jpg'],
            }
        ]
    )
    result = asyncio.run(HousingWebSearch(provider, NoGeocoder()).search('Tìm nhà tại Hoàn Kiếm Hà Nội'))
    assert result['total_found'] == 1
    assert result['results'][0]['coordinates'] is None
    assert result['results'][0]['images'] == ['https://cdn.example.vn/photos/hoankiem.jpg']


def test_map_center_uses_verified_requested_area_when_house_pin_is_unavailable():
    class AreaGeocoder:
        async def geocode(self, query):
            if query == 'Hoàn Kiếm Hà Nội, Việt Nam':
                return {
                    'lat': 21.0285,
                    'lon': 105.8542,
                    'precision': 'approximate',
                    'display_name': 'Hoàn Kiếm, Hà Nội, Việt Nam',
                }
            return None

    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà riêng Hoàn Kiếm, Hà Nội',
                'url': 'https://example.vn/house',
                'snippet': 'Nhà 50 m², giá 7 tỷ tại Hoàn Kiếm, Hà Nội',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/hoankiem.jpg'],
            }
        ]
    )
    result = asyncio.run(HousingWebSearch(provider, AreaGeocoder()).search('Tìm nhà tại Hoàn Kiếm Hà Nội'))
    assert result['results'][0]['coordinates'] is None
    assert result['retrieval']['map_center'] == {
        'lat': 21.0285,
        'lon': 105.8542,
        'precision': 'approximate',
        'display_name': 'Hoàn Kiếm, Hà Nội, Việt Nam',
    }
    assert result['retrieval']['area_center'] == result['retrieval']['map_center']


def test_unlocated_results_keep_area_center_separate_from_a_located_house():
    class AreaGeocoder:
        async def geocode(self, query):
            if query == 'Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh, Việt Nam':
                return {
                    'lat': 10.81,
                    'lon': 106.70,
                    'precision': 'approximate',
                    'display_name': 'Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh',
                }
            return None

    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà riêng 12 Nguyễn Xí, Bình Thạnh',
                'url': 'https://example.vn/located',
                'snippet': 'Số 12 Nguyễn Xí, Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh. Bán nhà 3 tầng.',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/located.jpg'],
                'coordinates': {
                    'lat': 10.8138,
                    'lon': 106.7088,
                    'precision': 'address',
                    'display_name': 'Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh',
                },
            },
            {
                'title': 'Bán nhà riêng Phường 26, Quận Bình Thạnh',
                'url': 'https://example.vn/unlocated',
                'snippet': 'Bán nhà riêng tại Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh.',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/unlocated.jpg'],
            },
        ]
    )
    result = asyncio.run(
        HousingWebSearch(provider, AreaGeocoder()).search(
            'Tìm nhà tại Phường 26, Quận Bình Thạnh, TP Hồ Chí Minh', limit=2
        )
    )
    assert len(result['results']) == 2
    assert result['results'][0]['coordinates']['precision'] == 'address'
    assert result['results'][1]['coordinates'] is None
    assert result['retrieval']['map_center']['precision'] == 'address'
    assert result['retrieval']['area_center']['precision'] == 'approximate'


def test_wrong_district_is_not_backfilled_to_make_results_nonempty():
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà riêng Ba Đình, Hà Nội',
                'url': 'https://example.vn/house',
                'snippet': 'Nhà Ba Đình, Hà Nội',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/badinh.jpg'],
            }
        ]
    )
    result = asyncio.run(HousingWebSearch(provider, NoGeocoder()).search('Tìm nhà tại Hoàn Kiếm Hà Nội'))
    assert result['results'] == []


def test_discovered_child_listing_does_not_inherit_category_price_or_bedrooms():
    class ChildEnricher:
        async def enrich(self, listing):
            return {
                'url': 'https://example.vn/individual-house',
                'title': 'Bán nhà riêng Hoàn Kiếm, Hà Nội',
                'snippet': 'Nhà tại Hoàn Kiếm, Hà Nội. Liên hệ để biết giá.',
                'images': ['https://cdn.example.vn/house.jpg'],
            }

    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà riêng Hoàn Kiếm, Hà Nội',
                'url': 'https://example.vn/category',
                'snippet': 'Danh mục có nhà giá 3 tỷ, 2 phòng ngủ',
                'price_vnd': 3_000_000_000,
                'bedrooms': 2,
                'source_domain': 'example.vn',
            }
        ]
    )
    use_case = HousingWebSearch(provider, NoGeocoder(), ChildEnricher())
    result = asyncio.run(use_case.search('Tìm nhà tại Hoàn Kiếm Hà Nội, giá 3 tỷ, 2 phòng ngủ'))
    assert result['results'] == []


def test_extracts_old_phuong_shorthand_and_strips_month_suffix():
    assert (
        _listing_address('Mua bán Nhà riêng tại Phường 14, Quận Bình Thạnh, TP Hồ Chí Minh (05/2026)')
        == 'Phường 14, Quận Bình Thạnh, TP Hồ Chí Minh'
    )
    assert (
        _listing_address('Bán nhà HƠN 3 TỶ, Xô Viết Nghệ Tĩnh P26 Bình Thạnh, 20m2 3 Tầng còn mới')
        == 'Xô Viết Nghệ Tĩnh, Phường 26, Quận Bình Thạnh, Thành phố Hồ Chí Minh'
    )
    assert (
        _listing_address('Đường Nguyễn Xí, Phường 26, Quận Bình Thạnh, TP. Hồ Chí Minh Mã tin: 1537376 Hợp tác chia')
        == 'Đường Nguyễn Xí, Phường 26, Quận Bình Thạnh, TP. Hồ Chí Minh'
    )
    assert (
        _listing_address('Bán nhà giá 3 tỷ tại 12 Nguyễn Xí, Phường 26, Quận Bình Thạnh, TP. Hồ Chí Minh')
        == '12 Nguyễn Xí, Phường 26, Quận Bình Thạnh, TP. Hồ Chí Minh'
    )
    catalog_text = (
        'Mua bán nhà đất tại Quận Gò Vấp. Phường 12 (P. An Hội Tây mới). '
        'Đường Bùi Quang Là - P.AHT (P.12 Gò Vấp cũ) - HCM. Giáp Chợ Tân Sơn, Phường 15 Tân Bình.'
    )
    assert _listing_address(catalog_text) == ('Đường Bùi Quang Là, Phường 12, Quận Gò Vấp, Thành phố Hồ Chí Minh')


def test_hcm_district_geocoding_adds_city_context():
    assert _geocode_context('Bình Thạnh', 'Tìm nhà tại Bình Thạnh, giá khoảng 3 tỷ') == (
        'Bình Thạnh, Thành phố Hồ Chí Minh'
    )


def test_area_is_detected_when_district_is_written_without_preposition():
    assert _requested_area('Tìm nhà Bình Thạnh giá 3 tỷ') == 'Bình Thạnh'
    assert _requested_area('Tìm căn hộ Quận 7 ngân sách 3 tỷ') == 'Quận 7'
    assert _requested_area('Tìm nhà tại thành phố Hồ Chí Minh, quận Gò Vấp, 5 phòng ngủ') == (
        'thành phố Hồ Chí Minh, quận Gò Vấp'
    )


def test_inexact_address_is_omitted_instead_of_pinning_district_centroid():
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà giá 3 tỷ, Xô Viết Nghệ Tĩnh P26 Bình Thạnh',
                'url': 'https://example.vn/ban-nha',
                'snippet': 'Nhà 20m2, 3 tầng, 2 phòng ngủ, Bình Thạnh',
                'source_domain': 'example.vn',
            }
        ]
    )
    use_case = HousingWebSearch(provider, DistrictGeocoder())
    result = asyncio.run(use_case.search('Tìm nhà tại Bình Thạnh, Việt Nam, giá khoảng 3 tỷ', limit=3))

    assert result['results'] == []


def test_street_without_house_number_is_not_placed_on_map():
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà giá 3 tỷ tại Đường Nguyễn Xí, Phường 26, Quận Bình Thạnh',
                'url': 'https://example.vn/ban-nha-nguyen-xi',
                'snippet': 'Nhà 20m2, 2 phòng ngủ tại Bình Thạnh',
                'source_domain': 'example.vn',
            }
        ]
    )
    use_case = HousingWebSearch(provider, NoGeocoder(), fallback_geocoder=StreetGeocoder())
    result = asyncio.run(use_case.search('Tìm nhà tại Bình Thạnh, Việt Nam, giá khoảng 3 tỷ', limit=3))

    assert result['results'] == []


def test_missing_photos_are_omitted_and_exact_listing_can_be_pinned():
    provider = SearchProvider(
        [
            {
                'title': 'Bán nhà 3 tỷ ở Bình Thạnh',
                'url': 'https://example.vn/tin-thieu-vi-tri-1',
                'snippet': 'Nhà ở Bình Thạnh, giá 3 tỷ',
                'source_domain': 'example.vn',
            },
            {
                'title': 'Bán nhà 3 tỷ ở Bình Thạnh',
                'url': 'https://example.vn/tin-thieu-vi-tri-2',
                'snippet': 'Nhà ở Bình Thạnh, giá 3 tỷ',
                'source_domain': 'example.vn',
            },
            {
                'title': 'Bán nhà 3 tỷ ở Bình Thạnh',
                'url': 'https://example.vn/tin-thieu-vi-tri-3',
                'snippet': 'Nhà ở Bình Thạnh, giá 3 tỷ',
                'source_domain': 'example.vn',
            },
            {
                'title': 'Bán nhà 3 tỷ tại 12 Nguyễn Xí, Phường 26, Quận Bình Thạnh',
                'url': 'https://example.vn/ban-nha-nguyen-xi',
                'address': '12 Nguyễn Xí, Phường 26, Quận Bình Thạnh, Thành phố Hồ Chí Minh',
                'snippet': 'Nhà 20m2, 2 phòng ngủ tại Bình Thạnh',
                'source_domain': 'example.vn',
                'images': ['https://cdn.example.vn/photos/12-nguyen-xi.jpg'],
            },
        ]
    )
    use_case = HousingWebSearch(provider, ExactAddressGeocoder(), PropertyPageEnricher())
    result = asyncio.run(use_case.search('Tìm nhà tại Bình Thạnh, giá 3 tỷ', limit=3))

    assert result['total_found'] == 1
    listing = result['results'][0]
    assert listing['coordinates']['precision'] == 'address'
    assert listing['address'].startswith('12 Nguyễn Xí')
    assert listing['images'] == ['https://cdn.example.vn/photos/12-nguyen-xi.jpg']


def test_property_photo_filter_discards_placeholders_and_non_photo_urls():
    photos = _property_photo_urls(
        [
            'https://cdn.example.vn/logo.jpg',
            'https://cdn.example.vn/no-image.png',
            'https://cdn.example.vn/listing/house.webp',
            'http://cdn.example.vn/listing/house.jpg',
            'https://cdn.example.vn/listing/house',
        ]
    )

    assert photos == ['https://cdn.example.vn/listing/house.webp']


def test_goong_precision_uses_geocoding_result_type():
    assert _result_precision({'types': ['house_number']}) == 'address'
    assert _result_precision({'types': ['building']}) == 'address'
    assert _result_precision({'types': ['route']}) == 'approximate'
    assert _result_precision({'types': []}) == 'approximate'


def test_listing_page_does_not_use_company_office_as_house_location_or_photo():
    metadata = [
        {
            '@type': 'Organization',
            'address': {'streetAddress': '100 Đường Văn Phòng'},
            'geo': {'latitude': 10.7, 'longitude': 106.6},
            'image': 'https://cdn.example.vn/assets/logo.jpg',
        },
        {
            '@type': 'House',
            'name': 'Nhà bán',
            'address': {
                'streetAddress': '12 Nguyễn Xí',
                'addressLocality': 'Bình Thạnh',
                'addressRegion': 'TP. Hồ Chí Minh',
            },
            'geo': {'latitude': 10.8138, 'longitude': 106.7088},
            'image': 'https://cdn.example.vn/listings/house.jpg',
        },
    ]
    html = '<script type="application/ld+json">' + json.dumps(metadata, ensure_ascii=False) + '</script>'

    details = _parse_page(html, 'https://example.vn/ban-nha', 'Tin nhà')

    assert details['address'].startswith('12 Nguyễn Xí')
    assert details['coordinates']['lat'] == 10.8138
    assert details['images'] == ['https://cdn.example.vn/listings/house.jpg']


def test_budget_around_four_billion_rejects_far_cheaper_listing():
    constraints = _search_constraints('Nhà Đà Nẵng tầm 4 tỷ')

    assert _criteria_match(constraints, 3_050_000_000, None, None) == 'matched'
    assert _criteria_match(constraints, 2_000_000_000, None, None) is None


def test_catalog_card_district_and_title_street_make_a_street_reference():
    snippet = 'Mua Bán Nhà Riêng Đà Nẵng. 4 4,5 tỷ · 60 m² · 2 Q. Hải Châu (P. Hòa Cường mới) Đăng hôm qua'

    address = _card_location_address('Bán nhà kiệt Hoàng Diệu, 60m², giá 4,5 tỷ', snippet)

    assert address == 'Đường Hoàng Diệu, Phường Hòa Cường, Quận Hải Châu'
    assert _street_reference_query(f'{address}, Đà Nẵng') == 'Hoàng Diệu, Đà Nẵng'
    # An alley number is not a street name, and a card without a district gives nothing.
    assert _card_location_address('Bán nhà số 18C, ngõ 23, Thượng Phúc', 'H. Thanh Trì (X. Đại Thanh mới) Đăng') is None
    assert _card_location_address('Bán nhà mặt tiền đường 3/2', 'Q. Ninh Kiều (P. Tân An mới) Đăng') == (
        'Đường 3/2, Phường Tân An, Quận Ninh Kiều'
    )
    assert _card_location_address('Nhà đẹp giá tốt', 'Q. Hải Châu') is None
