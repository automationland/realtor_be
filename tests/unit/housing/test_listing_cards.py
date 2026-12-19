from app.infrastructure.search.listing_cards import is_listing_url, listing_cards, original_photo


def test_card_photos_are_bound_to_their_own_listing_and_avatars_are_omitted():
    markdown = """# Mua bán nhà riêng Hà Nội
[6,7 tỷ · 35 m² · Tây Mỗ, Hà Nội](https://batdongsan.com.vn/ban-nha/house-pr12345678)
### Bán nhà Tây Mỗ
![Ảnh đại diện](https://file4.batdongsan.com.vn/crop/283x141/2026/12/house-a.jpg)
![](https://file4.batdongsan.com.vn/resize/200x200/agent.jpg)
[7 tỷ · 40 m² · Hoàn Kiếm, Hà Nội](https://batdongsan.com.vn/ban-nha/house-pr23456789)
### Bán nhà Hoàn Kiếm
![Ảnh đại diện](https://file4.batdongsan.com.vn/crop/348x174/2026/12/house-b.jpg)
"""
    cards = listing_cards(markdown, 'https://batdongsan.com.vn/ban-nha-rieng-ha-noi')
    assert len(cards) == 2
    assert cards[0]['title'] == 'Bán nhà Tây Mỗ'
    assert cards[0]['images'] == ['https://file4.batdongsan.com.vn/2026/12/house-a.jpg']
    assert cards[0]['context_source_url'] == 'https://batdongsan.com.vn/ban-nha-rieng-ha-noi'
    assert cards[1]['images'] == ['https://file4.batdongsan.com.vn/2026/12/house-b.jpg']
    assert 'Hoàn Kiếm' not in cards[0]['snippet']


def test_missing_card_photo_does_not_borrow_from_next_card():
    markdown = """[Nhà A](https://batdongsan.com.vn/ban-nha/a-pr12345678)
### Bán nhà A
[Nhà B](https://batdongsan.com.vn/ban-nha/b-pr23456789)
### Bán nhà B
![Ảnh](https://file4.batdongsan.com.vn/2026/12/b.jpg)
"""
    cards = listing_cards(markdown, 'https://batdongsan.com.vn/ban-nha-rieng-ha-noi')
    assert [card['title'] for card in cards] == ['Bán nhà B']


def test_footer_or_recommendation_images_are_not_added_to_last_card():
    markdown = '''[Nhà A](https://batdongsan.com.vn/ban-nha/a-pr12345678)
### Bán nhà A
![Ảnh nhà](https://file4.batdongsan.com.vn/2026/12/a.jpg)

## Tin khác / quảng cáo
![Ảnh nhà khác](https://file4.batdongsan.com.vn/2026/12/unrelated.jpg)
'''
    cards = listing_cards(markdown, 'https://batdongsan.com.vn/ban-nha-rieng-ha-noi')
    assert cards[0]['images'] == ['https://file4.batdongsan.com.vn/2026/12/a.jpg']


def test_only_known_listing_hosts_and_individual_urls_are_accepted():
    assert is_listing_url('https://batdongsan.com.vn/ban-nha/house-pr12345678')
    assert not is_listing_url('https://batdongsan.com.vn/ban-nha-rieng-ha-noi')
    assert not is_listing_url('https://batdongsan.com.vn.evil.test/house-pr12345678')
    assert not is_listing_url('https://user@batdongsan.com.vn/house-pr12345678')


def test_original_photo_does_not_rewrite_other_hosts_or_switch_image_identity():
    url = 'https://cdn.example.vn/crop/300x200/house.jpg'
    assert original_photo(url) == url
    assert original_photo('https://file4.batdongsan.com.vn/crop/300x200/house.jpg') == (
        'https://file4.batdongsan.com.vn/house.jpg'
    )
