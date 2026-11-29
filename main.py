#!/usr/bin/env python3
"""Collect public Facebook group posts through the ScrapeCreators API."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DB_PATH = ROOT / "collector.db"
GROUPS_PATH = ROOT / "groups.txt"
API_URL = os.getenv(
    "API_BASE_URL",
    "https://api.scrapecreators.com/v1/facebook/group/posts",
)
API_KEY = os.getenv("SCRAPE_CREATORS_API_KEY", "").strip()
TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "45"))
DELAY = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))
MAX_RETRIES = max(0, int(os.getenv("REQUEST_MAX_RETRIES", "3")))
RETRY_BACKOFF = max(0.0, float(os.getenv("REQUEST_RETRY_BACKOFF_SECONDS", "2")))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            post_id TEXT PRIMARY KEY,
            group_url TEXT NOT NULL,
            post_url TEXT,
            publish_time TEXT,
            author_name TEXT,
            text TEXT,
            raw_json TEXT NOT NULL,
            first_seen_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS group_state (
            group_url TEXT PRIMARY KEY,
            cursor TEXT,
            last_run_at TEXT,
            last_status TEXT,
            last_error TEXT
        )
    """)
    conn.commit()
    return conn


def read_groups() -> list[str]:
    if not GROUPS_PATH.exists():
        return []
    return [
        line.strip() for line in GROUPS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def extract_posts(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None]:
    """Normalize current and older provider response envelopes."""
    if not isinstance(payload, dict):
        raise RuntimeError("Unexpected API response: JSON object expected")

    candidates: list[dict[str, Any]] = [payload]
    data = payload.get("data")
    if isinstance(data, dict):
        candidates.append(data)
        nested = data.get("data")
        if isinstance(nested, dict):
            candidates.append(nested)

    selected: dict[str, Any] | None = None
    posts: Any = None
    for candidate in candidates:
        candidate_posts = candidate.get("posts")
        if candidate_posts is None:
            candidate_posts = candidate.get("items")
        if candidate_posts is not None:
            selected, posts = candidate, candidate_posts
            break
    if selected is None:
        raise RuntimeError("Unexpected API response: missing posts/items list")
    if not isinstance(posts, list):
        raise RuntimeError("Unexpected API response: posts/items is not a list")

    cursor = selected.get("cursor")
    if cursor is None:
        cursor = selected.get("next_cursor") or selected.get("nextCursor")
    if cursor is None and isinstance(selected.get("paging"), dict):
        paging = selected["paging"]
        cursor = paging.get("next_cursor") or paging.get("nextCursor")
    return [post for post in posts if isinstance(post, dict)], (
        str(cursor) if cursor is not None else None
    )


def fetch_page(group_url: str, cursor: str | None) -> tuple[list[dict[str, Any]], str | None]:
    if not API_KEY:
        raise RuntimeError("Missing SCRAPE_CREATORS_API_KEY. Set it in .env.")
    params: dict[str, str] = {"url": group_url, "sort_by": "CHRONOLOGICAL"}
    if cursor:
        params["cursor"] = cursor
    response = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(
                API_URL,
                headers={"x-api-key": API_KEY, "Accept": "application/json"},
                params=params,
                timeout=TIMEOUT,
            )
        except requests.RequestException as exc:
            if attempt >= MAX_RETRIES:
                raise RuntimeError(f"Provider request failed after retries: {exc}") from exc
            wait = min(60.0, RETRY_BACKOFF * (2 ** attempt))
            time.sleep(wait)
            continue

        if response.status_code != 429 and response.status_code < 500:
            break
        if attempt >= MAX_RETRIES:
            break
        retry_after = response.headers.get("Retry-After")
        try:
            wait = max(0.0, float(retry_after)) if retry_after else RETRY_BACKOFF * (2 ** attempt)
        except (TypeError, ValueError):
            wait = RETRY_BACKOFF * (2 ** attempt)
        time.sleep(min(60.0, wait))

    if response is None:
        raise RuntimeError("Provider request failed without a response.")
    if response.status_code == 429:
        raise RuntimeError("Rate limited (HTTP 429) after retries.")
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and payload.get("success") is False:
        raise RuntimeError(f"Provider returned success=false: {payload}")
    return extract_posts(payload)

def save_posts(conn: sqlite3.Connection, group_url: str, posts: list[dict[str, Any]]) -> int:
    inserted = 0
    for post in posts:
        post_id = post.get("id") or post.get("post_id")
        if post_id is None:
            # Do not invent a stable identifier for records without an ID.
            continue
        author = post.get("author") or {}
        if not isinstance(author, dict):
            author = {}
        cursor = conn.execute(
            """INSERT OR IGNORE INTO posts
               (post_id, group_url, post_url, publish_time, author_name, text, raw_json, first_seen_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(post_id), group_url, post.get("url") or post.get("post_url"),
                post.get("publishTime") or post.get("publish_time") or post.get("creation_time"),
                author.get("name"), post.get("text") or post.get("message"),
                json.dumps(post, ensure_ascii=False), utc_now(),
            ),
        )
        inserted += cursor.rowcount
    conn.commit()
    return inserted


def get_cursor(conn: sqlite3.Connection, group_url: str) -> str | None:
    row = conn.execute(
        "SELECT cursor FROM group_state WHERE group_url = ?", (group_url,)
    ).fetchone()
    return row["cursor"] if row else None


def set_state(
    conn: sqlite3.Connection, group_url: str, cursor: str | None,
    status: str, error: str | None = None,
) -> None:
    conn.execute(
        """INSERT INTO group_state(group_url, cursor, last_run_at, last_status, last_error)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(group_url) DO UPDATE SET
             cursor=excluded.cursor, last_run_at=excluded.last_run_at,
             last_status=excluded.last_status, last_error=excluded.last_error""",
        (group_url, cursor, utc_now(), status, error),
    )
    conn.commit()


def collect(args: argparse.Namespace) -> int:
    groups = [args.group] if args.group else read_groups()
    if not groups:
        print("No groups found. Add one URL per line to groups.txt or use --group.")
        return 2
    conn = connect()
    total_new = 0
    failures = 0
    for group_url in groups:
        cursor = None if args.from_start else get_cursor(conn, group_url)
        print(f"\nGroup: {group_url}")
        page_count = 0
        try:
            while args.max_pages is None or page_count < args.max_pages:
                posts, next_cursor = fetch_page(group_url, cursor)
                added = save_posts(conn, group_url, posts)
                total_new += added
                page_count += 1
                print(f"  page {page_count}: received {len(posts)}, new {added}")
                set_state(conn, group_url, next_cursor, "ok")
                if not next_cursor or next_cursor == cursor or not posts:
                    print("  pagination finished (no new cursor or no posts)")
                    break
                cursor = next_cursor
                if DELAY > 0:
                    time.sleep(DELAY)
            else:
                set_state(conn, group_url, cursor, "paused")
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            failures += 1
            set_state(conn, group_url, cursor, "error", str(exc))
            print(f"  ERROR: {exc}", file=sys.stderr)
    print(f"\nDone. New posts saved: {total_new}; failed groups: {failures}")
    conn.close()
    return 1 if failures else 0


def export_data(args: argparse.Namespace) -> int:
    conn = connect()
    rows = conn.execute(
        "SELECT post_id, group_url, post_url, publish_time, author_name, text, raw_json, first_seen_at "
        "FROM posts ORDER BY publish_time DESC"
    ).fetchall()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    records = [dict(row) for row in rows]
    if args.format == "json":
        output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with output.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()) if records else [
                "post_id", "group_url", "post_url", "publish_time",
                "author_name", "text", "raw_json", "first_seen_at"
            ])
            writer.writeheader()
            writer.writerows(records)
    conn.close()
    print(f"Exported {len(records)} posts to {output}")
    return 0


def stats(_: argparse.Namespace) -> int:
    conn = connect()
    count = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    groups = conn.execute(
        "SELECT group_url, last_run_at, last_status, last_error FROM group_state ORDER BY group_url"
    ).fetchall()
    print(f"Stored posts: {count}")
    for row in groups:
        print(f"- {row['group_url']} | {row['last_status']} | {row['last_run_at']}")
        if row["last_error"]:
            print(f"  last error: {row['last_error']}")
    conn.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect public Facebook group posts.")
    sub = parser.add_subparsers(dest="command", required=True)
    collect_parser = sub.add_parser("collect", help="Fetch posts and save them to SQLite.")
    collect_parser.add_argument("--group", help="Collect only this group URL.")
    collect_parser.add_argument("--max-pages", type=int, help="Maximum API pages per group.")
    collect_parser.add_argument("--from-start", action="store_true", help="Ignore saved cursors.")
    collect_parser.set_defaults(func=collect)
    export_parser = sub.add_parser("export", help="Export stored posts.")
    export_parser.add_argument("--format", choices=("json", "csv"), default="json")
    export_parser.add_argument("--output", default="posts.json")
    export_parser.set_defaults(func=export_data)
    stats_parser = sub.add_parser("stats", help="Show collection statistics.")
    stats_parser.set_defaults(func=stats)
    return parser


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(args.func(args))
