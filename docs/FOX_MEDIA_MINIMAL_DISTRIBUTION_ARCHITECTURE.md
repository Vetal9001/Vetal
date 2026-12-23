# FOX MEDIA — Minimal distribution and monetization architecture

**Decision:** minimal platform footprint; monetization is the first business priority; budget remains 0 EUR.
**Status:** implementation proposal in an isolated branch. Nothing here authorizes publication, account connection, spending, or merging.

## Platform scope

1. **YouTube — primary monetization home.** Publish Shorts for discovery and build occasional longer, original documentary episodes/compilations to create a second path to eligible watch hours. Shorts-feed ad revenue requires full YPP eligibility; the lower expanded-YPP tier unlocks selected fan-funding/shopping features, not Shorts-feed ad sharing. Czech Republic is listed as an expanded-YPP country. Current thresholds must be rechecked in YouTube Studio before decisions.
2. **TikTok — discovery channel, not forecast revenue.** Create platform-native edits. Treat Creator Rewards as unavailable/unconfirmed for the account until TikTok Studio itself confirms eligibility in the account's registered country. The program generally requires original videos at least one minute long and substantial audience thresholds; do not build the business case around it.
3. **Instagram Reels — discovery and brand/community channel.** Create native Reels and use the Professional Dashboard to verify actual Gifts/subscription eligibility. Do not forecast payouts until the account shows the feature as available.
4. **Telegram — owned audience and retention hub.** Operate a public DARK TRACE broadcast channel as the canonical Telegram destination, with a linked discussion group for replies, theories, polls, and community moderation. Both are permanent distribution targets in every relevant release plan; the group is not a substitute for the public channel.

**Deferred:** Facebook Reels, Pinterest, Snapchat, X, Reddit, Tumblr. Reconsider only after the first 30 days of usable analytics or a clear monetization case.

## Telegram operating model

- **Public channel = publishing and monetization surface.** Every story batch gets an original Telegram-native post: concise hook, evidence/context, a question or theory prompt, and one relevant link to the full YouTube story or source video. Do not dump raw short-video reposts as the only channel content.
- **Linked discussion group = community and retention surface.** Each substantial channel post opens discussion. Use polls, pinned weekly discussion threads, theory prompts, viewer questions, and moderated follow-ups. Do not treat group members as permission for unsolicited DMs.
- **Cadence:** baseline 1–2 useful channel posts per day only when supported by the production queue; 3–5 group discussion prompts per week; one weekly recap. Quality and moderation capacity override cadence. No filler posting to satisfy a quota.
- **Content loop:** short-form video CTA → public Telegram channel → deeper context / evidence notes / polls → discussion group → follow-up story shaped by audience questions → long-form YouTube episode. Links must be tracked with per-platform UTM tags where available; do not collect personal data unnecessarily.
- **Community safety:** enable admin permissions conservatively, slow mode/anti-spam controls where appropriate, clear rules, no unsolicited promotions, remove scams/impersonation, and keep a human owner escalation path. No automated moderation or member messaging until tested and explicitly authorized.
- **Native adaptation:** Telegram copy must add context or community value. It must not be a verbatim caption pasted from TikTok/Instagram.

## Telegram monetization ladder

1. **Organic audience first (0 EUR):** build a real public channel and discussion group; measure views per post, forwards, reactions, discussion participation, join source, and returning readers. Never buy members or engagement.
2. **Telegram Ads revenue sharing:** Telegram's published creator terms describe a potential 50% share of revenue from sponsored messages in eligible channels. Telegram's announcement specifies public channels with at least 1,000 subscribers; availability and withdrawal depend on current eligibility, territory, and Telegram/Fragment rules. Do not assume the discussion group itself earns this channel ad share.
3. **Stars:** eligible channel owners may monetize individual paid posts and accept Star donations/reactions. Treat this as optional after consistent free value and actual feature availability are verified in the channel settings.
4. **Paid subscriptions:** consider a paid channel tier only after audience demand is demonstrated. Premium content must be genuinely additional (case files, extended research notes, early access, monthly deep dives), not content already promised for free. Use Telegram's native Stars subscription capability only after checking fees, availability, withdrawal, and tax treatment.
5. **Sponsored posts / affiliate offers:** only relevant, clearly disclosed, fact-checked partnerships that fit DARK TRACE. No promotion of scams, dubious investment schemes, or products that undermine trust. Do not forecast sponsor income before actual audience metrics exist.

**No TON speculation or paid Telegram Ads at launch.** Stars/rewards may involve Fragment/TON withdrawal paths and regional restrictions; the project must not rely on crypto conversion as guaranteed cash income. User budget stays 0 EUR.

## Content operating model

One verified research dossier and claim ledger → one master story → distinct platform packages:
- YouTube: Short as discovery entry; longer original episode when the story supports it.
- TikTok: native opening, pacing, captions, and CTA; target duration chosen for story quality, not blindly copied.
- Instagram: native visual sequence and CTA; do not assume an identical export is optimal.
- Telegram channel: editorial post, context, evidence notes, CTA, and community question.
- Telegram group: moderated discussion prompt, poll, and follow-up thread; no duplicated channel feed.

