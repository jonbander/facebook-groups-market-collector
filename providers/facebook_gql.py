"""Anonymous public-group collector powered by the MIT-licensed facebook-gql-scraper.

This adapter only targets public groups accessible without signing in. It does
not accept cookies, credentials, proxy rotation, or private-group access.
"""
from __future__ import annotations

import json
import os
import re
from itertools import islice
from urllib.parse import parse_qs, urlparse

import requests

from providers.base import PostPage


class FacebookGqlProvider:
    name = "facebook_gql"

    def __init__(self) -> None:
        try:
            import facebook_gql_scraper as fgs
        except ImportError as exc:
            raise RuntimeError(
                "Install facebook-gql-scraper from requirements.txt to enable facebook_gql."
            ) from exc
        self.fgs = fgs

    @staticmethod
    def _group_reference(group_url: str) -> str:
        parsed = urlparse(group_url)
        match = re.search(r"/groups/([^/?#]+)", parsed.path, re.IGNORECASE)
        if match:
            return match.group(1)
        # Facebook share/g links are short URLs; resolve only the supplied URL.
        response = requests.get(
            group_url,
            allow_redirects=True,
            timeout=20,
            headers={"User-Agent": "Mozilla/5.0 (compatible; PublicGroupCollector/1.0)"},
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Facebook share-link resolution failed with HTTP {response.status_code}; "
                f"final_url={response.url}. Supply the canonical public group URL "
                "in the form https://www.facebook.com/groups/{id-or-name}/."
            )
        response.raise_for_status()
        final = urlparse(response.url)
        candidate_paths = [final.path]
        # Facebook often redirects public share links to /login/?next=<canonical group URL>.
        # The next parameter identifies the intended group even when the page itself
        # requires authentication; this only resolves the ID and does not bypass login.
        query = parse_qs(final.query)
        for key in ("next", "redirect_uri", "url"):
            for candidate in query.get(key, []):
                candidate_paths.append(urlparse(candidate).path)
        for candidate_path in candidate_paths:
            match = re.search(r"/groups/([^/?#]+)", candidate_path, re.IGNORECASE)
            if match:
                return match.group(1)
        raise RuntimeError(
            f"Facebook returned HTTP {response.status_code} but no group ID could be "
            f"extracted from the share-link redirect (final_url={response.url}). "
            "Supply the group's canonical public URL."
        )

    def _make_group(self, group_url: str):
        reference = self._group_reference(group_url)
        context = self.fgs.FacebookContext(quiet=True)
        if reference.isdigit():
            group = self.fgs.Group.from_group_id(context, group_id=reference)
        else:
            group = self.fgs.Group.from_groupname(context, groupname=reference)
        return context, group

    @staticmethod
    def _post_record(post) -> dict:
        raw = post._asdict() if hasattr(post, "_asdict") else {}
        owner = getattr(post, "owner", None)
        author = None
        if owner is not None:
            author = {
                "id": getattr(owner, "id", None),
                "name": getattr(owner, "display_name", None),
            }
        post_id = getattr(post, "id", None) or raw.get("id")
        return {
            "id": str(post_id) if post_id is not None else None,
            "text": getattr(post, "text", None) or raw.get("text"),
            "url": getattr(post, "url", None) or raw.get("url"),
            "creation_time": getattr(post, "creation_time", None) or raw.get("creation_time"),
            "author": author or {},
            "reactionCount": getattr(post, "reaction_count", None),
            "commentCount": getattr(post, "comments_count", None),
            "source_provider": "facebook_gql",
            "raw": raw,
        }

    def fetch_page(self, group_url: str, cursor: str | None) -> PostPage:
        context, group = self._make_group(group_url)
        iterator = group.get_posts()
        if cursor:
            state = json.loads(cursor)
            if state.get("group_id") != str(group.id):
                raise RuntimeError("Saved GraphQL cursor belongs to a different group.")
            frozen = self.fgs.FrozenPaginatedIterator(
                iterator_type=state["iterator_type"],
                query_variables=state["query_variables"],
                remaining_raw=state["remaining_raw"],
                cursor=state["cursor"],
                has_next_page=state["has_next_page"],
            )
            iterator.thaw(frozen)

        # Bound each request; tune conservatively after live tests and respect rate limits.
        page_size = max(1, min(int(os.getenv("FACEBOOK_GQL_PAGE_SIZE", "3")), 25))
        posts = [self._post_record(post) for post in islice(iterator, page_size)]
        frozen = iterator.freeze()
        next_cursor = None
        if frozen.has_next_page:
            next_cursor = json.dumps({
                "group_id": str(group.id),
                "iterator_type": frozen.iterator_type,
                "query_variables": frozen.query_variables,
                "remaining_raw": frozen.remaining_raw,
                "cursor": frozen.cursor,
                "has_next_page": frozen.has_next_page,
            }, ensure_ascii=False, separators=(",", ":"))
        return PostPage(posts=posts, next_cursor=next_cursor)
