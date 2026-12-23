# FOX Approval Gateway

Status: GitHub OAuth adaptation in an isolated branch. Not deployed, not connected to Claude, and not authorized to execute downstream actions.

## Architecture

- `auth/`: Cloudflare Workers OAuth authorization server for Claude, with GitHub OAuth used only to authenticate the owner.
- `mcp/`: remote MCP resource server and scoped approval tools.
- `shared/policy.ts`: deterministic standing-delegation policy.
- `mcp/src/ledger.ts`: single Durable Object ledger with transactional request-ID idempotency and a hash-linked audit sequence.
- `tests/`: policy regression tests.

The owner signs in through GitHub OAuth. The callback exchanges the one-time authorization code, fetches `GET https://api.github.com/user`, and compares both the immutable numeric GitHub user ID and the configured login. The GitHub access token is used only for that identity lookup and is never persisted. A random opaque owner session is stored in KV for 8 hours; the cookie is HttpOnly, Secure, SameSite=Lax and host-only. OAuth state is single-use and expires after 10 minutes. Claude's separate OAuth authorization and consent flow remains on this Worker and uses the verified GitHub identity as its subject.

GitHub OAuth proves that the configured GitHub account completed the sign-in flow. It does not prove that the human typed each individual Claude instruction. The gateway therefore treats Claude as the delegated actor and enforces the standing policy below.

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

The gateway's application-level revoke flag blocks future tool operations for the revoked OAuth client. For complete credential revocation, also disconnect the connector in Claude and revoke its OAuth grant through the authorization service. Owner sessions can be invalidated by deleting the `owner-session:` KV entries or waiting for their 8-hour expiry; rotating the GitHub OAuth client secret also prevents new sign-ins.

## Required account configuration (not performed by this PR)

1. Create a GitHub OAuth App at [GitHub Developer settings](https://github.com/settings/developers). Set the callback URL to `https://fox-approval-auth.xvetal9001x.workers.dev/github/callback` once deployed. Request only the `read:user` scope. Record the Client ID and store the Client Secret as a Cloudflare Worker secret; never commit it.
2. Configure `GITHUB_CLIENT_ID`, `OWNER_GITHUB_ID`, and `OWNER_GITHUB_LOGIN` in `auth/wrangler.toml`. The numeric GitHub ID must be confirmed from the authenticated `Vetal9001` GitHub account; do not infer it from the login.
3. Create a KV namespace for `OAUTH_KV` and place its namespace ID in `auth/wrangler.toml`. KV and Workers usage must remain within the account's free allocations; stop if Cloudflare requires payment or an upgrade.
4. Set `GITHUB_CLIENT_SECRET` and `CONSENT_SECRET` as Worker secrets. Use unique random values of at least 32 characters. Never commit secrets or send them in chat.
5. Set the exact Worker origins in both Wrangler configs. The OAuth issuer, MCP resource URL, service binding and callback URL must match the deployed hostnames.
6. Deploy the auth Worker first, then the MCP Worker. Do not configure Cloudflare Access; this version does not depend on Zero Trust or an Access subscription.
7. In Claude, add a custom connector using the MCP HTTPS URL and OAuth. On first authorization, the browser redirects to GitHub for owner sign-in, then returns to the Claude consent page. Approve only `mcp:read` and `mcp:write` after reviewing the consent.
8. Run login, wrong-account denial, state-replay denial, session-expiry, connector-revocation, and policy regression tests before enabling any downstream executor.

No Worker deployment, KV creation, GitHub OAuth App, credential, secret, production operation, or spending is performed by this repository change.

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
