from app.application.housing.ranking import rank_listings, score_units

PROJECTS = [{'id': 7, 'location': {'lat': 21.0, 'lng': 105.8}}, {'id': 8, 'location': None}]


def _unit(uid, price, bedrooms=2, project=7):
    return {'id': uid, 'project': {'id': project}, 'list_price': price, 'bedrooms': bedrooms, 'poster_url': '/m/1'}


def test_units_closer_to_the_budget_and_rooms_score_higher():
    units = score_units([_unit(1, 9_000_000_000), _unit(2, 6_100_000_000)], PROJECTS, 'căn hộ 2PN tầm 6 tỷ')
    assert units[1]['match_score'] > units[0]['match_score']
    assert 'Đúng 2 phòng ngủ' in units[1]['match_reasons']
    assert any('sát ngân sách' in r for r in units[1]['match_reasons'])


def test_a_unit_without_a_project_location_scores_lower_and_says_so():
    located, unlocated = score_units([_unit(1, 6e9), _unit(2, 6e9, project=8)], PROJECTS, 'căn hộ 2PN tầm 6 tỷ')
    assert located['match_score'] > unlocated['match_score']
    assert 'Có vị trí dự án trên bản đồ' in located['match_reasons']
    assert 'Có vị trí dự án trên bản đồ' not in unlocated['match_reasons']


def test_unit_and_web_scores_share_one_scale():
    q = 'căn hộ 2PN tầm 6 tỷ'
    unit = score_units([_unit(1, 6_000_000_000)], PROJECTS, q)[0]
    web = rank_listings(
        [
            {
                'price_vnd': 6_000_000_000,
                'bedrooms': 2,
                'coordinates': {'precision': 'address'},
                'location_evidence': {'source_field': 'address'},
                'images': ['a', 'b', 'c', 'd'],
            }
        ],
        q,
    )[0]
    assert unit['match_score'] == web['match_score'] == 100
