"""Web search through an official API. Without a key it says so."""
from dataclasses import dataclass
from typing import Any

import httpx

from .errors import AgentError
from .oauth import NotSetUp
from .paths import command
from .vault import Vault

PROVIDERS = {"tavily": "Tavily", "brave": "Brave"}


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    text: str


class WebSearch:
    name, title = "web_search", "Web search"

    def __init__(self, vault: Vault, http: httpx.Client):
        self._vault, self._http = vault, http

    @property
    def connected(self) -> bool:
        return self._vault.get(self.name) is not None

    def connect(self, provider: str, key: str) -> None:
        """Tries the key with one search before saving it."""
        if provider not in PROVIDERS or not key.strip():
            raise AgentError("Choose Tavily or Brave, and enter its API key.")
        self._search(provider, key.strip(), "weather", 1)
        self._vault.set(self.name, {"provider": provider, "key": key.strip()})

    def forget(self) -> None:
        self._vault.delete(self.name)

    def search(self, query: str, count: int = 5) -> list[SearchResult]:
        saved = self._vault.get(self.name)
        if not saved:
            raise NotSetUp("Web search isn't set up. Add a key in Settings > Connections, or with: "
                           f"{command('--connect web_search')}. I can still show results in your browser.")
        return self._search(saved["provider"], saved["key"], query, count)

    def _search(self, provider: str, key: str, query: str, count: int) -> list[SearchResult]:
        title = PROVIDERS[provider]
        try:
            if provider == "tavily":
                response = self._http.post("https://api.tavily.com/search", headers={"Authorization": f"Bearer {key}"},
                                           json={"query": query, "max_results": count})
            else:
                response = self._http.get("https://api.search.brave.com/res/v1/web/search",
                                          headers={"X-Subscription-Token": key, "Accept": "application/json"},
                                          params={"q": query, "count": count, "text_decorations": "false"})
        except httpx.HTTPError:
            raise AgentError(f"I can't reach {title}. Is the internet working?") from None
        if response.status_code in (401, 403) or provider == "brave" and response.status_code == 422:
            raise AgentError(f"{title} refused the search. The key may be wrong (HTTP {response.status_code}).")
        if response.status_code in (402, 429, 432, 433):
            raise AgentError(f"The {title} search allowance is used up, or searches came too fast.")
        if response.status_code != 200:
            raise AgentError(f"{title} reported an error (HTTP {response.status_code}).")
        try:
            data: Any = response.json()
            found = data["results"] if provider == "tavily" else (data.get("web") or {}).get("results", [])
            text = "content" if provider == "tavily" else "description"
            return [SearchResult(str(r.get("title", "")), str(r["url"]), str(r.get(text) or "")[:500]) for r in found[:count]]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise AgentError(f"{title} sent an unreadable answer.") from None
