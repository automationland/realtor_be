"""Resolve photos only through Wikidata IDs attached to the same OSM place."""

import logging
import threading
import time
from urllib.parse import quote

import httpx

from app.domain.housing.poi import Poi

log = logging.getLogger(__name__)
_ENDPOINT = 'https://www.wikidata.org/w/api.php'
_USER_AGENT = 'RealtorAI-local-housing-search/0.1 (POI image attribution)'
_CACHE_TTL_SECONDS = 6 * 60 * 60
_CACHE_LIMIT = 1000
_cache: dict[str, tuple[float, str | None]] = {}
_lock = threading.Lock()


def _file_url(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    filename = value.strip()
    if len(filename) > 300 or any(char in filename for char in '\r\n'):
        return None
    return 'https://commons.wikimedia.org/wiki/Special:FilePath/' + quote(filename.replace(' ', '_'), safe='')


def _load_images(ids: list[str]) -> dict[str, str | None]:
    if not ids:
        return {}
    now = time.monotonic()
    with _lock:
        cached = {qid: _cache[qid][1] for qid in ids if qid in _cache and now - _cache[qid][0] < _CACHE_TTL_SECONDS}
        missing = [qid for qid in ids if qid not in cached and qid not in _cache]
        # Expired negative/positive entries should be refreshed.
        missing.extend(qid for qid in ids if qid in _cache and now - _cache[qid][0] >= _CACHE_TTL_SECONDS)

    fetched: dict[str, str | None] = {}
    # OSM usually supplies few linked entities. Keep the API request bounded.
    for start in range(0, len(missing), 50):
        batch = missing[start : start + 50]
        try:
            response = httpx.get(
                _ENDPOINT,
                params={
                    'action': 'wbgetentities',
                    'ids': '|'.join(batch),
                    'props': 'claims',
                    'format': 'json',
                },
                headers={'User-Agent': _USER_AGENT, 'Accept': 'application/json'},
                timeout=httpx.Timeout(6.0, connect=2.5),
            )
            response.raise_for_status()
            entities = response.json().get('entities') or {}
            for qid in batch:
                claims = (entities.get(qid) or {}).get('claims') or {}
                photos = claims.get('P18') or []
                filename = next(
                    (
                        statement.get('mainsnak', {}).get('datavalue', {}).get('value')
                        for statement in photos
                        if statement.get('mainsnak', {}).get('snaktype') == 'value'
                    ),
                    None,
                )
                fetched[qid] = _file_url(filename)
        except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
            log.info('Wikidata POI image lookup failed: %s', exc)
            # Do not cache failures so a later request can retry.

    if fetched:
        with _lock:
            for qid, url in fetched.items():
                _cache[qid] = (time.monotonic(), url)
            while len(_cache) > _CACHE_LIMIT:
                _cache.pop(next(iter(_cache)))
    return {**cached, **fetched}


def enrich_poi_images(pois: list[Poi]) -> list[Poi]:
    """Fill missing images from the exact linked Wikidata entity's P18 claim."""
    from dataclasses import replace

    ids = list(dict.fromkeys(p.wikidata_id for p in pois if p.wikidata_id and not p.image_url))
    images = _load_images(ids)
    return [replace(p, image_url=images.get(p.wikidata_id) or p.image_url) for p in pois]
