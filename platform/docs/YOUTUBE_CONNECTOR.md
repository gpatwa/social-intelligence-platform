# YouTube Connector

## Scope

The first live-source adapter collects public YouTube videos and, when enabled,
top-level comments and replies through YouTube Data API v3. It emits the same
versioned `SocialEventEnvelope` used by the deterministic demo connector.

The initial adapter is a bounded polling connector. YouTube channel push
notifications are a later optimization for known-channel uploads; topic and
keyword discovery still require polling.

For Databricks Free Edition, the recommended runtime is the external GitHub
Actions worker documented in [EXTERNAL_COLLECTOR.md](EXTERNAL_COLLECTOR.md).
This guide also retains the paused Databricks-native collection path for a
future workspace with approved outbound API access.

## Collection flow

```text
control_source_registry + control_collection_rules
    -> search.list for keyword or channel discovery
    -> videos:batchGetStats for view, like, and comment counts
    -> optional commentThreads.list
    -> optional comments.list for complete reply pages
    -> source-shaped immutable event envelopes
    -> /Volumes/<catalog>/<schema>/raw_social/events
    -> existing Auto Loader and Bronze/Silver/Gold pipeline
```

## Reliability behavior

- Every logical resource receives a stable idempotency key.
- Each rule advances its timestamp cursor only after the event file lands.
- Polls overlap the committed cursor by five minutes to absorb indexing delay.
- A crash after landing but before checkpoint commit causes a safe replay.
- HTTP 429, transport failures, and server errors use bounded exponential
  backoff with jitter.
- Authentication, malformed requests, disabled APIs, and exhausted provider
  quotas fail without retry loops.
- Videos with comments disabled remain valid video-only results.
- If `videos:batchGetStats` reports `quotaExceeded`, videos are still emitted
  from search metadata with zero engagement. Run metrics report
  `stats_enrichment_failures` and `videos_missing_stats`, and the run log keeps
  Google's message, so this degradation is visible rather than silent.
- `language` is `und` for videos. `videos:batchGetStats` does not return the
  creator-declared language, and `relevanceLanguage` only biases search ranking,
  so it is not used as a label.

## Quota controls

The runtime keeps separate persisted ledgers for the YouTube search bucket and
the general API bucket. It reserves capacity below the configured provider
limits and accounts for every HTTP attempt, including retries. Quota
reservations are persisted without advancing collection cursors so a failed
job cannot forget calls it already made.

Video statistics use Google's separate Video Batch Get Stats allowance (10,000
calls a day, 50 videos per call) rather than the general "Queries per day"
quota. The connector counts these calls in its general ledger, which has the
same daily limit. Comments and replies still need the general quota.

The job defaults to:

- hourly collection;
- one search page per rule;
- a six-hour initial lookback;
- comments and replies disabled;
- five search calls and 500 general units held in reserve.

Review current limits in the
[official quota calculator](https://developers.google.com/youtube/v3/determine_quota_cost)
before changing the schedule or rule count.

## Credential setup

Create a Google Cloud project, enable YouTube Data API v3, and create an API key
restricted to that API. Store the key in Databricks; never put it in bundle
variables, notebooks, source control, or job output.

The bundle defaults to this secret reference:

```text
scope: social-intelligence
key:   youtube-api-key
```

You can override both references during deployment:

```bash
databricks bundle deploy -t dev \
  --var="youtube_secret_scope=<scope>" \
  --var="youtube_secret_key=<key>" \
  --var="youtube_search_expression=Acme|GlowUpChallenge"
```

The API key is retrieved at runtime with `dbutils.secrets.get` and is never
returned by the connector's sanitized errors.

The bundle builds the connector package as a Python wheel and installs it in a
serverless job environment used only by the ingestion task. This keeps notebook
execution reproducible, avoids runtime source-path manipulation, and satisfies
Free Edition's serverless dependency model. Increment the package version when
the wheel changes so the serverless environment does not reuse a stale cache.

## Activate the job

The `social_intelligence_youtube_ingestion` job is deployed with its schedule
paused. It is an alternative to the external worker, not a companion job. After
credential setup:

1. Review the keyword expression and optional comma-separated channel IDs.
2. Keep comments disabled for the first quota and privacy validation run.
3. Deploy the bundle and run the job manually.
4. Verify raw events, checkpoint state, dead-letter rows, and source health.
5. Reconcile discovered videos against the YouTube UI for the pilot window.
6. Enable the hourly schedule only after the first run meets acceptance gates.

Do not enable this job when the GitHub Actions collector is enabled for the
same tenant and source. Both runtimes intentionally share a durable checkpoint.

Manual execution:

```bash
databricks bundle run social_intelligence_youtube_ingestion -t dev
```

## Checkpoint and landing locations

```text
/Volumes/<catalog>/<schema>/raw_social/events/youtube-<batch-id>.json
/Volumes/<catalog>/<schema>/raw_social/checkpoints/youtube/<tenant>/<source>.json
```

Checkpoint files contain cursors, quota counters, and operational metadata but
no API credentials or response payloads.

## Statistics retention

YouTube's developer policies (III.E.4) do not allow statistics read with an API
key to be stored for more than 30 days. The `expire_youtube_statistics` task
(`notebooks/17_expire_youtube_statistics.py`) runs before each analytics refresh:

- counts older than `youtube_statistics_retention_days` (default 10) are removed
  from raw events, and the events are marked `statistics_expired_at`;
- landing files that hold expired counts are deleted once their events are in the
  raw table, so those files can no longer be replayed;
- `VACUUM` removes table versions older than 7 days from the raw and derived tables.

With the Monday and Thursday schedule, a count is gone at most 25 days after
collection (10, plus 4 until the next run, plus 11 for table history). One missed
run stays within 30 days; longer outages need a manual run. Run the notebook with
`mode=report` to see what would be removed without changing anything.

After expiry, views, likes and comments read as 0, as they do for videos whose
counts were never fetched. Averages over periods longer than the retention window
therefore understate engagement.

Not covered: titles, descriptions and other YouTube data, which the same policy
also limits to 30 days unless refreshed; scores saved in the decision tables;
Snowflake, where publishing is off (add expiry there before turning it on); and
CSV exports kept outside the pipeline.

## Data and policy boundary

Public API availability does not remove provider-policy obligations. Before a
production pilot, approve the collected fields, retention period, deletion
workflow, authorized users, and whether comment text and public author channel
IDs are necessary. YouTube should be described as a sampled signal source, not
a complete global conversation feed.

Official references:

- [YouTube Data API overview](https://developers.google.com/youtube/v3/getting-started)
- [Search endpoint](https://developers.google.com/youtube/v3/docs/search/list)
- [Comments implementation](https://developers.google.com/youtube/v3/guides/implementation/comments)
- [Push notifications](https://developers.google.com/youtube/v3/guides/push_notifications)
