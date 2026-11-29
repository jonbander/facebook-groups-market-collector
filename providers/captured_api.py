"""Adapter for a permitted, operator-configured API request discovered by inspection."""
from __future__ import annotations
import os
from typing import Any
import requests
from providers.base import PostPage

class CapturedApiProvider:
    name = "captured_api"
    def __init__(self) -> None:
        self.endpoint = os.getenv("CAPTURED_API_ENDPOINT", "").strip()
        self.method = os.getenv("CAPTURED_API_METHOD", "GET").strip().upper()
        self.token = os.getenv("CAPTURED_API_BEARER_TOKEN", "").strip()
        self.timeout = int(os.getenv("CAPTURED_API_TIMEOUT", "30"))
        self.posts_path = os.getenv("CAPTURED_API_POSTS_PATH", "data.posts")
        self.cursor_path = os.getenv("CAPTURED_API_CURSOR_PATH", "data.cursor")
        self.group_param = os.getenv("CAPTURED_API_GROUP_PARAM", "url")
        self.cursor_param = os.getenv("CAPTURED_API_CURSOR_PARAM", "cursor")
        if not self.endpoint:
            raise RuntimeError("CAPTURED_API_ENDPOINT is not configured.")

    @staticmethod
    def _at_path(data: Any, path: str) -> Any:
        current = data
        for part in filter(None, path.split(".")):
            if isinstance(current, dict):
                current = current.get(part)
            else:
                return None
        return current

    def fetch_page(self, group_url: str, cursor: str | None) -> PostPage:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        params = {self.group_param: group_url}
        if cursor:
            params[self.cursor_param] = cursor
        response = requests.request(self.method, self.endpoint, headers=headers,
                                    params=params, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        posts = self._at_path(payload, self.posts_path)
        next_cursor = self._at_path(payload, self.cursor_path)
        if not isinstance(posts, list):
            raise RuntimeError(f"Response has no post list at {self.posts_path}.")
        return PostPage(posts=[x for x in posts if isinstance(x, dict)],
                        next_cursor=str(next_cursor) if next_cursor is not None else None)
