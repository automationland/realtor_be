import pytest

from app.domain.services.query_parser import parse_query

PROJECTS = [
    (1, 'Vinhomes Grand Park'),
    (2, 'Vinhomes Grand Park_Shop'),
    (3, 'Vinhomes Sài Gòn Park'),
    (4, 'Masteri Centre Point'),
    (5, 'Sora Bay Hạ Long'),
    (6, 'Lumière Midtown'),
    (7, 'The Global City'),
]


def test_example_full_sentence():
    pq = parse_query('vinhomes grand park 2PN hướng Đông Nam dưới 4 tỷ', PROJECTS)
    assert pq.project_ids == [1, 2]
    assert pq.bedrooms == 2
    assert pq.directions == ['Đông Nam']
    assert pq.price_max == 4_000_000_000 and pq.price_min is None
    assert pq.category == 'apartment'


def test_chung_cu_tam_duoi_4_ty():
    pq = parse_query('chung cư tầm dưới 4 tỷ', PROJECTS)
    assert pq.category == 'apartment'
    assert pq.price_max == 4_000_000_000
    assert '2PN' in pq.unit_types and 'Liền kề' not in pq.unit_types
    assert pq.project_ids == []


@pytest.mark.parametrize(
    'q,lo,hi',
    [
        ('can ho tu 3 den 5 ty', 3_000_000_000, 5_000_000_000),
        ('3-5 tỷ', 3_000_000_000, 5_000_000_000),
        ('trên 10 tỷ', 10_000_000_000, None),
        ('khoảng 4 tỷ', 3_400_000_000, 4_600_000_000),
        ('dưới 800 triệu', None, 800_000_000),
        ('dưới 4,5 tỷ', None, 4_500_000_000),
        ('dưới 4 tỷ 5', None, 4_500_000_000),
        ('800tr đến 2 tỷ', 800_000_000, 2_000_000_000),
    ],
)
def test_prices(q, lo, hi):
    pq = parse_query(q)
    assert pq.price_min == lo
    assert pq.price_max == hi


def test_area_and_types():
    pq = parse_query('biệt thự trên 200m2 hướng tây bắc')
    assert pq.category == 'low_rise'
    assert set(pq.unit_types) == {'Đơn lập', 'Song lập'}
    assert pq.area_min == 200
    assert pq.directions == ['Tây Bắc']


def test_area_range_not_confused_with_price():
    pq = parse_query('2 phòng ngủ 60-75 m2 dưới 3 tỷ')
    assert pq.bedrooms == 2
    assert (pq.area_min, pq.area_max) == (60, 75)
    assert pq.price_max == 3_000_000_000


def test_location_and_project_share_words():
    pq = parse_query('sora bay hạ long studio', PROJECTS)
    assert pq.project_ids == [5]
    assert pq.unit_types == ['Studio']


def test_location_only():
    pq = parse_query('căn hộ quận 9 dưới 3 tỷ', PROJECTS)
    assert pq.location_text == 'quận 9'
    assert pq.project_ids == []


def test_single_distinct_word_project():
    pq = parse_query('masteri 1pn', PROJECTS)
    assert pq.project_ids == [4]
    assert pq.bedrooms == 1


def test_generic_words_do_not_match_projects():
    pq = parse_query('nhà phố park', PROJECTS)
    assert pq.project_ids == []
    assert pq.category == 'low_rise'


def test_sai_gon_project_synonym():
    pq = parse_query('vinhomes saigon park', PROJECTS)
    assert pq.project_ids == [3]


def test_direction_needs_keyword():
    pq = parse_query('nam từ liêm chung cư')
    assert pq.directions == []


def test_location_display_keeps_accents():
    assert parse_query('biệt thự hạ long').location_text == 'Hạ Long'
