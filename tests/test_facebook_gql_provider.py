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


if __name__ == "__main__":
    unittest.main()
