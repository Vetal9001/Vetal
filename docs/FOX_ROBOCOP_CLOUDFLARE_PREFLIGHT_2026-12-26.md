# FOX ROBOCOP — Cloudflare account preflight

Status: draft implementation; read-only gate only.

## Purpose
Before any Workers AI request, ROBOCOP must establish that the account is not on a paid subscription that could create billable overage. This preflight reads the Cloudflare account subscription list using the Billing Read API permission.

## Behavior
- Performs only GET requests to `/accounts/{account_id}/subscriptions`.
- Fails closed if a subscription has a positive price, unknown price/state, malformed response, incomplete pagination, missing credentials, or API error.
- Never logs tokens, account profile PII, raw subscription payloads, or payment details.
- Sends no inference request; performs no write, deployment, plan change, payment change, or account mutation.
- Uses a separate `CLOUDFLARE_BILLING_READ_TOKEN` secret with Account > Billing > Read, plus existing `CLOUDFLARE_ACCOUNT_ID`.

## Important limitation
A PASS means only that the account subscription API returned no positive-price subscriptions in the bounded scan. It is not proof of all billing settings or payment-method state. Therefore it is a prerequisite, not authorization to invoke Workers AI. A separate owner approval and one-request smoke test remain required.

Cloudflare documents Workers AI Free allocation as 10,000 Neurons/day; Free-plan usage beyond the allocation is rejected, while Workers Paid usage above the allocation is billable. The model allowlist and account plan must be reviewed before any live inference request.

## Status vocabulary
- `READ_ONLY_PREFLIGHT_PASS`: bounded billing subscription read passed; no inference call.
- `BLOCKED`: billing state could not be proven safe; no inference call.
