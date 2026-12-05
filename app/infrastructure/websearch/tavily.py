import json
import urllib.request
from dataclasses import replace
from urllib.parse import urlparse

from app.domain.entities import WebHit

_URL = 'https://api.tavily.com/search'
_SLD = {'com', 'net', 'org', 'edu', 'gov', 'info', 'biz'}


class TavilySearch:
    name = 'tavily'

    def __init__(self, api_key: str, timeout: float = 8.0):
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, max_results: int) -> list[WebHit]:
        body = json.dumps(
            {
                'query': query,
                'max_results': max_results,
                'search_depth': 'basic',
                'country': 'vietnam',
                'include_images': True,
            }
        ).encode()
        req = urllib.request.Request(
            _URL,
            data=body,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.api_key}'},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read())
        hits = [
            WebHit(
                title=x.get('title') or '',
                url=x['url'],
                snippet=(x.get('content') or '')[:600],
                domain=urlparse(x['url']).netloc.removeprefix('www.'),
                images=[u for u in (_url(i) for i in x.get('images') or []) if u],
            )
            for x in data.get('results', [])
            if x.get('url')
        ]
        return attach_images(hits, [u for u in (_url(i) for i in data.get('images') or []) if u])


def _url(item) -> str | None:
    u = item.get('url') if isinstance(item, dict) else item
    return u if isinstance(u, str) and u.startswith('https://') else None


def site_of(host: str) -> str:
    parts = host.lower().split('.')
    if len(parts) >= 3 and parts[-1] == 'vn' and parts[-2] in _SLD:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def attach_images(hits: list[WebHit], images: list[str]) -> list[WebHit]:
    pool: dict[str, list[str]] = {}
    for u in images:
        pool.setdefault(site_of(urlparse(u).hostname or ''), []).append(u)
    out = []
    for h in hits:
        mine = pool.get(site_of(h.domain))
        if not h.images and mine:
            h = replace(h, images=[mine.pop(0)])
        out.append(h)
    return out
