"""Provider registry with ordered fallback."""
from __future__ import annotations
import os
import json
from providers.base import PostPage, PostProvider
from providers.captured_api import CapturedApiProvider
from providers.facebook_gql import FacebookGqlProvider
from providers.scrapecreators import ScrapeCreatorsProvider

class ProviderChain:
    def __init__(self, names: list[str]) -> None:
        self.providers: list[PostProvider] = []
        self.configuration_errors: list[str] = []
        factories = {"facebook_gql": FacebookGqlProvider,
                     "captured_api": CapturedApiProvider,
                     "scrapecreators": ScrapeCreatorsProvider}
        for name in names:
            factory = factories.get(name)
            if factory is None:
                self.configuration_errors.append(f"Unknown provider: {name}")
                continue
            try:
                self.providers.append(factory())
            except Exception as exc:
                self.configuration_errors.append(f"{name}: {exc}")
        if not self.providers:
            details = "; ".join(self.configuration_errors) or "No providers selected."
            raise RuntimeError(f"No usable collection providers. {details}")

    def fetch_page(self, group_url: str, cursor: str | None) -> tuple[PostPage, str]:
        # Keep pagination cursors bound to the provider that issued them.
        selected = None
        provider_cursor = None
        if cursor:
            try:
                envelope = json.loads(cursor)
                selected = envelope["provider"]
                provider_cursor = envelope.get("cursor")
            except (ValueError, TypeError, KeyError):
                # Legacy raw cursors belong to the first configured provider only.
                selected = self.providers[0].name
                provider_cursor = cursor

        candidates = [p for p in self.providers if selected is None or p.name == selected]
        if not candidates:
            raise RuntimeError(f"Cursor belongs to unavailable provider: {selected}")

        failures: list[str] = []
        for provider in candidates:
            try:
                page = provider.fetch_page(group_url, provider_cursor)
                wrapped = None
                if page.next_cursor is not None:
                    wrapped = json.dumps(
                        {"provider": provider.name, "cursor": page.next_cursor},
                        separators=(",", ":"),
                    )
                return PostPage(posts=page.posts, next_cursor=wrapped), provider.name
            except Exception as exc:
                failures.append(f"{provider.name}: {type(exc).__name__}: {exc}")
        raise RuntimeError("Configured provider failed: " + " | ".join(failures))

def build_provider_chain() -> ProviderChain:
    raw = os.getenv("COLLECTION_PROVIDERS", "facebook_gql,captured_api,scrapecreators")
    return ProviderChain([x.strip().lower() for x in raw.split(",") if x.strip()])
