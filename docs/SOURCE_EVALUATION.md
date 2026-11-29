# Source evaluation register

This file distinguishes a source that is integrated from one merely discovered in research. "CI-tested" means adapter behavior and pagination were tested with controlled fixtures; it does not mean Facebook accepted a live request from this deployment.

| Source / project | Technical path | License / access | Decision | Current evidence |
|---|---|---|---|---|
| facebook-gql-scraper (XD-MHLOO) | Direct Facebook GraphQL; anonymous public mode; iterator cursor | MIT; anonymous access is rate-limited and may be incomplete | **Integrated as `facebook_gql` primary adapter** | Install/import, compile, mocked pagination/resume and provider registry pass GitHub Actions. No live group request yet. |
| ScrapeCreators | Hosted REST API | API key and provider quota | **Integrated as fallback adapter** | Previously tested against all six supplied groups at API level; this deployment has not rerun it because no key is configured here. |
| Captured API / Reverse API Engineer | A documented request captured from an allowed browser session | Depends on the exact endpoint, authorization and platform/provider terms | **Generic configurable adapter integrated; endpoint not configured** | No real endpoint/schema supplied or live-tested. Reverse API Engineer is a discovery tool, not itself a post source. |
| SocialAPIs | Hosted REST API for Facebook group posts | Provider account/key and plan limits | Candidate; not configured | Exact credentials and current request/response contract must be verified before adding a named adapter. |
| ScrapeBadger | Hosted REST API for Facebook group posts | Provider account/key and plan limits | Candidate; not configured | Exact credentials and current request/response contract must be verified before adding a named adapter. |
| Apify Facebook group actors | Hosted actor/task API; actor implementation varies | Actor-specific pricing, token and terms | Candidate; not configured | Different actors may use the same underlying collection method; validate actor, public-group support, pagination and data license before selection. |
| MEOMcGill/fbscrape | Camoufox browser sessions, captured GraphQL replay, GroupTimeline pagination | PolyForm Noncommercial 1.0.0 | **Not bundled** | Technically capable, but license is not suitable to assume reuse in a marketplace product. Obtain separate commercial permission first. |
| mohdtalal3/facebook_post_comment_scraper | Self-hosted Flask application; GraphQL, optional browser session/cURL, proxy settings | MIT | **Not bundled as an in-process adapter** | Useful standalone project, but has its own job manager, storage, UI and configuration. No documented stable external API contract for our worker. Could be evaluated later as a separately isolated service. |
| FaustRen/facebook-graphql-scraper | Selenium / GraphQL | License and current compatibility require further review | Not selected | README examples center on user timelines; Facebook login described as under maintenance. Not a verified group-feed production connector. |
| Meta Content Library API | Official controlled research API | Research eligibility and controlled environment; restrictions on data export | Not suitable for this marketplace database | Not a general-purpose public-group feed API for exporting into our app's production database. |

## Current source chain

Default order:
1. `facebook_gql`
2. `captured_api` (skipped until a real endpoint is configured)
3. `scrapecreators` (requires `SCRAPE_CREATORS_API_KEY`)

The provider registry pins every pagination cursor to its originating provider. If a cursor exists, the runner will not pass it to a different provider. This intentionally favors correct pagination and no accidental cursor mixing over a dangerous cross-provider retry.

## Live verification still required

- Run one anonymous first-page smoke test against a user-supplied public group, without collecting private-group content or logging post bodies.
- Run ScrapeCreators with the operator's API key and compare the same group.
- Obtain and verify a SocialAPIs or ScrapeBadger account/API contract before adding those services.
- Record per-source availability, unique post IDs, fields populated, cursor behavior, errors and rate-limit behavior.
- Never put Facebook session cookies, API keys or Supabase service-role keys in Git.

## References

- https://github.com/XD-MHLOO/facebook-gql-scraper
- https://github.com/MEOMcGill/fbscrape
- https://github.com/mohdtalal3/facebook_post_comment_scraper
- https://github.com/FaustRen/facebook-graphql-scraper
- https://github.com/kalil0321/reverse-api-engineer
- https://scrapecreators.com/facebook-api
- https://socialapis.io/api-sources/facebook-group-posts
- https://docs.scrapebadger.com/api-reference/endpoint/facebook/get-group
- https://developers.facebook.com/documentation/meta-content-library/


## Safe one-page smoke test

Run `python scripts/smoke_test_providers.py --group-url <canonical-public-group-url>` to test every configured provider independently. It requests only the first page, prints aggregate counts only, and does not write to either database. Set provider credentials in environment variables, not in repository files.
