"""Temporary ScrapeCreators adapter behind the provider contract."""
from __future__ import annotations
from main import fetch_page
from providers.base import PostPage

class ScrapeCreatorsProvider:
    name = "scrapecreators"
    def fetch_page(self, group_url: str, cursor: str | None) -> PostPage:
        posts, next_cursor = fetch_page(group_url, cursor)
        return PostPage(posts=posts, next_cursor=next_cursor)
