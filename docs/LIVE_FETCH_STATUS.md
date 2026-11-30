# Live Facebook group collection status

Last verified: 2026-11-30

## Result

**Live collection is not yet verified. No posts were collected in the live test.**

The configured `groups.txt` contains six Facebook short links in the form `https://www.facebook.com/share/g/<code>/`. The live GitHub Actions test using `facebook_gql` attempted all six groups. The first run reported 0 successful groups, 6 failed groups, 0 received posts, and 0 unique post IDs.

## Evidence and diagnosis

- The `facebook-gql-scraper` dependency installed successfully in GitHub Actions.
- The provider unit tests and repository CI passed after adding explicit link-resolution error handling.
- A separate live redirect diagnostic tried the six links on `www.facebook.com`, `m.facebook.com`, and `mbasic.facebook.com`. All returned HTTP 400, remained on the original `/share/g/` URL, and exposed no canonical `/groups/{id-or-name}` URL.
- Firecrawl reports that Facebook is not a supported scraping site.
- The Box machine could not be started because its wallet balance is -26 credits; it was not used for this test.

HTTP 400 from the hosted runner does **not** prove that the groups are private or deleted. It proves that this environment cannot resolve the supplied short links to canonical group URLs.

## Required input to complete live verification

Replace the six short share links with canonical public group URLs copied from the address bar after opening each group, in this form:

`https://www.facebook.com/groups/<group-id-or-name>/`

If a group cannot be opened as a public group, it cannot be confirmed as anonymously collectable by the current `facebook_gql` provider.

Once canonical URLs are supplied, rerun the bounded live smoke test and report per-group page count, received posts, unique post IDs, and a small sanitized sample. Do not mark the collection stage complete until at least one real post is returned and validated.

## Data and safety

- No posts were written to SQLite or Supabase during these tests.
- Supabase was not accessed.
- No post sample is available yet because the live collector received zero posts.
