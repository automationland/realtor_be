import json
import urllib.request
from urllib.parse import urlparse

from app.domain.entities import WebHit

_URL = 'https://api.tavily.com/search'
_EXTRACT_URL = 'https://api.tavily.com/extract'


class TavilySearch:
    name = 'tavily'

    def __init__(
        self,
        api_key: str,
        timeout: float = 8.0,
        *,
        include_domains: tuple[str, ...] = (),
        search_depth: str = 'basic',
        include_raw_content: bool = False,
    ):
        self.api_key = api_key
        self.timeout = timeout
        self.include_domains = include_domains
        self.search_depth = search_depth
        self.include_raw_content = include_raw_content

    def search(self, query: str, max_results: int) -> list[WebHit]:
        body = json.dumps(
            {
                'query': query,
                'max_results': max_results,
                'search_depth': self.search_depth,
                'country': 'vietnam',
                'include_images': True,
                'include_domains': list(self.include_domains),
                'include_raw_content': 'markdown' if self.include_raw_content else False,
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
                raw_content=(x.get('raw_content') or '')[:180_000],
            )
            for x in data.get('results', [])
            if x.get('url')
        ]
        # Query-wide image results are not reliably associated with an individual
        # listing; only retain images supplied with that listing result.
        return hits

    def extract(self, urls: list[str]) -> dict[str, str]:
        """Page markdown fetched by Tavily, for pages whose search result came without content.

        Returns {requested url: markdown}; pages Tavily could not fetch are left out."""
        if not urls:
            return {}
        body = json.dumps({'urls': urls, 'extract_depth': 'advanced', 'format': 'markdown'}).encode()
        req = urllib.request.Request(
            _EXTRACT_URL,
            data=body,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.api_key}'},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read())
        return {
            x['url']: (x.get('raw_content') or '')[:600_000]
            for x in data.get('results', [])
            if x.get('url') and x.get('raw_content')
        }


def _url(item) -> str | None:
    u = item.get('url') if isinstance(item, dict) else item
    return u if isinstance(u, str) and u.startswith('https://') else None
