"""Shared contract for all collection sources."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Protocol

@dataclass
class PostPage:
    posts: list[dict[str, Any]]
    next_cursor: str | None = None

class PostProvider(Protocol):
    name: str
    def fetch_page(self, group_url: str, cursor: str | None) -> PostPage:
        """Fetch one page without changing storage state."""
        ...
