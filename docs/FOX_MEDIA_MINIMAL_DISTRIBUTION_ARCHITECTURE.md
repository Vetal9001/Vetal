# FOX MEDIA — Minimal distribution and monetization architecture

**Decision:** minimal platform footprint; monetization is the first business priority; budget remains 0 EUR.
**Status:** implementation proposal in an isolated branch. Nothing here authorizes publication, account connection, spending, or merging.

## Platform scope

1. **YouTube — primary monetization home.** Publish Shorts for discovery and build occasional longer, original documentary episodes/compilations to create a second path to eligible watch hours. Shorts-feed ad revenue requires full YPP eligibility; the lower expanded-YPP tier unlocks selected fan-funding/shopping features, not Shorts-feed ad sharing. Czech Republic is listed as an expanded-YPP country. Current thresholds must be rechecked in YouTube Studio before decisions.
2. **TikTok — discovery channel, not forecast revenue.** Create platform-native edits. Treat Creator Rewards as unavailable/unconfirmed for the account until TikTok Studio itself confirms eligibility in the account's registered country. The program generally requires original videos at least one minute long and substantial audience thresholds; do not build the business case around it.
3. **Instagram Reels — discovery and brand/community channel.** Create native Reels and use the Professional Dashboard to verify actual Gifts/subscription eligibility. Do not forecast payouts until the account shows the feature as available.

**Deferred:** Facebook Reels, Pinterest, Snapchat, X, Reddit, Tumblr. Reconsider only after the first 30 days of usable analytics or a clear monetization case. Telegram remains an owned-community/distribution surface, not a core platform in this minimal launch.

## Content operating model

One verified research dossier and claim ledger → one master story → distinct platform packages:
- YouTube: Short as discovery entry; longer original episode when the story supports it.
- TikTok: native opening, pacing, captions, and CTA; target duration chosen for story quality, not blindly copied.
- Instagram: native visual sequence and CTA; do not assume an identical export is optimal.

No simple reposts presented as native adaptation. Every package records source dossier ID, script version, asset provenance/licences, edit version, target platform, intended duration, and QC result.

## Monetization logic

- Primary measurable milestone: qualify for YouTube YPP. Current official thresholds include the expanded tier (500 subscribers, 3 public uploads in 90 days, and either 3,000 eligible public watch hours in 12 months or 3 million eligible Shorts views in 90 days) for selected features; full ad revenue sharing requires 1,000 subscribers and either 4,000 eligible public watch hours in 12 months or 10 million eligible Shorts views in 90 days. Shorts-feed watch time does not count toward the 4,000-hour long-form route. Confirm all details in YouTube Studio and current official policy.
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

Any missing measurement is UNKNOWN. A failed gate is BLOCKED. Approval is bound to the exact content manifest digest and target list. This implementation deliberately stops at APPROVED_FOR_MANUAL_PUBLISH; it does not perform the final publish action.

## Minimum analytics

Weekly per platform: posts, reach/views, average watch time/retention where available, completion rate where available, follows/subscribers gained, profile/channel visits, link clicks where available, comments/saves/shares, eligibility status, and actual revenue. Record source dashboard and date. Compare formats by median performance, not one viral outlier.

## Rollout

1. Verify this PR's tests and inspect implementation.
2. Merge only with owner approval.
3. Connect accounts only when user explicitly authorizes each connection.
4. Prepare one pilot batch; QC actual exports.
5. Owner reviews and manually publishes.
6. Collect 30 days of real analytics; only then consider additional platforms or API automation.
