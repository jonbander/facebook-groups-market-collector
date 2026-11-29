import unittest
from unittest.mock import patch

import main


class FakeResponse:
    def __init__(self, status_code, payload, headers=None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.content = b"{}"

    @property
    def ok(self):
        return self.status_code < 400

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}")


class MainCollectorTests(unittest.TestCase):
    def test_extracts_top_level_posts_and_cursor(self):
        posts, cursor = main.extract_posts({
            "success": True,
            "posts": [{"id": "1"}],
            "cursor": "next-1",
        })
        self.assertEqual(posts, [{"id": "1"}])
        self.assertEqual(cursor, "next-1")

    def test_extracts_nested_posts_and_next_cursor(self):
        posts, cursor = main.extract_posts({
            "data": {"data": {"items": [{"id": "2"}], "nextCursor": 17}}
        })
        self.assertEqual(posts, [{"id": "2"}])
        self.assertEqual(cursor, "17")

    def test_retries_rate_limit_then_returns_page(self):
        responses = [
            FakeResponse(429, {"error": "busy"}, {"Retry-After": "0"}),
            FakeResponse(200, {"data": {"posts": [{"id": "3"}], "cursor": None}}),
        ]
        with patch.object(main, "API_KEY", "secret"), patch.object(
            main.requests, "get", side_effect=responses
        ) as request, patch.object(main.time, "sleep") as sleep:
            posts, cursor = main.fetch_page("https://www.facebook.com/groups/123", None)
        self.assertEqual(posts, [{"id": "3"}])
        self.assertIsNone(cursor)
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(0.0)

    def test_rejects_missing_posts(self):
        with self.assertRaisesRegex(RuntimeError, "missing posts/items"):
            main.extract_posts({"success": True, "data": {"cursor": "x"}})


if __name__ == "__main__":
    unittest.main()
