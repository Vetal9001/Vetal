# FOX Approval Gateway — Claude MCP contract (proposal)

**Status:** isolated implementation contract; not deployed, not connected to production, and not an owner-enrolled identity proof.
**Parent:** QB-03 approval hardening PR #19.
**Budget:** 0 EUR. No paid services, paid workers, or automatic account changes.

## 1. Goal

Allow the owner to give instructions to Claude once, then let Claude submit scoped approvals to FOX MEDIA through a remote MCP server. The gateway validates the request and the standing delegation policy; it does not treat arbitrary assistant text as cryptographic proof of a human identity.

The intended flow is:

Owner instruction in Claude → authenticated Claude connector session → MCP tool call → FOX Approval Gateway → policy evaluation → scoped approval record → permitted workflow.

## 2. Important trust distinction

MCP is a tool protocol, not an identity proof. A successful MCP call proves only that the request reached the server through the configured authentication channel. OAuth/client authentication identifies the authorized connector/client and its granted scopes; it does not, by itself, prove that a particular human typed a particular sentence in the current turn.

Therefore the gateway records two distinct principals:

- `actor`: authenticated integration/client identity, e.g. `claude-connector`.
- `owner_intent`: the owner intent asserted by the configured delegation policy and conveyed in the request.

The gateway MUST NOT label the actor as the human owner merely because Claude says so. QB-03 can be marked as *delegated approval with authenticated agent provenance* only after the actual Claude connector authentication and policy tests pass. It must not be described as non-repudiable proof of the human owner's identity unless a separately verified owner-bound credential is added.

## 3. MCP transport and authentication

- Remote MCP over HTTPS using Streamable HTTP.
- Authenticate the connector using the strongest supported first-party OAuth mechanism available to the Claude connector at deployment time. Do not invent a bearer token in source code.
- Validate issuer, audience, signature, expiry, not-before, scopes, and key rotation for every request.
- Require TLS; reject plain HTTP.
- Keep secrets in provider secret storage, never Git, logs, manifests, prompts, or tool results.
- Bind each approval to the authenticated client ID and configured owner principal.
- Rate-limit requests and reject replayed request IDs/nonces.
- If the Claude connector cannot supply verifiable OAuth identity claims, fail closed. Do not silently downgrade to a shared static token.

## 4. MCP tool surface

### `fox_get_approval_policy`

Read-only. Returns policy version, allowed action classes, limits, and the current gateway identity. Never returns secrets or signing keys.

### `fox_submit_approval`

Submits a request for a scoped approval. Required input fields:

- `request_id`: UUID generated once by the caller; unique and replay-protected.
- `owner_principal`: configured owner login, currently `Vetal9001`; must match server configuration.
- `action`: enum, e.g. `merge_draft_pr`, `publish_release`, `deploy_production`, `change_repository_protection`.
- `resource`: exact repository/PR/release/environment identifier.
- `commit_sha`: full immutable commit SHA where applicable.
- `scope`: exact platforms, files, environments, and permitted operation.
- `reason`: concise explanation.
- `expires_at`: short expiry, maximum 15 minutes for one-shot approvals.
- `delegation_policy_version`: version returned by the policy tool.

The server derives `actor` from the authenticated connection. It MUST ignore any caller-supplied actor identity.

### `fox_get_approval_status`

Read-only lookup by request ID. Returns status, policy decision, actor, resource, SHA, timestamps, and audit-record hash. Never returns credentials.

### `fox_revoke_agent`

Revokes the Claude connector's delegated access. This action is idempotent and should be available to the owner through the gateway's provider-native control plane as well as a protected MCP tool. Revocation invalidates existing sessions/tokens as far as the provider supports.

## 5. Standing delegation policy

One-time owner setup creates a narrow delegation policy. This is the mechanism that avoids repeated manual confirmations.

Default policy proposal:

- Automatically allow: read-only repository inspection, tests, documentation changes, isolated feature branches, draft PR creation, rerunning CI.
- Conditionally allow: changes to non-production code in a named repository and approved branch namespace, only with green tests and no paid resources.
- Never implicitly allow: merge to protected/default branch, production deploy, real D1 mutations, Telegram/social publication, account/credential changes, repository security-setting changes, paid services, or spending.
- Deny unknown actions, ambiguous resources, missing SHA, expired approvals, stale policy versions, and any request that expands scope.
- Every permission is bound to the exact action/resource/SHA/scope. No wildcard approval for all future releases.

A high-risk action requires a fresh owner instruction to Claude and a corresponding one-shot scoped request. A general request to "continue" is not sufficient authorization for irreversible or externally visible actions.

## 6. Approval record

The gateway creates a canonical record containing:

`schema_version`, `request_id`, `actor`, `owner_principal`, `action`, `resource`, `commit_sha`, `scope`, `reason`, `policy_version`, `decision`, `issued_at`, `expires_at`, `nonce`, `previous_record_hash`.

Records are append-only and hash chained. The gateway signs records using a server-side signing key held in secret storage. The signature proves the gateway issued the record; it does not convert an agent assertion into proof of the human's private-key possession.

## 7. Fail-closed validation

Reject if any of the following is true:

- authentication missing/invalid/expired or wrong audience/issuer;
- missing required scope;
- owner principal differs from configured owner;
- action/resource/SHA/scope absent or malformed;
- request ID or nonce already used;
- request expired or policy version stale;
- action is outside standing delegation;
- commit SHA no longer matches the intended PR head;
- policy/configuration/allowlist integrity cannot be established;
- audit persistence or gateway signature fails.

## 8. Required tests before QB-03 status changes

1. Unauthenticated call rejected.
2. Invalid issuer/audience/signature rejected.
3. Expired and revoked sessions rejected.
4. Caller cannot spoof `actor` or `owner_principal`.
5. Replay of request ID/nonce rejected.
6. Wrong commit SHA or changed PR head rejected.
7. Scope escalation (e.g. draft PR → production deploy) rejected.
8. Policy version rollback rejected.
9. Duplicate requests are idempotent and do not execute twice.
10. Audit-chain tampering detected.
11. Secret values never appear in logs or MCP responses.
12. Provider-native revocation stops future calls.

## 9. Deployment gates

This PR is contract-only. Do not deploy a Worker, create OAuth applications, change Cloudflare settings, register Claude connectors, create secrets, or touch production automatically. Those require a separate deployment/setup step and must remain within the 0 EUR budget.

Before implementation can be called operational, verify Claude's actual remote MCP OAuth capabilities and the exact identity claims available to the connector. If those claims cannot be verified, keep the gateway in staging and label the result accurately as authenticated integration provenance, not verified human identity.
