import asyncio
import re
from collections.abc import Callable
from typing import Protocol

from app.domain.repositories import UnitOfWork

_SUFFIX = re.compile(r'(?:[_\s-]+(?:tt|ct|shop|th[aấ]p t[aầ]ng))+\s*$', re.IGNORECASE)


class Geocoder(Protocol):
    async def geocode(self, query: str) -> dict[str, object] | None: ...


def clean_name(name: str) -> str:
    return re.sub(r'\s+', ' ', _SUFFIX.sub('', name).replace('_', ' ')).strip()


async def geocode_projects(
    uow_factory: Callable[[], UnitOfWork], geocoder: Geocoder, source: str, limit: int | None = None
) -> dict:
    with uow_factory() as uow:
        todo = uow.listings.projects_without_location()
    if limit:
        todo = todo[:limit]
    found, missed = [], []
    for pid, name in todo:
        hit = await geocoder.geocode(clean_name(name))
        if not hit:
            missed.append(name)
            continue
        with uow_factory() as uow:
            uow.listings.set_location(pid, float(hit['lat']), float(hit['lon']), source)
            uow.commit()
        found.append({'project': name, 'lat': hit['lat'], 'lng': hit['lon'], 'match': hit.get('display_name')})
    return {'checked': len(todo), 'found': len(found), 'missed': missed, 'results': found}


def run(uow_factory: Callable[[], UnitOfWork], geocoder: Geocoder, source: str, limit: int | None = None) -> dict:
    return asyncio.run(geocode_projects(uow_factory, geocoder, source, limit))
