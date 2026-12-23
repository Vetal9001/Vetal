# FOX Approval Gateway

Status: implementation in an isolated branch. Not deployed, not connected to Claude, and not authorized to execute downstream actions.

## Architecture

- `auth/`: Cloudflare Workers OAuth authorization server.
- `mcp/`: remote MCP resource server and scoped approval tools.
- `shared/policy.ts`: deterministic standing-delegation policy.
- `mcp/src/ledger.ts`: single Durable Object ledger with transactional request-ID idempotency and a hash-linked audit sequence.
- `tests/`: policy regression tests.

Claude connects to the HTTPS `/mcp` endpoint using its published OAuth client identity. The OAuth authorization server accepts an owner identity only after Cloudflare Access JWT verification against the configured team issuer, application audience, and exact owner email. The owner sees a client-and-scope consent screen; a remembered consent is limited to that client, redirect URI, resource, subject, and previously granted scopes.

## Current delegation boundary

Automatically eligible for short-lived, resource-bound approval:

- read-only repository inspection;
- running tests;
- documentation changes;
- isolated branches under `claude/fox-*`;
- draft pull requests;
- CI reruns.

Always denied by the standing policy:

- merging;
- production deployment;
- production D1 mutations;
- Telegram/social publishing;
- credential or account changes;
- repository security-setting changes;
- paid services or spending;
- unknown actions, repositories, environments, stale policy versions, malformed SHAs, and branch names outside the allowlist.

Every approval expires after 15 minutes. A request ID is idempotent and cannot be reused with different content. The actor is recorded as the OAuth client ID; the owner principal comes from the authenticated authorization-server session, never from a caller-supplied actor field.

## Important enforcement boundary

This service issues approval records; it does **not** itself call GitHub, publish posts, deploy Workers, or mutate FOX production. A downstream executor must verify the exact approval record, request ID, resource, action, commit SHA, expiry, policy version, and revocation state before it performs an action. Until that enforcement adapter is connected, this gateway is an authenticated approval ledger, not an end-to-end execution lock.

The gateway's application-level revoke flag blocks future tool operations for the revoked OAuth client. For complete credential revocation, also disconnect the connector in Claude and revoke its OAuth grant through the authorization service.

## Required account configuration (not performed by this PR)

1. Deploy both Workers on the account's free `workers.dev` subdomain; a paid plan or custom domain is not required for this layout. In Zero Trust → Access → Applications, create a self-hosted application for the authorization Worker's exact `workers.dev/authorize*` path and restrict it to the owner's exact email. Protect only this authorization path: do not put Access in front of the OAuth token/discovery endpoints or the MCP endpoint. The Worker independently validates the Access JWT issuer and audience. Cloudflare documents path-level Access for `workers.dev` hostnames.
2. Create a free KV namespace for `OAUTH_KV` with `npx wrangler kv namespace create OAUTH_KV --config auth/wrangler.toml`; copy the returned ID into `auth/wrangler.toml`.
3. Set the Worker secrets `CONSENT_SECRET` (at least 32 random characters) and `OWNER_EMAIL` (the exact email allowed by Cloudflare Access) with `npx wrangler secret put CONSENT_SECRET --config auth/wrangler.toml` and `npx wrangler secret put OWNER_EMAIL --config auth/wrangler.toml`. Never commit either value.
4. Replace all `SET_*`, `YOUR_TEAM`, `AUTH_HOSTNAME`, and `MCP_HOSTNAME` placeholders with the account's exact `workers.dev` hostnames. The `ISSUER`, `AUTH_SERVER_URL`, and OAuth resource URL must match exactly.
5. Deploy the authorization Worker first, then the MCP Worker. Confirm both remain within the free plan; stop if Cloudflare requests an upgrade, payment method, or paid resource.
6. In Claude on iPhone, add a custom connector using the MCP HTTPS URL. Select OAuth and Claude's published identity; approve only the requested `mcp:read` and `mcp:write` scopes after checking the consent screen.
7. Run the connection and denial tests before enabling any downstream executor.

No Worker deployment, KV creation, Access application, domain change, OAuth credential, secret, production operation, or spending is performed by this repository change.

## Local checks

From this directory:

```sh
npm install
npm test
npm run typecheck
```

Use Wrangler's generated types for each Worker configuration before treating type-checking as authoritative:

```sh
npx wrangler types --config auth/wrangler.toml
npx wrangler types --config mcp/wrangler.toml
```

The two configs target separate Workers. Do not deploy from CI.
