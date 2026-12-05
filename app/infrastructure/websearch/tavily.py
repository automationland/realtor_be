import json
import urllib.request
from urllib.parse import urlparse

from app.domain.entities import WebHit

_URL = 'https://api.tavily.com/search'


class TavilySearch:
    name = 'tavily'

    def __init__(self, api_key: str, timeout: float = 8.0):
        self.api_key = api_key
        self.timeout = timeout

    def search(self, query: str, max_results: int) -> list[WebHit]:
        body = json.dumps(
            {'query': query, 'max_results': max_results, 'search_depth': 'basic', 'country': 'vietnam'}
        ).encode()
        req = urllib.request.Request(
            _URL,
            data=body,
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {self.api_key}'},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read())
        return [
            WebHit(
                title=x.get('title') or '',
                url=x['url'],
                snippet=(x.get('content') or '')[:600],
                domain=urlparse(x['url']).netloc.removeprefix('www.'),
            )
            for x in data.get('results', [])
            if x.get('url')
        ]
