from app.domain.housing.poi import Poi
from app.infrastructure.geo import wikidata_images


def test_enriches_from_exact_linked_wikidata_p18(monkeypatch):
    wikidata_images._cache.clear()

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                'entities': {
                    'Q123': {
                        'claims': {
                            'P18': [
                                {
                                    'mainsnak': {
                                        'snaktype': 'value',
                                        'datavalue': {'value': 'School hall.jpg'},
                                    }
                                }
                            ]
                        }
                    }
                }
            }

    calls = []

    def get(url, **kwargs):
        calls.append(kwargs['params']['ids'])
        return Response()

    monkeypatch.setattr(wikidata_images.httpx, 'get', get)
    pois = [Poi('osm:n1', 'school', 'Trường A', 10.8, 106.8, wikidata_id='Q123')]

    result = wikidata_images.enrich_poi_images(pois)

    assert result[0].image_url == (
        'https://commons.wikimedia.org/wiki/Special:FilePath/School_hall.jpg'
    )
    assert calls == ['Q123']


def test_does_not_overwrite_place_image_or_guess_without_linked_id(monkeypatch):
    wikidata_images._cache.clear()

    def unexpected_get(*args, **kwargs):
        raise AssertionError('No lookup should happen without a linked Wikidata ID')

    monkeypatch.setattr(wikidata_images.httpx, 'get', unexpected_get)
    existing = Poi('osm:n1', 'park', 'Công viên A', 10.8, 106.8, image_url='https://place.example/a.jpg')
    unlinked = Poi('osm:n2', 'park', 'Công viên B', 10.8, 106.8)

    result = wikidata_images.enrich_poi_images([existing, unlinked])

    assert [item.image_url for item in result] == ['https://place.example/a.jpg', None]
