from app.domain.housing.query_parser import parse_query
from app.domain.housing.regions import region_of


def test_hcm_aliases_map_to_new_hcm():
    for q in ('căn hộ hcm', 'căn hộ sài gòn', 'căn hộ bình dương', 'căn hộ quận 9', 'căn hộ thủ đức'):
        assert region_of(parse_query(q).location_text)[0] == 'TP.HCM'


def test_ha_long_maps_to_quang_ninh():
    assert region_of(parse_query('biệt thự hạ long').location_text)[0] == 'Quảng Ninh'


def test_unknown_location():
    assert region_of(None) is None
