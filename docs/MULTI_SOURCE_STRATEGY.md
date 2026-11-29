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
- The default chain lists captured_api,scrapecreators; captured_api is skipped as unconfigured, then the existing connector can be used if its key is configured.

## Configuration

COLLECTION_PROVIDERS=captured_api,scrapecreators

For a captured API, configure only after inspecting and verifying the exact request: CAPTURED_API_ENDPOINT, CAPTURED_API_METHOD, CAPTURED_API_BEARER_TOKEN, CAPTURED_API_POSTS_PATH, CAPTURED_API_CURSOR_PATH, CAPTURED_API_GROUP_PARAM and CAPTURED_API_CURSOR_PARAM.

The generic adapter supports query parameters and optional bearer authentication. If the observed request requires cookies, custom headers, a POST body, signatures or another protocol, implement a dedicated adapter instead of copying session secrets into generic configuration.

## Fallback behavior and limitations

- Providers are tried in configured order for each page.
- The next provider is attempted after a request/response failure.
- Cursor formats may differ between providers. A cursor produced by one provider may not be valid for another. Before enabling cross-provider failover on a live group, provider-specific cursors must be namespaced or reset safely. The current runner does not yet persist provider-specific cursors; use a single stable provider per group until cursor isolation is implemented.
- A successful empty page is treated as a successful response, not a failure.
- Multiple providers are not yet all operational: captured_api needs a verified endpoint/schema; the official adapter needs approved access.
- No source can guarantee continuous access to Facebook public groups. Respect platform/provider terms, privacy requirements, rate limits and technical access restrictions.

## Supabase safety

This architecture work changes only the GitHub repository. It does not connect to, migrate, query, or modify any Supabase project.
