"""Server-side Supabase REST client for the collector.

Requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.
The service-role key bypasses RLS: keep it in a backend secret store only.
"""
from __future__ import annotations
import os
from typing import Any
from urllib.parse import quote
from datetime import datetime, timezone
import requests


class SupabaseStore:
    def __init__(self) -> None:
        self.url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        self.key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        self.timeout = int(os.getenv("SUPABASE_TIMEOUT", "30"))
        if not self.url or not self.key:
            raise RuntimeError("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the backend environment.")
        self.session = requests.Session()
        self.session.headers.update({
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        self.rest_url = f"{self.url}/rest/v1"

    def _request(self, method: str, table: str, *, params: dict[str, str] | None = None,
                 payload: Any = None, prefer: str | None = None) -> Any:
        headers = {"Prefer": prefer} if prefer else {}
        response = self.session.request(
            method, f"{self.rest_url}/{quote(table)}",
            params=params, json=payload, headers=headers, timeout=self.timeout,
        )
        if not response.ok:
            raise RuntimeError(
                f"Supabase {method} {table} failed ({response.status_code}): {response.text[:1000]}"
            )
        return response.json() if response.content else None

    def list_active_groups(self) -> list[dict[str, Any]]:
        return self._request("GET", "groups", params={
            "select": "id,platform,group_url,name,last_cursor,poll_interval_minutes",
            "is_active": "eq.true", "order": "created_at.asc",
        }) or []

    def upsert_posts(self, group: dict[str, Any], posts: list[dict[str, Any]]) -> int:
        rows = []
        for post in posts:
            external_id = post.get("id") or post.get("post_id")
            if external_id is None:
                continue
            author = post.get("author") if isinstance(post.get("author"), dict) else {}
            media = [{"type": key, "value": post[key]} for key in
                     ("image", "images", "videoDetails", "attachments") if post.get(key)]
            published = post.get("publishTime") or post.get("publish_time") or post.get("creation_time")
            if isinstance(published, (int, float)) or (isinstance(published, str) and published.isdigit()):
                published = datetime.fromtimestamp(float(published), tz=timezone.utc).isoformat()
            elif isinstance(published, str):
                try:
                    published = datetime.fromisoformat(published.replace("Z", "+00:00")).isoformat()
                except ValueError:
                    published = None
            rows.append({
                "platform": group.get("platform") or "facebook",
                "source_group_id": group["id"],
                "external_post_id": str(external_id),
                "post_url": post.get("url") or post.get("post_url"),
                "message": post.get("text") or post.get("message"),
                "author_name": author.get("name"),
                "author_id": str(author.get("id")) if author.get("id") is not None else None,
                "published_at": published,
                "media": media,
                "reaction_count": post.get("reactionCount"),
                "comment_count": post.get("commentCount"),
                "raw_data": post,
            })
        if not rows:
            return 0
        result = self._request("POST", "posts",
            params={"on_conflict": "platform,source_group_id,external_post_id"}, payload=rows,
            prefer="resolution=merge-duplicates,return=representation")
        return len(result or [])

    def update_group_state(self, group_id: str, *, cursor: str | None,
                           status: str, error: str | None = None) -> None:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        values: dict[str, Any] = {
            "last_cursor": cursor, "last_attempt_at": now,
            "last_status": status, "last_error": error, "updated_at": now,
        }
        if status == "ok":
            values["last_success_at"] = now
        self._request("PATCH", "groups", params={"id": f"eq.{group_id}"},
                      payload=values, prefer="return=minimal")

    def start_run(self, group_id: str) -> str:
        result = self._request("POST", "collection_runs",
            payload={"source_group_id": group_id, "status": "running"},
            prefer="return=representation")
        if not result:
            raise RuntimeError("Supabase did not return a collection run ID.")
        return result[0]["id"]

    def finish_run(self, run_id: str, *, status: str, pages: int,
                   received: int, upserted: int, error: str | None = None) -> None:
        from datetime import datetime, timezone
        self._request("PATCH", "collection_runs", params={"id": f"eq.{run_id}"},
            payload={
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "status": status, "pages_fetched": pages,
                "posts_received": received, "posts_inserted": upserted,
                "error_message": error,
            }, prefer="return=minimal")
