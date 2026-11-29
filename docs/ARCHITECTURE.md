# Architecture

## Goal
A multi-group collector that accepts new Facebook group URLs without code changes, stores posts centrally, and serves a future admin panel and marketplace application.

## Components
1. **GitHub repository** — source code, migrations, tests and deployment definitions. It is not the production database or an always-on worker by itself.
2. **Collector worker** — reads active groups, calls a configured source adapter, normalizes records and upserts them.
3. **Supabase PostgreSQL** — stores groups, posts and collection-run history.
4. **Future admin panel** — authenticated management of groups, polling intervals, pause/resume and collection status.
5. **Future marketplace app** — reads published posts through Supabase's public read policy or a controlled API.

## Current implementation status
- Existing ScrapeCreators connector is still the only implemented Facebook post source. It is temporary, not required by the storage design.
- The Supabase migration creates the database structure and seeds the six current group URLs.
- supabase_store.py provides server-side REST operations.
- supabase_runner.py reads active groups from Supabase and writes posts and run status there.
- The collector is not yet deployed or running on a schedule.
- A replacement source adapter must be implemented and tested before claiming independent/free Facebook collection.

## Security
- SUPABASE_SERVICE_ROLE_KEY is server-only. Never place it in browser JavaScript, a public app bundle, a GitHub commit, or screenshots.
- The future user app should use the Supabase anon/publishable key and rely on RLS.
- Group management and writes must go through an authenticated admin backend. Do not add public write policies.
- Keep provider API keys in deployment secrets.

## Supabase setup (later)
1. Apply the SQL migration in the Supabase SQL Editor.
2. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the worker's secret environment.
3. Set the selected provider's secret (currently SCRAPE_CREATORS_API_KEY).
4. Run python supabase_runner.py --max-pages 1 as a smoke test.
5. Verify rows in groups, posts, and collection_runs before enabling a schedule.

## Collection semantics
- Group URLs are data rows, not hard-coded source code.
- Post identity is (platform, external_post_id) to avoid duplicates across repeated collection runs.
- Raw source payloads are retained in raw_data for later normalization improvements.
- Media metadata is retained as JSON; downloading media binaries is a separate future feature.
- last_cursor is persisted per group. Provider pagination behavior must be tested; a cursor can expire or become invalid.
- posts_inserted currently records rows returned by the upsert endpoint; because upsert can update conflicts, it is not guaranteed to equal strictly new posts.

## Facebook access caveat
Public group visibility does not guarantee unrestricted automated access. A source adapter must comply with Meta terms, privacy requirements, rate limits and the provider's terms. Do not bypass login controls, access restrictions or technical protections.


## Multi-source collection
- Provider adapters live in providers/ and implement one shared contract.
- The Supabase runner uses the ordered provider chain configured by COLLECTION_PROVIDERS.
- Captured API requests discovered with Reverse API Engineer can be configured through the captured_api adapter only after their legality and response format are verified.
- Pagination cursors are wrapped with the provider name. A cursor is never passed to a different provider, preventing incompatible pagination tokens from being mixed.
- ScrapeCreators remains one temporary source; additional authorized adapters can be added without changing database storage.
