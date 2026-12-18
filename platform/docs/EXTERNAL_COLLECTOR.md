# External collector for Databricks Free Edition

Databricks Free Edition remains the lakehouse and analytics plane. A scheduled
GitHub Actions workflows call approved provider APIs, write immutable newline-
delimited JSON batches through the Databricks Files API, and store each source's
cursor and quota ledger in the same Unity Catalog volume. YouTube, X, and
Instagram use the same control-plane contract and delivery semantics.

```text
GitHub Actions -> YouTube Data API -> SocialEventEnvelope NDJSON
       |                                      |
       +---- checkpoint + run metrics --------+
                                              v
             /Volumes/<catalog>/<schema>/raw_social
                                              |
                                              v
             Databricks available-now ingestion job
```

This is the recommended Free Edition topology because the collector does not
depend on Databricks outbound internet access. The existing Databricks-native
YouTube job remains paused as a fallback. Never enable both collectors for the
same tenant and source at the same time because they share a checkpoint.

## One-time Databricks preparation

Authenticate the Databricks CLI and initialize the volume before enabling the
GitHub schedule:

```bash
cd platform
databricks bundle deploy -t dev --profile social-intelligence-free
databricks bundle run social_intelligence_mvp -t dev \
  --profile social-intelligence-free
```

The initialization notebook creates these durable paths:

```text
/Volumes/dev/social_intelligence_dev/raw_social/events
/Volumes/dev/social_intelligence_dev/raw_social/checkpoints
/Volumes/dev/social_intelligence_dev/raw_social/operations
```

### The demo job resets the raw data plane

`social_intelligence_mvp` (the demo job) generates synthetic events, and its
first notebook drops the Bronze event tables and deletes everything under
`raw_social/events` and `raw_social/checkpoints/events`. That would destroy live
collector batches, so:

- its schedule is `PAUSED`; run it manually for demos only;
- `01_generate_demo_data` refuses to run while any `youtube-*`, `x-*`,
  `instagram-*` or `reddit-*` batch is in the landing volume, unless it is run
  with `allow_destructive_reset=true`.

Do not run the demo job in a workspace that holds pilot evidence you want to
keep. Before 2026-10-30 the schedule was unpaused and wiped the landing volume
and Bronze events daily at 14:30 UTC; evidence collected before that date was lost.

### Collection freshness gate

`validate_external_ingestion` requires a successful collection no older than
`collection_max_age_minutes` (bundle variable; default 180 for production, 720
for `dev`). GitHub-hosted hourly schedules are best effort: from 2026-10-22 to
2026-10-30 the YouTube collector's median gap was about 5 hours and its longest
about 7.5, so a 180-minute gate failed most runs and blocked the Snowflake
publish. Tighten the value only with a more reliable trigger.

## GitHub secrets

Add these Actions secrets under **Settings > Secrets and variables > Actions**.
Do not place the values in repository variables or source code.

| Secret | Purpose |
| --- | --- |
| `DATABRICKS_HOST` | Workspace URL, for example `https://dbc-...cloud.databricks.com` |
| `DATABRICKS_TOKEN` | Databricks credential with Files API access to the target volume |
| `YOUTUBE_API_KEY` | Google API key restricted to YouTube Data API v3 |
| `X_BEARER_TOKEN` | Bearer credential for the approved X API project |
| `INSTAGRAM_ACCESS_TOKEN` | Meta credential for the approved Page-linked Instagram Business account |
| `PIPELINE_STATUS_INGEST_KEY` | Shared secret used only to publish a sanitized run metric to the landing page |

Use a dedicated short-lived Databricks credential when Free Edition supports
it. Rotate the credential immediately if it appears in workflow output.

## GitHub variables

Set repository Actions variables for non-secret configuration:

