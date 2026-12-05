import asyncio
import logging
from collections.abc import Callable
from typing import Protocol
from urllib.parse import urlsplit

from app.application.property.geocode_projects import clean_name
from app.domain.entities import WebListingDraft
from app.domain.housing.listing_facts import extract_facts
from app.domain.housing.query_parser import match_projects
from app.domain.repositories import UnitOfWork

log = logging.getLogger(__name__)


class WebSearchPort(Protocol):
    async def search(self, query: str, *, limit: int) -> list[dict]: ...


def _https(urls) -> list[str]:
    out = []
    for u in urls or []:
        u = u.get('url') if isinstance(u, dict) else u
        if isinstance(u, str) and urlsplit(u).scheme in ('http', 'https') and u not in out:
            out.append(u)
    return out[:12]


class WebListingCollector:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        project_names: Callable[[], list[tuple[int, str]]],
        ttl_days: int = 14,
    ):
        self.uow_factory = uow_factory
        self.project_names = project_names
        self.ttl_days = ttl_days

    def build_drafts(
        self, results: list[dict], provider: str, query: str | None, project_id: int | None = None
    ) -> list[WebListingDraft]:
        names = self.project_names()
        drafts: list[WebListingDraft] = []
        locations: dict[int, tuple[float, float] | None] = {}
        for r in results:
            url = str(r.get('url') or '').strip()
            parts = urlsplit(url)
            if parts.scheme not in ('http', 'https') or not parts.hostname:
                continue
            title = str(r.get('title') or '').strip()
            snippet = str(r.get('snippet') or '').strip()
            facts = extract_facts(title, snippet)
            hits, _ = match_projects(f'{title} {snippet}', names)
            ids = {h[0] for h in hits}
            if project_id is not None and (not ids or project_id in ids):
                pid = project_id
            else:
                pid = ids.pop() if len(ids) == 1 else None
            d = WebListingDraft(
                url=url,
                domain=str(r.get('source_domain') or parts.hostname).lower().removeprefix('www.'),
                title=title[:500] or url,
                provider=provider,
                snippet=snippet[:1200] or None,
                image_urls=_https(r.get('images')),
                kind=facts.kind,
                project_id=pid,
                price_vnd=r.get('price_vnd') if isinstance(r.get('price_vnd'), int) else facts.price_vnd,
                price_text=r.get('price_text') or facts.price_text,
                area_m2=r.get('area_sqm') if isinstance(r.get('area_sqm'), (int, float)) else facts.area_m2,
                bedrooms=r.get('bedrooms') if isinstance(r.get('bedrooms'), int) else facts.bedrooms,
                category=facts.category,
                unit_types=facts.unit_types,
                directions=facts.directions,
                address=(str(r.get('address')).strip() or None) if r.get('address') else None,
                query=query,
            )
            coords = r.get('coordinates')
            if isinstance(coords, dict) and coords.get('lat') is not None:
                d.lat, d.lng = float(coords['lat']), float(coords.get('lon', coords.get('lng')))
                d.location_source = 'geocode'
            elif pid is not None:
                if pid not in locations:
                    with self.uow_factory() as uow:
                        locations[pid] = uow.web_listings.project_location(pid)
                if locations[pid]:
                    d.lat, d.lng = locations[pid]
                    d.location_source = 'project'
            drafts.append(d)
        return drafts

    def save(self, results: list[dict], provider: str, query: str | None, project_id: int | None = None) -> dict:
        drafts = self.build_drafts(results, provider, query, project_id)
        if not drafts:
            return {'saved': 0, 'listings': 0}
        with self.uow_factory() as uow:
            n = uow.web_listings.upsert_many(drafts, self.ttl_days)
            uow.commit()
        return {'saved': n, 'listings': sum(1 for d in drafts if d.kind == 'listing')}

    async def refresh_projects(
        self,
        search: WebSearchPort,
        provider: str,
        per_project: int = 5,
        max_projects: int | None = None,
        pause: float = 0.5,
    ) -> dict:
        with self.uow_factory() as uow:
            projects = uow.listings.project_stats(None, None, max_projects or 10_000)
        stats = {'projects': 0, 'saved': 0, 'listings': 0, 'errors': 0}
        for p in projects:
            query = f'cần bán gấp căn {clean_name(p["name"])}'
            try:
                results = await search.search(query, limit=per_project)
                r = self.save(results, getattr(search, 'last_used', None) or provider, query, p['id'])
            except Exception as e:
                log.warning('web refresh failed for %s: %s', p['name'], e)
                stats['errors'] += 1
                continue
            stats['projects'] += 1
            stats['saved'] += r['saved']
            stats['listings'] += r['listings']
            await asyncio.sleep(pause)
        return stats

    def mark_stale(self) -> int:
        with self.uow_factory() as uow:
            n = uow.web_listings.mark_stale()
            uow.commit()
        return n
