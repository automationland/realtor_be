from app.domain.housing.poi import category_of, overpass_query, parse_overpass, poi_image_url, poi_wikidata_id


def test_category_mapping():
    assert category_of({'amenity': 'townhall'}) == 'townhall'
    assert category_of({'amenity': 'college'}) == 'university'
    assert category_of({'healthcare': 'centre'}) == 'clinic'
    assert category_of({'shop': 'bakery'}) is None


def test_parse_overpass_keeps_named_points_and_ways_center():
    data = {
        'elements': [
            {'type': 'node', 'id': 1, 'lat': 10.8, 'lon': 106.8, 'tags': {'amenity': 'school', 'name': 'Trường A'}},
            {
                'type': 'way',
                'id': 2,
                'center': {'lat': 10.81, 'lon': 106.81},
                'tags': {'amenity': 'townhall', 'name': 'UBND phường B', 'addr:street': 'Lê Văn Việt'},
            },
            {'type': 'node', 'id': 3, 'lat': 10.8, 'lon': 106.8, 'tags': {'amenity': 'school'}},
            {'type': 'node', 'id': 4, 'lat': 10.8, 'lon': 106.8, 'tags': {'shop': 'bakery', 'name': 'X'}},
        ]
    }
    pois = parse_overpass(data)
    assert [(p.source_ref, p.category) for p in pois] == [('osm:n1', 'school'), ('osm:w2', 'townhall')]
    assert pois[1].address == 'Lê Văn Việt'


def test_query_contains_radius_and_point():
    q = overpass_query(10.8411, 106.8098, 3000)
    assert '(around:3000,10.841100,106.809800)' in q
    assert q.startswith('[out:json]')


def test_dental_tagged_as_hospital_becomes_clinic():
    tags = {'amenity': 'hospital', 'name': 'Nha Khoa X'}
    data = {'elements': [{'type': 'node', 'id': 9, 'lat': 1, 'lon': 2, 'tags': tags}]}
    assert parse_overpass(data)[0].category == 'clinic'


def test_poi_image_uses_only_a_place_attached_image_or_commons_file():
    assert poi_image_url({'wikimedia_commons': 'File:School building.jpg'}) == (
        'https://commons.wikimedia.org/wiki/Special:FilePath/School%20building.jpg'
    )
    assert poi_image_url({'image': 'https://photos.example.vn/place.jpg'}) == 'https://photos.example.vn/place.jpg'
    assert poi_image_url({'image': 'http://photos.example.vn/place.jpg'}) is None
    assert poi_image_url({'image': 'https://user:pass@example.vn/place.jpg'}) is None
    assert poi_image_url({'wikipedia': 'vi:School'}) is None


def test_overpass_photo_is_taken_from_same_place_tags():
    data = {
        'elements': [
            {
                'type': 'node',
                'id': 11,
                'lat': 10.8,
                'lon': 106.8,
                'tags': {'amenity': 'school', 'name': 'Trường A', 'wikimedia_commons': 'File:School.jpg'},
            }
        ]
    }
    assert parse_overpass(data)[0].image_url.endswith('/School.jpg')


def test_overpass_keeps_only_well_formed_wikidata_id_for_exact_poi():
    data = {
        'elements': [
            {
                'type': 'node',
                'id': 12,
                'lat': 10.8,
                'lon': 106.8,
                'tags': {'amenity': 'school', 'name': 'Trường B', 'wikidata': 'Q123'},
            }
        ]
    }
    assert parse_overpass(data)[0].wikidata_id == 'Q123'
    assert poi_wikidata_id({'wikidata': 'Q123;Q456'}) is None