| Variable | Default |
| --- | --- |
| `DATABRICKS_CATALOG` | `dev` |
| `DATABRICKS_SCHEMA` | `social_intelligence_dev` |
| `SOCIAL_TENANT_ID` | `demo` |
| `YOUTUBE_SOURCE_ID` | `youtube-api-v3` |
| `YOUTUBE_SEARCH_EXPRESSION` | `Acme|GlowUpChallenge` |
| `YOUTUBE_CHANNEL_IDS` | empty comma-separated list |
| `YOUTUBE_REGION_CODE` | `US` |
| `YOUTUBE_RELEVANCE_LANGUAGE` | `en` |
| `YOUTUBE_LOOKBACK_HOURS` | `6` |
| `YOUTUBE_MAX_SEARCH_PAGES_PER_RULE` | `1` |
| `YOUTUBE_COLLECT_COMMENTS` | `false` |
| `YOUTUBE_COLLECT_REPLIES` | `false` |
| `X_TRENDS_WOEID` | `2487956` (San Francisco pilot) |
| `X_TRENDS_LOCATION` | `San Francisco` |
| `X_MAX_TRENDS_PER_RUN` | `20` |
| `INSTAGRAM_SOURCE_ID` | `instagram-graph-api` |
| `INSTAGRAM_PAGE_ID` | Required Facebook Page ID linked to the Business account |
| `INSTAGRAM_HASHTAGS` | empty comma-separated list |
| `INSTAGRAM_LOOKBACK_HOURS` | `24` |
| `INSTAGRAM_MAX_MEDIA_PAGES_PER_RULE` | `1` |
| `INSTAGRAM_MAX_REQUESTS_PER_RUN` | `100` |
| `PIPELINE_STATUS_URL` | Public landing-page endpoint, ending in `/api/pipeline-status` |

For source-specific setup and supported collection modes, see the
[X connector](X_CONNECTOR.md) and [Instagram connector](INSTAGRAM_CONNECTOR.md)
guides.

Leave the relevant `ENABLE_<PLATFORM>_COLLECTOR` variable unset during setup.
Run the workflow manually, inspect the batch, checkpoint, run metric, and
Databricks tables, then set it to `true` to enable hourly scheduled collection.
GitHub may delay scheduled runs, so this is a near-real-time MVP rather than an
SLA-backed streaming service.

## Databricks ingestion

The `social_intelligence_external_ingestion` bundle job is paused by default.
After one successful external collection, run it manually:

```bash
databricks bundle run social_intelligence_external_ingestion -t dev \
  --profile social-intelligence-free
```

Validate these tables before unpausing its schedule (Mon and Thu 11:47 UTC, before the site refresh):

```text
bronze_connector_runs
gold_connector_operations
gold_trending_topics
bronze_social_events
bronze_dead_letter_events
gold_source_health
gold_signal_feed
```

Acceptance gates are: no dead-letter rows, no unexplained duplicates, a fresh
successful collector run, positive quota headroom, and reconciliation of
sampled videos against the YouTube user interface.

The YouTube workflow also publishes its run metric to a separate public-safe
status store. Databricks credentials, event payloads, checkpoints, and internal
volume paths are never returned to the browser. Other collector metrics remain
in Databricks until their platform-neutral status projection is enabled.

The external job uses source-specific validation. The deterministic demo
validator intentionally checks fictional challenge and brand-risk scenarios and
is not used as a live-source acceptance test.

## Failure and replay semantics

- Quota reservations are uploaded before every provider request completes.
- The worker idempotently creates missing Files API directories before reading
  its checkpoint, so a new source can start from an empty volume hierarchy.
- Event files are unique and immutable.
- Cursors advance only after the event file upload succeeds.
- A crash after event upload safely replays the overlap window.
- Downstream idempotency removes replayed logical events.
- Every completed or failed attempt writes a run record when Databricks remains
  reachable.
- Workflow concurrency prevents two scheduled workers from running together.

The Files API has no cross-file transaction here. These ordering rules make
delivery at-least-once and analytics idempotent without claiming exactly-once
delivery.
