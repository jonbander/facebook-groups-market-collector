# Live Facebook group collection status

Last verified: 2026-11-30

## Result

**The live collection stage is not complete: zero real posts were collected.**

The six original `facebook.com/share/g/...` links were resolved to these canonical group IDs and `groups.txt` was normalized to canonical URLs:

- `3451422221599852`
- `864558697743482`
- `545141325507890`
- `269196903732137`
- `173706546510358`
- `3478477702209556`

A parallel GitHub Actions run then tested one live page from each group through the project's actual `facebook_gql` provider, with two attempts per group. All six returned `RateLimitExceededError: Facebook rate limit exceeded.` Each group returned 0 posts and 0 unique post IDs.

## Evidence

- `facebook-gql-scraper` installed successfully in the GitHub runner.
- Provider unit tests and the repository CI pass on the latest verified code.
- The short-link redirect diagnostic exposed the canonical group IDs inside Facebook's `/login/?next=...` redirects. This identifies the groups but does not grant access to their posts.
- The live provider run tested all six canonical IDs. All six were rate-limited; no sample post was returned.
- Firecrawl reports that Facebook is not a supported scraping site.
- The Box machine could not be started because its wallet balance is -26 credits; it was not used.

## Interpretation

The project can now normalize the six group URLs and invoke its Facebook provider, but the current anonymous GitHub-hosted run is being rate-limited by Facebook before any posts are returned. This does **not** prove the groups are private or deleted. It does prove that the current anonymous collection route is not operational from this runner.

## What is needed to complete verification

Run the same provider from a browser/session that is already authorized to view these groups, or configure an approved alternative provider such as ScrapeCreators with its API key supplied through a secret. Do not place keys in GitHub files. Any paid API usage should be explicitly approved before execution.

After an authorized source is available, rerun the six-group smoke test and record per-group counts, unique IDs, pagination behavior, and a small sanitized sample. Do not mark this stage complete until at least one real post has been retrieved and validated.

## Data and safety

- No posts were written to SQLite or Supabase during these tests.
- Supabase was not accessed.
- No sample is available because all six live requests were rate-limited before returning posts.
