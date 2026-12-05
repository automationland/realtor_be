from app.domain.housing.listing_facts import extract_facts


def test_single_listing_with_price_area_bedrooms():
    f = extract_facts('Bán căn hộ 2PN Vinhomes Grand Park 69m2 giá 3,2 tỷ', 'Hướng Đông Nam, sổ hồng sẵn')
    assert f.price_vnd == 3_200_000_000
    assert f.area_m2 == 69
    assert f.bedrooms == 2
    assert f.kind == 'listing'
    assert f.directions == ['Đông Nam']


def test_price_with_tail_digits():
    assert extract_facts('Căn 1PN 45 m2 chỉ 2 tỷ 35').price_vnd == 2_350_000_000


def test_aggregate_page_is_not_a_listing():
    f = extract_facts('Mua Bán căn hộ chung cư Hồ Chí Minh giá 1 - 2 tỷ T12/2026', 'Hàng nghìn tin đăng 2PN 65m2')
    assert f.kind == 'page'


def test_missing_detail_is_page():
    assert extract_facts('Dự án Masteri Centre Point giá 3 tỷ').kind == 'page'


def test_rejects_implausible_prices():
    assert extract_facts('Căn hộ 2PN 70m2 giá 5 triệu/tháng').price_vnd is None


def test_low_rise_category():
    f = extract_facts('Bán biệt thự song lập 200 m2 giá 25 tỷ')
    assert f.category == 'low_rise'
    assert 'Song lập' in f.unit_types
    assert f.kind == 'listing'


def test_project_overview_pages_are_not_listings():
    assert extract_facts('Vinhomes Grand Park: Giá Bán Cập Nhật T12/2026', 'Căn 2PN 59m2 giá 3 tỷ 250').kind == 'page'
    assert extract_facts('Vinhomes Hạ Long - Bảng Giá Mua Bán nhà biệt thự', '266 m2 giá 6,2 tỷ').kind == 'page'


def test_implausible_price_per_m2_is_not_listing():
    assert extract_facts('Căn hộ Imperia The Parkland', 'Chỉ cần 260 tr sở hữu căn 59 m2').kind == 'page'
