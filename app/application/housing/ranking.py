"""Order listing results by how well they fit the user's request, so the best few are shown first."""

from app.application.housing.web_search import _format_vnd, _search_constraints

FEATURED = 3
_WEIGHTS = {'price': 0.35, 'bedrooms': 0.2, 'pin': 0.2, 'evidence': 0.15, 'photos': 0.1}
_EVIDENCE = {'address': 1.0, 'title_address': 0.9, 'title': 0.8, 'catalog_card': 0.6, 'listing_text': 0.5}
_PIN = {'address': 1.0, 'street': 0.6, 'approximate': 0.2}


def _price_fit(constraints: dict, price: int | None) -> tuple[float | None, str | None]:
    """1.0 when the price sits on the budget, falling with distance. None when the query names no budget."""
    target = constraints.get('price_target_vnd')
    low, high = constraints.get('price_min_vnd'), constraints.get('price_max_vnd')
    ceiling = constraints.get('price_ceiling_vnd')
    if not any(isinstance(v, int) for v in (target, low, high, ceiling)):
        return None, None
    if not isinstance(price, int):
        return 0.3, None
    if isinstance(target, int):
        fit = max(0.0, 1 - abs(price - target) / target)
        note = f'Giá {_format_vnd(price)} sát ngân sách {_format_vnd(target)}' if fit >= 0.85 else None
        return fit, note
    if isinstance(low, int) and isinstance(high, int):
        return 1.0, f'Giá {_format_vnd(price)} trong khoảng {_format_vnd(low)}–{_format_vnd(high)}'
    return 1.0, f'Giá {_format_vnd(price)} dưới {_format_vnd(ceiling)}'


def score_listing(item: dict, constraints: dict) -> tuple[int, list[str]]:
    parts: dict[str, float] = {}
    reasons: list[str] = []
    price_fit, note = _price_fit(constraints, item.get('price_vnd'))
    if price_fit is not None:
        parts['price'] = price_fit
        if note:
            reasons.append(note)
    wanted = constraints.get('bedrooms')
    if isinstance(wanted, int):
        bedrooms = item.get('bedrooms')
        parts['bedrooms'] = 1.0 if bedrooms == wanted else 0.4
        if bedrooms == wanted:
            reasons.append(f'Đúng {wanted} phòng ngủ')
    precision = (item.get('coordinates') or {}).get('precision')
    parts['pin'] = _PIN.get(precision, 0.0)
    if precision == 'address':
        reasons.append('Có vị trí chính xác trên bản đồ')
    evidence = (item.get('location_evidence') or {}).get('source_field')
    parts['evidence'] = _EVIDENCE.get(evidence, 0.4)
    if evidence in {'address', 'title_address'}:
        reasons.append('Địa chỉ ghi rõ đúng khu vực')
    parts['photos'] = min(len(item.get('images') or []), 4) / 4
    total = sum(_WEIGHTS[k] for k in parts)
    score = round(100 * sum(_WEIGHTS[k] * v for k, v in parts.items()) / total)
    return score, reasons


def rank_listings(results: list[dict], query: str) -> list[dict]:
    """Best fit first; ties keep live web results ahead of saved ones, then the provider's order."""
    constraints = _search_constraints(query)
    scored = []
    for position, item in enumerate(results):
        score, reasons = score_listing(item, constraints)
        saved = str(item.get('id') or '').startswith('saved-')
        scored.append((-score, saved, position, {**item, 'match_score': score, 'match_reasons': reasons}))
    ranked = [entry[-1] for entry in sorted(scored, key=lambda entry: entry[:3])]
    for index, item in enumerate(ranked):
        item['featured'] = index < FEATURED
    return ranked


def score_units(units: list[dict], projects: list[dict], query: str) -> list[dict]:
    """Give company units the same fit score as web listings, so the map can show the best few of both.

    Company data is verified (code, price, poster), so evidence and photos count in full; the pin is
    the project's location when it has one.
    """
    constraints = _search_constraints(query)
    located = {p.get('id') for p in projects if p.get('location')}
    out = []
    for unit in units:
        item = {
            'price_vnd': unit.get('list_price'),
            'bedrooms': unit.get('bedrooms'),
            'coordinates': {'precision': 'address'} if (unit.get('project') or {}).get('id') in located else None,
            'location_evidence': {'source_field': 'address'},
            'images': [unit.get('poster_url')] * 4 if unit.get('poster_url') else [],
        }
        score, reasons = score_listing(item, constraints)
        reasons = [r.replace('Có vị trí chính xác trên bản đồ', 'Có vị trí dự án trên bản đồ') for r in reasons]
        reasons = [r for r in reasons if r != 'Địa chỉ ghi rõ đúng khu vực']
        out.append({**unit, 'match_score': score, 'match_reasons': reasons})
    return out
