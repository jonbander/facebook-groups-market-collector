"""Run collection for active groups stored in Supabase.

The storage layer is independent of the source connector. The current
connector is ScrapeCreators and remains temporary until a replacement
source adapter is implemented and tested.
"""
from __future__ import annotations
import argparse
import time
from main import DELAY
from providers.registry import build_provider_chain
from supabase_store import SupabaseStore


def run(max_pages: int | None = None) -> int:
    store = SupabaseStore()
    groups = store.list_active_groups()
    providers = build_provider_chain()
    if not groups:
        print("No active groups configured in Supabase.")
        return 0
    failures = total_received = total_upserted = 0
    for group in groups:
        group_id, group_url = group["id"], group["group_url"]
        cursor = group.get("last_cursor")
        pages = received = upserted = 0
        run_id = store.start_run(group_id)
        print(f"Collecting: {group.get('name') or group_url}")
        try:
            while max_pages is None or pages < max_pages:
                page, source_name = providers.fetch_page(group_url, cursor)
                posts, next_cursor = page.posts, page.next_cursor
                pages += 1
                received += len(posts)
                upserted += store.upsert_posts(group, posts)
                store.update_group_state(group_id, cursor=next_cursor, status="ok")
                print(f"  page {pages}: {len(posts)} received via {source_name}")
                if not posts or not next_cursor or next_cursor == cursor:
                    break
                cursor = next_cursor
                if DELAY > 0:
                    time.sleep(DELAY)
            store.finish_run(run_id, status="ok", pages=pages,
                             received=received, upserted=upserted)
            total_received += received
            total_upserted += upserted
        except Exception as exc:
            failures += 1
            safe_error = str(exc)[:1000]
            try:
                store.update_group_state(group_id, cursor=cursor, status="error", error=safe_error)
                store.finish_run(run_id, status="error", pages=pages,
                                 received=received, upserted=upserted, error=safe_error)
            except Exception as state_exc:
                print(f"  Could not persist failure state: {state_exc}")
            print(f"  ERROR: {safe_error}")
    print(f"Finished. Groups={len(groups)}, received={total_received}, "
          f"upsert responses={total_upserted}, failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect active groups from Supabase.")
    parser.add_argument("--max-pages", type=int, default=None)
    raise SystemExit(run(parser.parse_args().max_pages))
