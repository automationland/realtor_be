from app.infrastructure.search.listing_cards import inline_listing_cards
from app.infrastructure.search.tavily_listings import _price_band, _province_slug

PAGE = 'https://batdongsan.com.vn/ban-nha-rieng-lang-son'
MARKDOWN = (
    '# Mua Bán Nhà Riêng Lạng Sơn giá 3 - 5 tỷ\n\n'
    '[![Image 26: Ảnh đại diện](https://file4.batdongsan.com.vn/crop/232x186/2026/05/22/a_wm.jpg) 8 '
    '### Bán nhà căn góc tại phường Đông Kinh, TP. Lạng Sơn 2,63 tỷ·109 m²·24,13 tr/m² '
    'TP. Lạng Sơn (P. Đông Kinh mới) Đăng 2 tuần trước]'
    '(https://batdongsan.com.vn/ban-nha-rieng-phuong-dong-kinh/ban-can-goc-tp-lang-son-pr46548974 "Bán nhà")\n\n'
    '[![Image 34: Ảnh đại diện](https://file4.batdongsan.com.vn/crop/232x186/2026/11/05/b_wm.jpg) 4 '
    '![Image 35: expired-overlay](https://staticfile.batdongsan.com.vn/images/Product/expired_icon.svg) '
    '### Bán nhà Đồng Mỏ, Chi Lăng, Lạng Sơn 12,5 tỷ·942 m²·13,27 tr/m²·3·3 H. Chi Lăng (X. Chi Lăng mới) '
    'Đăng 05/11/2026](https://batdongsan.com.vn/ban-nha-rieng-duong-quoc-lo-1a-396/ban-ong-mo-pr46507089 "x")\n\n'
    '### [bán nhà Lạng Sơn dưới 5 tỷ](https://batdongsan.com.vn/ban-nha-rieng-lang-son/gia-tu-3-ty-den-5-ty)\n'
)


def test_inline_category_cards_keep_each_card_photo_price_and_place():
    cards = inline_listing_cards(MARKDOWN, PAGE)

    assert [card['url'][-10:] for card in cards] == ['pr46548974', 'pr46507089']
    first = cards[0]
    assert first['title'] == 'Bán nhà căn góc tại phường Đông Kinh, TP. Lạng Sơn'
    assert first['snippet'].startswith('Mua Bán Nhà Riêng Lạng Sơn. 2,63 tỷ·109 m²')
    assert 'TP. Lạng Sơn (P. Đông Kinh mới)' in first['snippet']
    # Own photo only, as the original rather than the crop; the expired badge is not a photo.
    assert first['images'] == ['https://file4.batdongsan.com.vn/2026/05/22/a_wm.jpg']
    assert cards[1]['images'] == ['https://file4.batdongsan.com.vn/2026/11/05/b_wm.jpg']


def test_inline_cards_are_read_only_from_batdongsan_pages():
    assert inline_listing_cards(MARKDOWN, 'https://example.com/ban-nha') == []


def test_province_slug_and_price_band():
    assert _province_slug('lạng sơn') == 'lang-son'
    assert _province_slug('Bình Tân, Hồ Chí Minh') == 'tp-hcm'
    assert _province_slug('tỉnh Đắk Lắk') == 'dak-lak'
    assert _price_band(4_000_000_000) == 'gia-tu-3-ty-den-5-ty'
    assert _price_band(500_000_000) == ''
    assert _price_band(None) == ''
