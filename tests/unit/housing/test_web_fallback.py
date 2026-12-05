import asyncio

import pytest

from app.application.housing.web_search import SearchNotConfigured, SearchUnavailable
from app.infrastructure.search.fallback import FallbackSearch


class Provider:
    def __init__(self, name, outcome):
        self.name = name
        self.outcome = outcome

    async def search(self, query, *, limit):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def test_uses_next_provider_when_quota_exhausted():
    chain = FallbackSearch(
        [Provider('gemini', SearchUnavailable('429')), Provider('tavily', [{'title': 't', 'url': 'https://a.vn'}])]
    )
    assert asyncio.run(chain.search('q', limit=3))[0]['url'] == 'https://a.vn'
    assert chain.last_used == 'tavily'


def test_skips_unconfigured_and_reports_errors():
    chain = FallbackSearch(
        [Provider('tavily', SearchNotConfigured('no key')), Provider('gemini', SearchUnavailable('429'))]
    )
    with pytest.raises(SearchUnavailable, match='429'):
        asyncio.run(chain.search('q', limit=3))
