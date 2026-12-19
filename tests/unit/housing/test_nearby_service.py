from app.application.housing.nearby import NearbyService
from app.domain.housing.poi import Poi


class PoiSource:
    def around(self, lat, lng, radius_m):
        return [
            Poi('osm:n123', 'school', 'Trường gần nhà', 10.836, 106.64, 'Đường Bùi Quang Là', 'https://img.example/school.jpg'),
            Poi('osm:w456', 'park', 'Công viên xa', 10.9, 106.7),
        ]


class DatabaseUnavailable:
    def __enter__(self):
        raise ConnectionError('PostGIS is offline')

    def __exit__(self, *exc):
        pass


def test_point_nearby_returns_osm_items_when_database_cache_is_offline():
    response = NearbyService(DatabaseUnavailable).for_point(
        10.8351503,
        106.6394981,
        PoiSource(),
        radius_m=3000,
    )

    assert response['project']['location'] == {'lat': 10.8351503, 'lng': 106.6394981, 'source': 'listing'}
    assert [category['category'] for category in response['categories']] == ['school']
    school = response['categories'][0]['items'][0]
    assert school['name'] == 'Trường gần nhà'
    assert 100 <= school['distance_m'] <= 200
    assert school['image_url'] == 'https://img.example/school.jpg'
