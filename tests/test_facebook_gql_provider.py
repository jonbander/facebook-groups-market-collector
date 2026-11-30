import sys
import types
import unittest
from unittest.mock import patch

from providers.facebook_gql import FacebookGqlProvider


class FakeFrozen:
    def __init__(self, iterator_type, query_variables, remaining_raw, cursor, has_next_page):
        self.iterator_type = iterator_type
        self.query_variables = query_variables
        self.remaining_raw = remaining_raw
        self.cursor = cursor
        self.has_next_page = has_next_page


class FakePost:
    def __init__(self, n):
        self.id = str(n)
        self.text = f"post {n}"
        self.url = f"https://www.facebook.com/{n}"
        self.creation_time = 1700000000 + n
        self.owner = types.SimpleNamespace(id="author-1", display_name="Public Author")
        self.reaction_count = 5
        self.comments_count = 2

    def _asdict(self):
        return {"id": self.id, "text": self.text}


class FakeIterator:
    def __init__(self):
        self.offset = 0
        self.items = [FakePost(i) for i in range(1, 6)]

    def thaw(self, frozen):
        self.offset = frozen.cursor or 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.offset >= len(self.items):
            raise StopIteration
        item = self.items[self.offset]
        self.offset += 1
        return item

    def freeze(self):
        return FakeFrozen(
            iterator_type="group_timeline",
            query_variables={"groupId": "123"},
            remaining_raw=[],
            cursor=self.offset,
            has_next_page=self.offset < len(self.items),
        )


class FakeGroup:
    id = "123"

    def get_posts(self):
        return FakeIterator()


class FacebookGqlProviderTests(unittest.TestCase):
    def make_provider(self):
        fake = types.SimpleNamespace(
            FrozenPaginatedIterator=FakeFrozen,
            FacebookContext=lambda **kwargs: object(),
        )
        provider = FacebookGqlProvider.__new__(FacebookGqlProvider)
        provider.fgs = fake
        provider._make_group = lambda url: (object(), FakeGroup())
        return provider

    def test_first_page_and_serialized_cursor(self):
        page = self.make_provider().fetch_page("https://www.facebook.com/groups/123", None)
        self.assertEqual([p["id"] for p in page.posts], ["1", "2", "3"])
        self.assertIsNotNone(page.next_cursor)
        self.assertEqual(page.posts[0]["author"]["name"], "Public Author")

    def test_cursor_resumes_without_repeating_posts(self):
        provider = self.make_provider()
        first = provider.fetch_page("https://www.facebook.com/groups/123", None)
        second = provider.fetch_page("https://www.facebook.com/groups/123", first.next_cursor)
        self.assertEqual([p["id"] for p in second.posts], ["4", "5"])
        self.assertIsNone(second.next_cursor)

    def test_cursor_rejects_different_group(self):
        provider = self.make_provider()
        page = provider.fetch_page("https://www.facebook.com/groups/123", None)
        provider._make_group = lambda url: (object(), types.SimpleNamespace(
            id="999", get_posts=lambda: FakeIterator()
        ))
        with self.assertRaisesRegex(RuntimeError, "different group"):
            provider.fetch_page("https://www.facebook.com/groups/999", page.next_cursor)

    def test_share_link_http_400_explains_canonical_url_requirement(self):
        import requests
        response = requests.Response()
        response.status_code = 400
        response.url = "https://www.facebook.com/share/g/example/"
        with patch("providers.facebook_gql.requests.get", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "HTTP 400") as raised:
                FacebookGqlProvider._group_reference("https://www.facebook.com/share/g/example/")
        self.assertIn("canonical public group URL", str(raised.exception))
        self.assertIn(response.url, str(raised.exception))

    def test_resolved_canonical_group_url_returns_group_name(self):
        import requests
        response = requests.Response()
        response.status_code = 200
        response.url = "https://www.facebook.com/groups/public-market-123/"
        with patch("providers.facebook_gql.requests.get", return_value=response):
            result = FacebookGqlProvider._group_reference("https://www.facebook.com/share/g/example/")
        self.assertEqual(result, "public-market-123")

    def test_unresolved_share_link_reports_final_url(self):
        import requests
        response = requests.Response()
        response.status_code = 200
        response.url = "https://www.facebook.com/login/"
        with patch("providers.facebook_gql.requests.get", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "no group ID could be extracted"):
                FacebookGqlProvider._group_reference("https://www.facebook.com/share/g/example/")

    def test_extracts_group_id_from_login_next_redirect(self):
        import requests
        response = requests.Response()
        response.status_code = 200
        response.url = (
            "https://www.facebook.com/login/?next="
            "https%3A%2F%2Fwww.facebook.com%2Fgroups%2F3451422221599852%2F"
        )
        with patch("providers.facebook_gql.requests.get", return_value=response):
            result = FacebookGqlProvider._group_reference("https://www.facebook.com/share/g/example/")
        self.assertEqual(result, "3451422221599852")


if __name__ == "__main__":
    unittest.main()
