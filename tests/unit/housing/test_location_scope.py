import pytest

from app.domain.housing.location import (
    area_matches,
    extract_requested_area,
    listing_location_evidence,
    location_parts,
)


@pytest.mark.parametrize(
    'area',
    [
        'Hà Nội',
        'Đà Nẵng',
        'tỉnh Đồng Nai',
        'tỉnh Lâm Đồng',
        'tỉnh Quảng Ninh',
        'quận Hoàn Kiếm, Hà Nội',
        'quận Hải Châu, Đà Nẵng',
        'huyện Đức Trọng, tỉnh Lâm Đồng',
        'phường Phương Liệt, Hà Nội',
        'phường Hòa Xuân, Đà Nẵng',
        'xã Long Đức, tỉnh Đồng Nai',
        'xã Hiệp An, tỉnh Lâm Đồng',
        'thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng',
    ],
)
def test_keeps_full_hierarchy_and_excludes_budget(area):
    assert extract_requested_area(f'Tìm nhà tại {area}, Việt Nam, giá dưới 3 tỷ') == area


@pytest.mark.parametrize(
    ('area', 'address'),
    [
        ('tỉnh Đồng Nai', 'Long Thành, Đồng Nai'),
        ('xã Long Đức, tỉnh Đồng Nai', '12 Đường A, X. Long Đức, H. Long Thành, Đồng Nai'),
        ('phường Phương Liệt, Hà Nội', '16 Hoàng Văn Thái, Phương Liệt, Hà Nội'),
        ('quận 1, TP.HCM', '12 Đường A, Q1, Hồ Chí Minh'),
        ('thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng', 'Liên Nghĩa, Đức Trọng, Lâm Đồng'),
    ],
)
def test_matches_each_location_component_and_common_abbreviations(area, address):
    assert area_matches(address, area)


@pytest.mark.parametrize(
    ('area', 'address'),
    [
        ('xã Long Đức, tỉnh Đồng Nai', 'Long Đức, Trà Vinh'),
        ('phường Phương Liệt, Hà Nội', 'Phương Liệt, Đà Nẵng'),
        ('quận 1, TP.HCM', 'Quận 12, Hồ Chí Minh'),
        ('phường 1, TP.HCM', 'Nhà 1 phòng ngủ tại Hồ Chí Minh'),
    ],
)
def test_same_name_elsewhere_and_numeric_false_matches_are_rejected(area, address):
    assert not area_matches(address, area)


def test_location_evidence_never_borrows_nearby_area_or_overrides_conflicting_address():
    assert (
        listing_location_evidence(
            'phường Phương Liệt, Hà Nội',
            '12 Đường A, phường Khương Trung, Hà Nội',
            'Bán nhà gần phường Phương Liệt, Hà Nội',
            '',
            'https://example.vn/house',
        )
        is None
    )
    assert (
        listing_location_evidence(
            'quận 1, TP.HCM',
            '',
            'Bán nhà quận 9, gần quận 1, TP.HCM',
            '',
            'https://example.vn/house',
        )
        is None
    )


def test_evidence_keeps_quote_and_url_from_the_matched_listing():
    address = '12 Đường A, xã Long Đức, Đồng Nai'
    evidence = listing_location_evidence(
        'xã Long Đức, tỉnh Đồng Nai',
        address,
        'Bán nhà',
        '',
        'https://example.vn/own-listing',
    )
    assert evidence['source_field'] == 'address'
    assert evidence['evidence_text'] == address
    assert evidence['source_url'] == 'https://example.vn/own-listing'
    assert evidence['matched_parts'] == location_parts('xã Long Đức, tỉnh Đồng Nai')


def test_listing_location_evidence_accepts_parent_city_before_requested_district():
    evidence = listing_location_evidence(
        'thành phố Hồ Chí Minh, quận Gò Vấp',
        'Đường Bùi Quang Là, Phường 12, Quận Gò Vấp, Thành phố Hồ Chí Minh',
        'Bán nhà riêng',
        '',
        'https://example.vn/house',
    )
    assert evidence and evidence['source_field'] == 'address'


def test_administrative_prefix_never_eats_words_in_proper_place_name():
    assert location_parts('phường Phương Liệt, Hà Nội') == ['phuong liet', 'ha noi']
    assert location_parts('Phương Liệt, Hà Nội') == ['phuong liet', 'ha noi']
    assert location_parts('phường Quan Hoa, Hà Nội') == ['quan hoa', 'ha noi']
    assert location_parts('Quan Hoa, Hà Nội') == ['quan hoa', 'ha noi']
    assert not area_matches('phường Thịnh Liệt, Hà Nội', 'phường Phương Liệt, Hà Nội')
    assert (
        listing_location_evidence(
            'phường Phương Liệt, Hà Nội',
            '12 Đường A, phường Thịnh Liệt, Hà Nội',
            'Bán nhà Phương Liệt, Hà Nội',
            '',
            'https://example.vn/house',
        )
        is None
    )


def test_ward_only_address_can_use_district_explicitly_named_in_same_listing_title():
    evidence = listing_location_evidence(
        'quận Hoàn Kiếm, Hà Nội',
        '12 Đường A, phường Cửa Nam, Hà Nội',
        'Bán nhà riêng quận Hoàn Kiếm, Hà Nội',
        '',
        'https://example.vn/house',
    )
    assert evidence and evidence['source_field'] == 'title'
    assert listing_location_evidence(
        'phường Phương Liệt Hà Nội',
        '16 Hoàng Văn Thái, phường Phương Liệt, Hà Nội',
        'Bán nhà Phương Liệt, Hà Nội',
        '',
        'https://example.vn/house',
    )
