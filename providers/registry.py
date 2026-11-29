"""Provider registry with ordered fallback."""
from __future__ import annotations
import os
from providers.base import PostPage, PostProvider
from providers.captured_api import CapturedApiProvider
from providers.scrapecreators import ScrapeCreatorsProvider

class ProviderChain:
    def __init__(self, names: list[str]) -> None:
        self.providers: list[PostProvider] = []
        self.configuration_errors: list[str] = []
        factories = {"captured_api": CapturedApiProvider,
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
        failures: list[str] = []
        for provider in self.providers:
            try:
                return provider.fetch_page(group_url, cursor), provider.name
            except Exception as exc:
                failures.append(f"{provider.name}: {type(exc).__name__}: {exc}")
        raise RuntimeError("All configured providers failed: " + " | ".join(failures))

def build_provider_chain() -> ProviderChain:
    raw = os.getenv("COLLECTION_PROVIDERS", "captured_api,scrapecreators")
    return ProviderChain([x.strip().lower() for x in raw.split(",") if x.strip()])
