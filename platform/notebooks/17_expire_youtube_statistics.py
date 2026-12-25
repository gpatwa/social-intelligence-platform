# Databricks notebook source
"""Remove stored YouTube statistics before YouTube's 30-day storage limit.

YouTube's developer policies (III.E.4) do not allow statistics read without the
channel owner's authorization to be stored for more than 30 days. This step runs
before the analytics refresh, so every rebuilt table is built from raw events
whose expired counts are already gone:

1. raw events: views, likes and comment counts are set to 0 and the matching
   fields are removed from the source payload; the video itself is kept;
2. landing files: files that hold expired counts are deleted once all of their
   events are in the raw table;
3. table history: VACUUM removes old table versions that still hold the counts.

mode=report prints what would change and changes nothing.
"""

import json
import re
from datetime import datetime, timedelta, timezone

from pyspark.sql import functions as F
from pyspark.sql import types as T


dbutils.widgets.text("catalog", "main")
dbutils.widgets.text("schema", "social_intelligence_dev")
dbutils.widgets.text("statistics_retention_days", "10")
dbutils.widgets.dropdown("mode", "report", ["report", "enforce"])
catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
retention_days = int(dbutils.widgets.get("statistics_retention_days"))
mode = dbutils.widgets.get("mode")

for identifier in (catalog, schema):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
        raise ValueError(f"Unsafe Unity Catalog identifier: {identifier!r}")
if mode not in ("report", "enforce"):
    raise ValueError("mode must be report or enforce")
# A count can outlive this setting by up to 15 days: 4 until the next twice-weekly
# run, then 11 until a run finds the old table version past VACUUM's 7-day minimum.
if not 1 <= retention_days <= 15:
    raise ValueError("statistics_retention_days must be between 1 and 15")

ns = f"`{catalog}`.`{schema}`"
events_table = f"{ns}.`bronze_social_events`"
landing_path = f"/Volumes/{catalog}/{schema}/raw_social/events"
CONNECTOR_TYPE = "youtube_data_api_v3"
cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

# COMMAND ----------


def redact_statistics(payload):
    """Return the event payload without YouTube statistics.

    The input is returned unchanged when it holds none, so a second pass is a
    no-op. Content that cannot be parsed cannot be shown to be free of
    statistics, so it is dropped.
    """
    if payload is None:
        return None
    raw_fields = {
        "statistics", "viewCount", "likeCount", "dislikeCount",
        "favoriteCount", "commentCount", "totalReplyCount",
    }
    changed = False

    def strip(value):
        nonlocal changed
        if isinstance(value, dict):
            kept = {}
            for key, item in value.items():
                if key in raw_fields and item not in (None, {}):
                    changed = True
                else:
                    kept[key] = strip(item)
            return kept
        if isinstance(value, list):
            return [strip(item) for item in value]
        return value

    try:
        post = json.loads(payload)
    except ValueError:
        return "{}"
    if not isinstance(post, dict):
        return "{}"
    for field in ("views", "likes", "comments"):
        if post.get(field):
            post[field] = 0
            changed = True
    source = post.get("source_payload")
    if isinstance(source, str):
        try:
            post["source_payload"] = json.dumps(strip(json.loads(source)), sort_keys=True)
        except ValueError:
            post["source_payload"] = None
            changed = True
    elif source is not None:
        post["source_payload"] = strip(source)
    return json.dumps(post, sort_keys=True) if changed else payload


def landing_file_time(name):
    """Return when a YouTube landing file was collected, or None for other files."""
    match = re.fullmatch(r"youtube-(\d{8}T\d{6})-[0-9a-f]+\.json", name)
    if not match:
        return None
    return datetime.strptime(match.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)


def inspect_landing_file(lines):
    """Return (event ids, whether any event still holds statistics)."""
    events = [json.loads(line) for line in lines if line.strip()]
    return (
        {event["event_id"] for event in events},
        any(redact_statistics(event.get("payload")) != event.get("payload") for event in events),
    )


