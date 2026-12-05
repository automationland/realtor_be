from app.domain.entities import WebHit
from app.infrastructure.websearch.tavily import attach_images, site_of


def _hit(domain: str) -> WebHit:
    return WebHit(title='t', url=f'https://{domain}/x', snippet='', domain=domain)


def test_site_of_handles_vietnamese_second_level_domains():
    assert site_of('img-cdn.housenow.com.vn') == 'housenow.com.vn'
    assert site_of('photo.rever.vn') == 'rever.vn'
    assert site_of('batdongsan.com.vn') == 'batdongsan.com.vn'


def test_images_attach_only_to_matching_site():
    hits = [_hit('rever.vn'), _hit('facebook.com'), _hit('housenow.com.vn')]
    hits = attach_images(
        hits,
        [
            'https://lookaside.fbsbx.com/a.jpg',
            'https://photo.rever.vn/1.jpg',
            'https://img-cdn.housenow.com.vn/2.jpg',
        ],
    )
    assert hits[0].images == ['https://photo.rever.vn/1.jpg']
    assert hits[1].images == []
    assert hits[2].images == ['https://img-cdn.housenow.com.vn/2.jpg']
