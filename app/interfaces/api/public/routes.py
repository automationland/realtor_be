from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.application.housing.inventory_search import SearchService
from app.application.housing.nearby import NearbyService, NearbyUnavailable
from app.application.housing.routes import RouteService, RouteUnavailable
from app.domain.entities import UnitFilter
from app.domain.enums import CATEGORY_TYPES, DIRECTIONS, Category, UnitStatus
from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.infrastructure.geo.nominatim import nominatim_poi_source, street_ways
from app.infrastructure.geo.overpass import OverpassClient, OverpassStreetArea, StreetAreaUnavailable
from app.infrastructure.geo.routing import default_router
from app.interfaces.api.public import schemas

PATH_PREFIXES = ('/api/v1/search', '/api/v1/units', '/api/v1/projects', '/api/v1/map')
router = APIRouter(prefix='/api/v1', tags=['inventory'])


@lru_cache
def get_service() -> SearchService:
    s = get_settings()
    web = None
    if s.tavily_api_key:
        from app.infrastructure.websearch.tavily import TavilySearch

        web = TavilySearch(s.tavily_api_key)
    return SearchService(SqlUnitOfWork, web, s.web_search_ttl_days, s.web_search_max_results)


Service = Annotated[SearchService, Depends(get_service)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get('/search', response_model=schemas.SearchResponse)
def search(
    svc: Service,
    q: Annotated[str, Query(min_length=1, max_length=300)],
    limit: Limit = 20,
    offset: Offset = 0,
    web: bool = True,
    include_sold: bool = False,
    channel: str | None = None,
    with_poster: bool = False,
):
    result = svc.search(q, limit, offset, include_sold, web, channel, with_poster)
    from app.application.housing.ranking import score_units

    result['units']['items'] = score_units(result['units']['items'], result['projects'], q)
    return result


@router.get('/units', response_model=schemas.UnitPage)
def units(
    svc: Service,
    project_id: Annotated[list[int] | None, Query()] = None,
    category: Category | None = None,
    unit_type: Annotated[list[str] | None, Query()] = None,
    bedrooms: Annotated[int | None, Query(ge=0, le=10)] = None,
    price_min: Annotated[int | None, Query(ge=0)] = None,
    price_max: Annotated[int | None, Query(ge=0)] = None,
    area_min: Annotated[float | None, Query(ge=0)] = None,
    area_max: Annotated[float | None, Query(ge=0)] = None,
    direction: Annotated[list[str] | None, Query()] = None,
    status: Annotated[list[UnitStatus] | None, Query()] = None,
    sort: Literal['price', '-price', 'area', '-area', 'price_per_m2'] = 'price',
    limit: Limit = 20,
    offset: Offset = 0,
):
    bad = [d for d in direction or [] if d not in DIRECTIONS]
    if bad:
        raise HTTPException(
            422, detail={'code': 'invalid_param', 'message': f'Hướng không hợp lệ: {bad}', 'field': 'direction'}
        )
    types = list(unit_type or [])
    if category and not types:
        types = sorted(t.value for t in CATEGORY_TYPES[category])
    f = UnitFilter(
        project_ids=project_id or [],
        unit_types=types,
        bedrooms=bedrooms,
        price_min=price_min,
        price_max=price_max,
        area_min=area_min,
        area_max=area_max,
        directions=direction or [],
        statuses=[s.value for s in status or []],
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return svc.units(f)


@router.get('/units/{unit_id}', response_model=schemas.Unit, responses={404: {'model': schemas.ErrorResponse}})
def unit(svc: Service, unit_id: int):
    u = svc.unit(unit_id)
    if u is None:
        raise HTTPException(404, detail={'code': 'not_found', 'message': 'Không tìm thấy căn'})
    return u


@router.get('/projects', response_model=schemas.ProjectPage)
def projects(svc: Service, q: str | None = None, limit: Limit = 20, offset: Offset = 0):
    return svc.projects(q, limit, offset)


@router.get('/projects/{project_id}', response_model=schemas.Project, responses={404: {'model': schemas.ErrorResponse}})
def project(svc: Service, project_id: int):
    p = svc.project(project_id)
    if p is None:
        raise HTTPException(404, detail={'code': 'not_found', 'message': 'Không tìm thấy dự án'})
    return p


@lru_cache
def get_nearby() -> NearbyService:
    s = get_settings()
    return NearbyService(SqlUnitOfWork, s.nearby_radius_m)


@router.get(
    '/projects/{project_id}/nearby',
    response_model=schemas.NearbyResponse,
    responses={404: {'model': schemas.ErrorResponse}},
)
def project_nearby(
    nearby: Annotated[NearbyService, Depends(get_nearby)],
    project_id: int,
    radius_m: Annotated[int, Query(ge=200, le=5000)] = 3000,
    per_category: Annotated[int, Query(ge=1, le=10)] = 3,
):
    r = nearby.for_project(project_id, radius_m, per_category)
    if r is None:
        raise HTTPException(404, detail={'code': 'not_found', 'message': 'Không tìm thấy dự án'})
    return r


@router.get('/nearby', response_model=schemas.NearbyResponse)
def point_nearby(
    nearby: Annotated[NearbyService, Depends(get_nearby)],
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    radius_m: Annotated[int, Query(ge=200, le=5000)] = 3000,
    per_category: Annotated[int, Query(ge=1, le=10)] = 3,
):
    try:
        return nearby.for_point(
            lat,
            lng,
            source=OverpassClient(timeout=10, retries=0, backoff=0),
            fallback_source=nominatim_poi_source,
            radius_m=radius_m,
            per_category=per_category,
        )
    except NearbyUnavailable as exc:
        raise HTTPException(
            502,
            detail={'code': 'nearby_unavailable', 'message': str(exc)},
        ) from exc


@lru_cache
def get_routes() -> RouteService:
    s = get_settings()
    return RouteService(SqlUnitOfWork, default_router(s.goong_api_key), s.route_cache_days)


@router.get(
    '/projects/{project_id}/route',
    response_model=schemas.RouteResponse,
    responses={404: {'model': schemas.ErrorResponse}, 503: {'model': schemas.ErrorResponse}},
)
def project_route(
    routes: Annotated[RouteService, Depends(get_routes)],
    project_id: int,
    poi_id: int | None = None,
    to: Literal['center'] | None = None,
    mode: Literal['drive', 'walk'] = 'drive',
):
    if poi_id is None and to is None:
        raise HTTPException(422, detail={'code': 'missing_target', 'message': 'Cần poi_id hoặc to=center'})
    try:
        r = routes.project_to_center(project_id, mode) if to else routes.project_to_poi(project_id, poi_id, mode)
    except RouteUnavailable as e:
        raise HTTPException(503, detail={'code': 'route_unavailable', 'message': str(e)}) from e
    if r is None:
        raise HTTPException(
            404, detail={'code': 'not_found', 'message': 'Không có dự án/tiện ích này hoặc dự án chưa có tọa độ'}
        )
    return r


@router.get('/nearby/route', response_model=schemas.RouteResponse)
def point_route(
    routes: Annotated[RouteService, Depends(get_routes)],
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    poi_id: int | None = None,
    to: Literal['center'] | None = None,
    mode: Literal['drive', 'walk'] = 'drive',
):
    if poi_id is None and to is None:
        raise HTTPException(422, detail={'code': 'missing_target', 'message': 'Cần poi_id hoặc to=center'})
    try:
        r = routes.point_to_center(lat, lng, mode) if to else routes.point_to_poi(lat, lng, poi_id, mode)
    except RouteUnavailable as e:
        raise HTTPException(503, detail={'code': 'route_unavailable', 'message': str(e)}) from e
    if r is None:
        raise HTTPException(404, detail={'code': 'not_found', 'message': 'Không tìm thấy tiện ích này'})
    return r


def _bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    if not bbox:
        return None
    try:
        parts = tuple(float(x) for x in bbox.split(','))
    except ValueError:
        parts = ()
    if len(parts) != 4:
        raise HTTPException(
            422, detail={'code': 'invalid_param', 'message': 'bbox = lng1,lat1,lng2,lat2', 'field': 'bbox'}
        )
    return parts


@router.get('/map/projects', response_model=schemas.FeatureCollection)
def map_projects(svc: Service, bbox: str | None = None):
    return svc.map_projects(_bbox(bbox))


@router.get('/map/parcels', response_model=schemas.FeatureCollection)
def map_parcels(bbox: str | None = None):
    """Land parcels drawn from certificate photos in web listings (surveyed corners or estimates)."""
    from app.application.housing.parcels import map_parcels as load

    return load(SqlUnitOfWork, _bbox(bbox))


street_areas = OverpassStreetArea(fallback=street_ways)


@router.get('/map/street-area', response_model=schemas.StreetAreaResponse)
def map_street_area(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    text: Annotated[list[str], Query(max_length=300)],
):
    """Circle around the whole road a street-level listing names (no house number), read from OpenStreetMap.

    Loaded after the search so a slow Overpass never delays results. area is null when the road is unknown;
    retry is true when every source was busy.
    """
    from app.domain.housing.street_area import street_name

    name = street_name(*text[:3])
    if not name:
        return {'street': None, 'area': None}
    try:
        return {'street': name, 'area': street_areas.area(name, lat, lng)}
    except StreetAreaUnavailable:
        return {'street': name, 'area': None, 'retry': True}
