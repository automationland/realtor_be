"""Attach a land parcel (from a listing's certificate photo) to a web listing and serve parcels for the map."""

from urllib.parse import urlparse

from app.domain.entities import WebListingDraft
from app.domain.housing.cadastral import Parcel, estimated_lot, surveyed_parcel, vn2000_to_wgs84

ESTIMATE_NOTE = 'Ước lượng từ ảnh sổ trong tin rao (1 góc thửa + kích thước), không phải bản đồ địa chính chính thức.'
SURVEYED_NOTE = 'Toạ độ góc thửa đọc từ ảnh sổ trong tin rao (VN-2000), chưa đối chiếu cơ quan đăng ký đất đai.'


def parcel_from_spec(spec: dict) -> Parcel:
    """spec: points_vn2000 [[X, Y], ...] for a surveyed parcel, or corner_vn2000 [X, Y] + width_m + depth_m +
    depth_bearing (+ width_side) for an estimate. X = northing, Y = easting, as printed on the certificate."""
    lon0 = float(spec.get('lon0', 105.75))
    kw = {'sheet_no': spec.get('sheet_no'), 'parcel_no': spec.get('parcel_no')}
    if spec.get('points_vn2000'):
        p = surveyed_parcel([(float(x), float(y)) for x, y in spec['points_vn2000']], lon0, **kw)
        p.note = spec.get('note') or SURVEYED_NOTE
    else:
        x, y = spec['corner_vn2000']
        p = estimated_lot(
            vn2000_to_wgs84(float(x), float(y), lon0),
            float(spec['width_m']),
            float(spec['depth_m']),
            float(spec['depth_bearing']),
            spec.get('width_side', 'right'),
            **kw,
        )
        p.note = spec.get('note') or ESTIMATE_NOTE
        p.meta = {'corner_vn2000': [x, y], 'width_m': spec['width_m'], 'depth_m': spec['depth_m']}
    if spec.get('certificate_area_m2'):
        p.meta['certificate_area_m2'] = spec['certificate_area_m2']
    return p


def attach(uow_factory, listing: dict, parcel: Parcel, source_image: str | None, ttl_days: int) -> dict:
    lat = sum(q[0] for q in parcel.ring[:-1]) / (len(parcel.ring) - 1)
    lng = sum(q[1] for q in parcel.ring[:-1]) / (len(parcel.ring) - 1)
    draft = WebListingDraft(
        url=listing['url'],
        domain=listing.get('domain') or urlparse(listing['url']).netloc.removeprefix('www.'),
        title=listing['title'],
        provider=listing.get('provider', 'manual'),
        snippet=listing.get('snippet'),
        image_urls=listing.get('image_urls', []),
        kind='listing',
        price_vnd=listing.get('price_vnd'),
        price_text=listing.get('price_text'),
        area_m2=listing.get('area_m2'),
        category=listing.get('category', 'low_rise'),
        unit_types=listing.get('unit_types', ['Đất nền']),
        address=listing.get('address'),
        lat=lat,
        lng=lng,
        location_source='parcel',
    )
    with uow_factory() as uow:
        uow.web_listings.upsert_many([draft], ttl_days)
        wid = uow.web_listings.id_by_url(draft.url)
        pid = uow.parcels.upsert(wid, parcel, source_image)
        uow.commit()
    return {
        'web_listing_id': wid,
        'parcel_id': pid,
        'method': parcel.method,
        'area_m2': parcel.area_m2,
        'center': [round(lat, 7), round(lng, 7)],
    }


def map_parcels(uow_factory, bbox) -> dict:
    with uow_factory() as uow:
        return {'type': 'FeatureCollection', 'features': uow.parcels.features(bbox)}


def parcels_by_url(uow_factory, urls: list[str]) -> dict[str, dict]:
    """Parcel features already drawn for these listing URLs, keyed by URL."""
    if not urls:
        return {}
    with uow_factory() as uow:
        return {f['properties']['url']: f for f in uow.parcels.features(None, urls=urls)}
