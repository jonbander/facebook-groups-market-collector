# Facebook Groups Market Collector

A modular collector project for a future Facebook-groups marketplace. Group URLs are stored as database records, not hard-coded into the application. The target architecture separates collection, storage, administration and the user-facing marketplace.

## Repository role

GitHub stores the source code, migrations, tests and deployment configuration. It is not the live database and does not run a permanent background worker by itself.

## Current modules

- `main.py`: existing ScrapeCreators test connector and local SQLite collector.
- `providers/`: multi-source provider contract, anonymous Facebook GraphQL adapter, captured-API adapter and ScrapeCreators adapter.
- `docs/MULTI_SOURCE_STRATEGY.md`: source diversity, fallback and cursor-isolation rules.
- `docs/SOURCE_EVALUATION.md`: evaluated projects/providers, licensing decisions and verified test status.
- `supabase_store.py`: server-side Supabase REST storage adapter.
- `supabase_runner.py`: reads active groups from Supabase, collects pages through the current connector and saves posts/run status to Supabase.
- `supabase/migrations/`: database schema and initial six group records.
- `docs/ARCHITECTURE.md`: architecture, security and deployment notes.

## Supabase database

The project is prepared for the Supabase project:

`https://supabase.com/dashboard/project/kzalrcrrofafxgmjqder`

The migration is at `supabase/migrations/202611290001_initial_schema.sql`. It creates:

- `groups`: group URLs, active status, polling interval and cursor state.
- `posts`: normalized post fields, media metadata and original provider payload.
- `collection_runs`: collection history, page counts and errors.

The migration seeds the six group URLs currently in `groups.txt`. It does not create the admin page or change your Supabase project until you explicitly run the SQL migration.

## Configuration

Copy `.env.example` to `.env` for local testing and fill in secrets locally:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY` (server-only; never put this in a browser or GitHub)
- `COLLECTION_PROVIDERS` (ordered provider list; default: captured_api,scrapecreators)
- `CAPTURED_API_ENDPOINT` and related settings, only after verifying a permitted API request
- `SCRAPE_CREATORS_API_KEY` (temporary provider connector)
- Optional timeout and delay settings.

Never commit `.env`, API keys, service-role keys, or database passwords. For deployment, add them as the hosting provider's encrypted secrets.

## Local run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python supabase_runner.py --max-pages 1
```

This command requires the migration to have been applied and valid backend secrets. Do not run it against production until the configuration has been checked.

## Important current limitations

1. The anonymous `facebook_gql` adapter uses the MIT-licensed `facebook-gql-scraper` package and is restricted to public content available without login. It has not yet been live-tested against the six configured groups. ScrapeCreators is the previously tested provider. The captured API adapter requires a verified permitted endpoint and response schema before it can collect real posts.
2. The Supabase runner has been added to the repository but has not yet been executed against your project. No database migration has been applied and no data has been written to Supabase.
3. No recurring worker or admin page has been deployed yet.
4. Supabase upsert response counts are not a guaranteed count of brand-new rows; they include rows returned by the upsert operation.
5. The GraphQL adapter page batch size is configurable (3 by default, capped at 25); larger values need live rate-limit and completeness testing.
6. Public group visibility does not guarantee unrestricted automated access. Respect Meta/provider terms, privacy and rate limits; do not bypass login or technical access controls.

## Intended next stages

1. Implement and verify an independent, replaceable source adapter.
2. Apply the Supabase migration and test one group end-to-end.
3. Add a scheduled worker with per-group intervals, retry/backoff and run monitoring.
4. Build an authenticated admin panel to add, pause, edit and remove groups.
5. Build the marketplace application using the published-post read interface.


### Test collection sources against a public group

After configuring any required provider API keys in the environment (never commit them), run:

```bash
python scripts/smoke_test_providers.py --group-url "https://www.facebook.com/groups/GROUP_ID/"
```

The smoke test makes one first-page request per configured provider and prints only counts/status, not post text or author data. It does not write to SQLite or Supabase.
