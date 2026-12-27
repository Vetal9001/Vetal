# VIRAL DNA candidate observation contract v1.0

## Purpose
A source adapter emits one observation per public video per capture. The collector
normalizes observations and deduplicates by YouTube video ID. It does not crawl,
scrape, call APIs, or infer missing values.

## Required observation fields
- `video_id`: exactly 11 characters, YouTube video ID.
- `url`: canonical or source-provided video URL.
- `source`: stable source identifier (for example `youtube_search_public`).
- `captured_at`: ISO-8601 timestamp including timezone.
- `views`: non-negative integer or null when unavailable.

## Optional fields
- `published_at`: ISO-8601 timestamp with timezone.
- `title`, `channel`, `channel_id`, `language`, `region`, `duration_seconds`.
- `snapshots`: array of `{captured_at, views}`; timestamps must include timezone.
- `source_query`, `source_url`, `notes`.

## Rules
1. Every metric must retain its source and capture timestamp.
2. Never calculate velocity from lifetime views alone. A delta requires at least two
   dated observations for the same video.
3. Do not combine counts from different platforms as if they were one metric.
4. Deduplicate by video ID, retaining all distinct dated snapshots and source names.
5. Missing values remain null/absent; no title-, thumbnail-, or model-based fabrication.
6. Video inspection status is separate from public metadata. Unwatched videos remain
   `VIDEO_NOT_INSPECTED`.
7. A source adapter must document access method, terms/robots constraints, coverage,
   rate limits, and whether the data is public or owner-authorized.
8. No credentials, cookies, private endpoints, paywall bypass, or paid fallback.

## Current implementation boundary
The collector accepts lawful exports supplied by adapters. Automated source acquisition
is not enabled until an adapter has a verified free access path and compliance review.