Every package records source dossier ID, script version, asset provenance/licences, edit version, target platform, intended duration, captions/copy, CTA, and QC result.

## Monetization logic

- Primary measurable milestone: qualify for YouTube YPP. Current official thresholds include the expanded tier (500 subscribers, 3 public uploads in 90 days, and either 3,000 eligible public watch hours in 12 months or 3 million eligible Shorts views in 90 days) for selected features; full ad revenue sharing requires 1,000 subscribers and either 4,000 eligible public watch hours in 12 months or 10 million eligible Shorts views in 90 days. Shorts-feed watch time does not count toward the 4,000-hour long-form route. Confirm all details in YouTube Studio and current official policy.
- Telegram is the owned-audience and secondary monetization layer; eligibility and revenue are conditional, never guaranteed.
- TikTok and Instagram are audience acquisition/brand channels until in-account monetization eligibility is verified.
- Track revenue only from actual platform dashboards. No RPM, revenue, eligibility, or growth promises.
- Reassess the platform mix after 30 days and after the first 10 published assets, whichever is later.

## Free automation architecture

- GitHub repository = source of truth for scripts, manifests, tests, workflows, and release records.
- GitHub Actions = validate manifests, run unit tests, package platform-ready assets metadata, and retain review artifacts within available free-tier limits.
- Existing render/QC pipeline = create and inspect exports. A render command or unit-test pass is not proof that an MP4 passed QC.
- FOX TREND RADAR = research and prioritize topics; FOX WATCHDOG = verify asset/gate state; FOX PRODUCTION LINE = prepare platform-native packages.
- No paid APIs, cloud renderers, external schedulers, or paid social-management tools.
- Platform APIs may be added only after their current free access, permissions, quotas, and account eligibility are verified. No scraping behind login, CAPTCHA bypass, or credential sharing.

## Publication safety — hard stop

The default state is **NOT APPROVED**. CI may validate and package content but must never publish, schedule, upload, create posts, or change account settings.

Publication requires a separate owner action for each release batch:
1. Review exact final files and platform-specific copy.
2. Confirm factual/legal/privacy/copyright checks and actual export QC.
3. Explicitly approve the exact manifest/release ID and target platforms in the relevant publishing interface.
4. Any edit to media, copy, target platform, or metadata invalidates that approval and requires a new review.

No environment variable, GitHub label, CI success, agent instruction, or previously approved batch constitutes publication permission. This repository change adds no publishing credentials or publishing API calls.

## Release states

DRAFT → VALIDATED → QC_PASSED → AWAITING_OWNER_APPROVAL → APPROVED_FOR_MANUAL_PUBLISH → PUBLISHED (manual evidence required).

Each asset declares `sha256` and `size_bytes`; the gate reads the file and refuses a missing, empty, changed or symlinked one. An approval also requires an OpenSSH SSHSIG signature over a domain-separated payload containing the release id, exact canonical digest, owner principal, timestamp and exact target-platform list.

1. The owner registers a dedicated Ed25519 SSH signing public key in GitHub **Settings → SSH and GPG keys → New SSH signing key**. The private key remains on the owner's device.
2. The public key is pinned in the protected OpenSSH `allowed_signers` file under principal `Vetal9001`. A fresh enrollment challenge must be signed and verified before this key is trusted.
3. Approve with `python tools/distribution_gate.py release.json --approve --signing-key ~/.ssh/fox_media_owner --owner-identity Vetal9001 --allowed-signers ./allowed_signers`.
4. Keep the printed approval record hash outside the release folder. Right before manual upload, validate with `python tools/distribution_gate.py release.json --allowed-signers ./allowed_signers --expect-record HASH`.

**Trust boundaries.** A typed `approved_by` label alone is rejected. The owner signature is verified against the pinned allowlist; the allowlist itself must be protected by default-branch rules (QB-04). The signature proves possession of the registered private key and binds that approval to the exact release, but does not authorize publication by itself. The gate still stops at APPROVED_FOR_MANUAL_PUBLISH and does not upload or publish anything.

Any missing measurement is UNKNOWN. A failed gate is BLOCKED. A changed media file, manifest, owner principal, target list or approval timestamp invalidates the signed approval.

## Minimum analytics

Weekly per platform: posts, reach/views, average watch time/retention where available, completion rate where available, follows/subscribers gained, profile/channel visits, link clicks where available, comments/saves/shares, eligibility status, and actual revenue. For Telegram also record channel views per post, forwards, reactions, group active participants, poll participation, joins/unsubscribes, and link clicks. Record source dashboard and date. Compare formats by median performance, not one viral outlier.

## Rollout

1. Verify this PR's tests and inspect implementation.
2. Merge only with owner approval.
3. Connect accounts only when user explicitly authorizes each connection.
4. Prepare one pilot batch including YouTube, TikTok, Instagram, Telegram channel, and linked Telegram discussion prompt.
5. QC actual exports and review factual/legal/rights evidence.
6. Owner reviews and manually publishes.
7. Collect 30 days of analytics before expanding platform scope or introducing paid tiers.