# COMMAND ----------

redact_udf = F.udf(redact_statistics, T.StringType())


def expired_events():
    return (
        spark.table(events_table)
        .where(F.col("attributes")["connector_type"] == CONNECTOR_TYPE)
        # An event without a collection time cannot be shown to be recent.
        .where(F.col("collected_at").isNull() | (F.col("collected_at") < F.lit(cutoff)))
        .select("event_id", F.col("payload").alias("old_payload"))
        .withColumn("new_payload", redact_udf("old_payload"))
        .where(~F.col("new_payload").eqNullSafe(F.col("old_payload")))
        .dropDuplicates(["event_id", "old_payload"])
    )


if not spark.catalog.tableExists(f"{catalog}.{schema}.bronze_social_events"):
    dbutils.notebook.exit("No raw events yet; nothing to expire.")

expired_rows = expired_events().count()
print(f"Mode: {mode}. Statistics collected before {cutoff:%Y-%m-%d %H:%M} UTC expire.")
print(f"Raw events holding expired statistics: {expired_rows}")

# Landing files are read before the raw table changes. A file is deleted only when
# every event in it is already in the raw table, so no video is lost.
expired_files, waiting_files = [], []
for entry in dbutils.fs.ls(landing_path):
    collected = landing_file_time(entry.name)
    if collected is None or collected >= cutoff:
        continue
    path = f"{landing_path}/{entry.name}"
    with open(path, encoding="utf-8") as handle:
        event_ids, has_statistics = inspect_landing_file(handle)
    if not has_statistics:
        continue
    ingested = (
        spark.table(events_table)
        .where(F.col("event_id").isin(sorted(event_ids)))
        .select("event_id").distinct().count()
    )
    (expired_files if ingested == len(event_ids) else waiting_files).append(path)
print(f"Landing files holding expired statistics: {len(expired_files)}")
if waiting_files:
    print(f"WARNING: {len(waiting_files)} more file(s) are not ingested yet and are kept until they are")

# COMMAND ----------

# Any table built from raw events can hold counts in an older version. Human labels
# hold no statistics and are not rebuilt, so their history is left alone.
derived_tables = [
    row.table_name
    for row in spark.sql(
        f"""
        SELECT table_name FROM `{catalog}`.information_schema.tables
        WHERE table_schema = '{schema}' AND table_type = 'MANAGED'
        """
    ).collect()
    if row.table_name.startswith(("bronze_", "silver_", "gold_"))
    and row.table_name != "silver_human_labels"
]
print(f"Tables whose versions older than 7 days are removed: {len(derived_tables)}")

if mode == "report":
    dbutils.notebook.exit("Report only; nothing was changed.")

if expired_rows:
    expired_events().createOrReplaceTempView("expired_youtube_statistics")
    spark.sql(
        f"""
        MERGE INTO {events_table} AS target
        USING expired_youtube_statistics AS expired
        ON target.event_id = expired.event_id AND target.payload = expired.old_payload
        WHEN MATCHED THEN UPDATE SET
          payload = expired.new_payload,
          attributes = MAP_CONCAT(
            MAP_FILTER(target.attributes, (key, value) -> key <> 'statistics_expired_at'),
            MAP('statistics_expired_at', CAST(CURRENT_TIMESTAMP() AS STRING))
          )
        """
    )
    remaining = expired_events().count()
    if remaining:
        raise RuntimeError(f"{remaining} raw event(s) still hold expired YouTube statistics")

for path in expired_files:
    dbutils.fs.rm(path)

for table in derived_tables:
    spark.sql(f"VACUUM {ns}.`{table}` RETAIN 168 HOURS")

print(
    f"Expired statistics in {expired_rows} raw event(s), deleted {len(expired_files)} "
    f"landing file(s) and cleaned the history of {len(derived_tables)} table(s)."
)
