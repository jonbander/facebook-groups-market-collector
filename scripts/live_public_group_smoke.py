"""Live, read-only smoke test for the six configured public Facebook groups.

No post bodies, author names, credentials, SQLite, or Supabase are accessed.
Retries the same page cursor and follows pagination for a bounded number of pages.
"""
from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from providers.facebook_gql import FacebookGqlProvider


def read_groups(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]



def fetch_with_timeout(provider: FacebookGqlProvider, group_url: str, cursor: str | None, timeout_seconds: int):
    def timed_out(signum, frame):
        raise TimeoutError(f"Facebook provider call exceeded {timeout_seconds}s")

    previous_handler = signal.signal(signal.SIGALRM, timed_out)
    signal.alarm(timeout_seconds)
    try:
        return provider.fetch_page(group_url, cursor)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--groups-file", default="groups.txt")
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--retry-delay", type=float, default=15)
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--attempt-timeout", type=int, default=35)
    args = parser.parse_args()

    groups = read_groups(Path(args.groups_file))
    if not groups:
        print("No group URLs found.")
        return 2

    provider = FacebookGqlProvider()
    total_received = 0
    total_unique = 0
    successful_groups = 0
    failed_groups = 0

    print(f"Groups: {len(groups)} | retries/page: {args.retries} | max pages/group: {args.max_pages} | attempt timeout: {args.attempt_timeout}s")
    for index, group_url in enumerate(groups, 1):
        print(f"\nGROUP {index}/{len(groups)}")
        cursor = None
        seen_ids: set[str] = set()
        received_group = 0
        pages_ok = 0
        group_failed = False

        for page_number in range(1, args.max_pages + 1):
            page = None
            for attempt in range(1, args.retries + 1):
                try:
                    print(f"  page={page_number} attempt={attempt}: requesting...", flush=True)
                    page = fetch_with_timeout(provider, group_url, cursor, args.attempt_timeout)
                    count = len(page.posts)
                    ids = [str(post["id"]) for post in page.posts if post.get("id") is not None]
                    unique_on_page = len(set(ids))
                    print(
                        f"  page={page_number} attempt={attempt}: "
                        f"received={count} ids={unique_on_page} "
                        f"has_next={bool(page.next_cursor)}"
                    )
                    if count == 0 and attempt < args.retries:
                        print("    empty page; retrying once more before treating as end")
                        time.sleep(args.retry_delay)
                        continue
                    break
                except Exception as exc:
                    print(f"  page={page_number} attempt={attempt}: FAIL {type(exc).__name__}: {str(exc)[:220]}")
                    # Link-resolution and HTTP 4xx errors are deterministic; retrying
                    # the same invalid/blocked short URL cannot make it resolvable.
                    message = str(exc).lower()
                    deterministic = (
                        "share-link resolution failed" in message
                        or "did not resolve" in message
                        or "canonical public group url" in message
                    )
                    if attempt < args.retries and not deterministic:
                        time.sleep(args.retry_delay)
                    elif deterministic:
                        break
            if page is None:
                group_failed = True
                break

            pages_ok += 1
            received_group += len(page.posts)
            for post in page.posts:
                post_id = post.get("id")
                if post_id is not None:
                    seen_ids.add(str(post_id))

            if not page.posts or not page.next_cursor or page.next_cursor == cursor:
                break
            cursor = page.next_cursor

        print(
            f"  GROUP RESULT: pages_ok={pages_ok} received={received_group} "
            f"unique_ids={len(seen_ids)} status={'FAIL' if group_failed else 'OK'}"
        )
        total_received += received_group
        total_unique += len(seen_ids)
        if group_failed:
            failed_groups += 1
        else:
            successful_groups += 1

    print("\n=== FINAL TOTAL ===")
    print(f"groups={len(groups)} successful_groups={successful_groups} failed_groups={failed_groups}")
    print(f"posts_received_across_pages={total_received} unique_post_ids={total_unique}")
    print("Note: counts are limited to the configured max pages and may be lower than each group's full history.")
    return 1 if failed_groups else 0


if __name__ == "__main__":
    raise SystemExit(main())
