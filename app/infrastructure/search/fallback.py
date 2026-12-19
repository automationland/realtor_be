import logging

from app.application.housing.web_search import SearchNotConfigured, SearchUnavailable

log = logging.getLogger(__name__)


class FallbackSearch:
    def __init__(self, providers: list):
        self.providers = providers
        self.last_used: str | None = None

    async def search(self, query: str, *, limit: int) -> list[dict[str, str | int]]:
        errors: list[str] = []
        configuration_errors: list[str] = []
        for p in self.providers:
            name = getattr(p, 'name', type(p).__name__)
            try:
                results = await p.search(query, limit=limit)
            except SearchNotConfigured as exc:
                configuration_errors.append(str(exc))
                continue
            except SearchUnavailable as exc:
                log.warning('web search %s unavailable: %s', name, exc)
                errors.append(str(exc))
                continue
            self.last_used = name
            return results
        if configuration_errors and not errors:
            raise SearchNotConfigured(' | '.join(configuration_errors))
        raise SearchUnavailable(' | '.join(errors) or 'Chưa cấu hình nguồn tìm kiếm web nào.')


def build_search(order: str):
    from app.infrastructure.search.gemini_grounding import gemini_grounded_search
    from app.infrastructure.search.tavily_listings import TavilyListingSearch

    available = {'gemini': gemini_grounded_search, 'tavily': TavilyListingSearch()}
    return FallbackSearch([available[n.strip()] for n in order.split(',') if n.strip() in available])
