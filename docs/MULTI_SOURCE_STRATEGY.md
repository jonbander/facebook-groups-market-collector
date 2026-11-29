# Multi-source collection strategy

## Non-negotiable design

The collector must not depend on one provider. Storage and post normalization are independent from source adapters. The worker accepts an ordered provider chain and can try the next configured source when the current one fails.

## Source methods

1. **Captured/observed API adapter** — inspect a permitted browser request with [Reverse API Engineer](https://github.com/kalil0321/reverse-api-engineer), document the request and response shape, then configure or implement a dedicated adapter. The tool is an API reverse-engineering assistant, not a ready-made Facebook group collector. Do not bypass authentication, access controls, rate limits or platform restrictions.
2. **ScrapeCreators adapter** — currently implemented as a temporary fallback, not the architecture's only source.
3. **Official/authorized API adapter** — a future adapter for Meta-approved access or another authorized source that supports the required group data.
4. **Additional provider adapters** — can be added independently without changing storage, admin panel or marketplace application.

## Current code status

- providers/base.py: common provider contract.
- providers/scrapecreators.py: wraps the existing tested connector.
- providers/captured_api.py: configurable adapter for a documented API endpoint and response shape. It is not active until a real permitted endpoint and correct response paths are configured.
- providers/registry.py: ordered provider chain, configured with COLLECTION_PROVIDERS.
- The default chain is facebook_gql,scrapecreators. captured_api is opt-in only after a permitted endpoint and exact response schema are configured.

## Configuration

COLLECTION_PROVIDERS=facebook_gql,scrapecreators

For a captured API, configure only after inspecting and verifying the exact request: CAPTURED_API_ENDPOINT, CAPTURED_API_METHOD, CAPTURED_API_BEARER_TOKEN, CAPTURED_API_POSTS_PATH, CAPTURED_API_CURSOR_PATH, CAPTURED_API_GROUP_PARAM and CAPTURED_API_CURSOR_PARAM.

The generic adapter supports query parameters and optional bearer authentication. If the observed request requires cookies, custom headers, a POST body, signatures or another protocol, implement a dedicated adapter instead of copying session secrets into generic configuration.

## Fallback behavior and limitations

- Providers are tried in configured order when starting a collection or when no provider cursor has been established.
- The next provider is attempted after a request/response failure.
- Cursor formats may differ between providers. A cursor produced by one provider may not be valid for another. Before enabling cross-provider failover on a live group, provider-specific cursors must be namespaced or reset safely. The current runner does not yet persist provider-specific cursors; use a single stable provider per group until cursor isolation is implemented.
- A successful empty page is treated as a successful response, not a failure.
- Multiple providers are not yet all operational: captured_api needs a verified endpoint/schema; the official adapter needs approved access.
- No source can guarantee continuous access to Facebook public groups. Respect platform/provider terms, privacy requirements, rate limits and technical access restrictions.

## Supabase safety

This architecture work changes only the GitHub repository. It does not connect to, migrate, query, or modify any Supabase project.


## Implemented open-source GraphQL provider

- `providers/facebook_gql.py` wraps the MIT-licensed `facebook-gql-scraper` package (upstream: https://github.com/XD-MHLOO/facebook-gql-scraper).
- Uses its documented `FacebookContext()`, `Group.from_group_id/from_groupname`, `Group.get_posts()` and frozen iterator pagination API.
- Anonymous mode only. No Facebook cookies, account passwords, proxy rotation or private-group support are implemented.
- Upstream documentation states anonymous mode is limited to public data and strict rate limits; results may be incomplete.
- The adapter resolves canonical /groups/{id-or-name} URLs; share links are expanded to a canonical group URL first.
- Cursor state is serialized per group and wrapped by the provider registry. Cursor tokens are not transferred across providers.
- Package license: MIT. Upstream may change API/schema; keep pinned/tested releases and run integration checks before deployment.

## Candidates intentionally not bundled

- `MEOMcGill/fbscrape`: technically supports GroupTimeline and hybrid GraphQL replay, but its PolyForm Noncommercial 1.0.0 license is incompatible with assuming reuse in a commercial marketplace. Do not vendor or install it unless the project obtains a compatible license.
- `mohdtalal3/facebook_post_comment_scraper`: MIT-licensed self-hosted Flask app with a separate job/storage/UI stack and optional authenticated sessions. It is not a clean drop-in provider API; evaluate as an isolated service only if needed.
- `FaustRen/facebook-graphql-scraper`: legacy Selenium project; README examples focus on user timelines and login support is described as under maintenance. Not selected as a production provider.
- Reverse API Engineer is a discovery/code-generation tool, not a Facebook data source itself.
