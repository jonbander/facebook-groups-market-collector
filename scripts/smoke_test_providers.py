"""Run a one-page smoke test against configured providers for one public group.

This script prints only counts and provider errors; it never prints post text,
author names, or other personal post content.
"""
from __future__ import annotations

import argparse
import os
from providers.facebook_gql import FacebookGqlProvider
from providers.captured_api import CapturedApiProvider
from providers.scrapecreators import ScrapeCreatorsProvider


FACTORIES = {
    "facebook_gql": FacebookGqlProvider,
    "captured_api": CapturedApiProvider,
    "scrapecreators": ScrapeCreatorsProvider,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group-url", required=True)
    parser.add_argument("--providers", default=os.getenv(
        "COLLECTION_PROVIDERS", "facebook_gql,captured_api,scrapecreators"
    ))
    args = parser.parse_args()
    failures = 0
    for name in [x.strip().lower() for x in args.providers.split(",") if x.strip()]:
        factory = FACTORIES.get(name)
        if factory is None:
            print(f"{name}: SKIP (unknown provider)")
            failures += 1
            continue
        try:
            provider = factory()
            page = provider.fetch_page(args.group_url, None)
            ids = [p.get("id") for p in page.posts if p.get("id")]
            print(
                f"{name}: OK posts={len(page.posts)} unique_ids={len(set(ids))} "
                f"has_next={bool(page.next_cursor)}"
            )
        except Exception as exc:
            failures += 1
            print(f"{name}: FAIL {type(exc).__name__}: {str(exc)[:300]}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
