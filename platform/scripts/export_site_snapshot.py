#!/usr/bin/env python3
"""Export the landing-page data snapshot from Databricks (stdlib only).

Env: DATABRICKS_HOST, DATABRICKS_TOKEN, DATABRICKS_WAREHOUSE_ID (optional).
The token is never printed. Nothing is written when the safety checks fail.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

DEFAULT_WAREHOUSE_ID = "40b128840f3a791f"
DEFAULT_CATALOG = "dev"
DEFAULT_SCHEMA = "social_intelligence_dev"
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
POLL_DEADLINE_SECONDS = 300

TOPIC_IDS = ["governance_security", "reliability", "evals", "framework", "mcp", "build_vs_buy"]
TOPIC_NAMES = {
    "governance_security": "Governance and security",
    "reliability": "Reliability",
    "evals": "Evals",
    "framework": "Agent frameworks",
    "mcp": "MCP",
    "build_vs_buy": "Build vs buy",
}
FRAMEWORK_REPOS = [
    "langchain-ai/langgraph",
    "crewAIInc/crewAI",
    "pydantic/pydantic-ai",
    "openai/openai-agents-python",
    "google/adk-python",
    "microsoft/agent-framework",
]
MCP_REPO = "modelcontextprotocol/servers"
PLATFORM_LABELS = {"x": "X", "youtube": "YouTube"}
URL_PREFIXES = {"X": "https://x.com/", "YouTube": "https://www.youtube.com/"}
MAX_EVIDENCE = 3


class SnapshotError(RuntimeError):
    pass


# --------------------------------------------------------------------------- pure


def _platform_label(value):
    return PLATFORM_LABELS.get(str(value).strip().lower())


OFF_TOPIC_PATTERN = (
    r"^rt @|hiring|job|open to work|looking for .{0,20}(role|position|opportunit)"
    r"|resume|\\bcv\\b|grad actively|lost my job"
)


def _pick_evidence(candidates):
    """candidates: rows (platform, topic_id, date, url). Returns evidence items."""
    items = []
    for platform, topic_id, published, url in candidates:
        label = _platform_label(platform)
        url = str(url or "")
        if label is None or topic_id not in TOPIC_NAMES:
            continue
        if not url.startswith(URL_PREFIXES[label]):
            continue
        items.append(
            {
                "platform": label,
                "topic": TOPIC_NAMES[topic_id],
                "published": str(published)[:10],
                "url": url,
            }
        )
    # Newest first; sorted() is stable so database order breaks ties.
    items.sort(key=lambda i: i["published"], reverse=True)

    chosen = []
    used = set()
    # Reserve one item per platform (newest, with a topic not yet used).
    for label in ("X", "YouTube"):
        for item in items:
            if item["platform"] == label and item["topic"] not in used:
                chosen.append(item)
                used.add(item["topic"])
                break
    for item in items:
        if len(chosen) >= MAX_EVIDENCE:
            break
        if item["topic"] not in used:
            chosen.append(item)
            used.add(item["topic"])
    chosen.sort(key=lambda i: i["published"], reverse=True)
    return chosen[:MAX_EVIDENCE]


def build_snapshot(totals, topic_counts, releases, candidates, as_of):
    """Pure. totals: [(platform, n)]; topic_counts: [(platform, topic_id, n)];
    releases: [(repo, n)]; candidates: [(platform, topic_id, date, url)]."""
    total_by = {"youtube": 0, "x": 0}
    for platform, n in totals:
        key = str(platform).strip().lower()
        if key in total_by:
            total_by[key] += int(n)

    counts = {t: {"youtube": 0, "x": 0} for t in TOPIC_IDS}
    for platform, topic_id, n in topic_counts:
        key = str(platform).strip().lower()
        if topic_id in counts and key in total_by:
            counts[topic_id][key] += int(n)

    by_repo = {}
    for repo, n in releases:
        by_repo[repo] = by_repo.get(repo, 0) + int(n)
    framework_n = sum(by_repo.get(r, 0) for r in FRAMEWORK_REPOS)
    framework_k = sum(1 for r in FRAMEWORK_REPOS if by_repo.get(r, 0) >= 1)
    mcp_n = by_repo.get(MCP_REPO, 0)

    topics = []
    for topic_id in TOPIC_IDS:
        topic = {
            "id": topic_id,
            "youtubePosts": counts[topic_id]["youtube"],
            "xPosts": counts[topic_id]["x"],
        }
        if topic_id == "framework" and framework_n > 0:
            topic["github"] = f"{framework_n} releases across {framework_k} framework repos in 30 days"
        if topic_id == "mcp" and mcp_n > 0:
            topic["github"] = f"{mcp_n} releases in the reference servers repo in 30 days"
        topics.append(topic)
    topics.sort(key=lambda t: (-t["youtubePosts"], t["id"]))

    evidence = _pick_evidence(candidates)
    if total_by["youtube"] + total_by["x"] == 0:
        raise SnapshotError("refusing to export: YouTube and X totals are both zero")
    if not evidence:
        raise SnapshotError("refusing to export: no evidence candidates")

    return {
        "asOf": as_of,
        "window": "30 days",
        "youtubeTotal": total_by["youtube"],
        "xTotal": total_by["x"],
        "topics": topics,
        "evidence": evidence,
    }


# ----------------------------------------------------------------------- Databricks


def _check_ident(value, what):
    if not IDENT.match(value or ""):
        raise SnapshotError(f"invalid {what} name")
    return value


def _request(url, token, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        # Report only the status code: never echo headers, URL or body.
        raise SnapshotError(f"Databricks request failed with HTTP {exc.code}") from None
    except Exception as exc:  # noqa: BLE001 - message must not carry the token
        raise SnapshotError(f"Databricks request failed ({type(exc).__name__})") from None


def run_sql(host, token, warehouse_id, statement, sleep=time.sleep, clock=time.monotonic):
    base = host.rstrip("/")
    resp = _request(
        f"{base}/api/2.0/sql/statements",
        token,
        {"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "50s", "on_wait_timeout": "CONTINUE"},
    )
    deadline = clock() + POLL_DEADLINE_SECONDS
    while True:
        state = (resp.get("status") or {}).get("state")
        if state == "SUCCEEDED":
            return (resp.get("result") or {}).get("data_array") or []
        if state in ("FAILED", "CANCELED", "CLOSED"):
            raise SnapshotError(f"SQL statement ended in state {state}")
        if clock() > deadline:
            raise SnapshotError("SQL statement timed out")
        sleep(3)
        resp = _request(f"{base}/api/2.0/sql/statements/{resp['statement_id']}", token)


def build_queries(catalog, schema):
    _check_ident(catalog, "catalog")
    _check_ident(schema, "schema")
    posts = f"{catalog}.{schema}.silver_social_posts"
    repos = f"{catalog}.{schema}.silver_repo_activity"
    entities = f"{catalog}.{schema}.silver_post_entities"
    nondemo = "source_id NOT LIKE 'demo-%'"
    window = "created_at >= current_date() - INTERVAL 30 DAYS"
    topic_list = ", ".join(f"'{t}'" for t in TOPIC_IDS)
    return {
        "totals": (
            f"SELECT platform, COUNT(*) FROM {posts} "
            f"WHERE platform IN ('youtube', 'x') AND {nondemo} AND {window} GROUP BY platform"
        ),
        "topics": (
            f"SELECT platform, pilot_topic_primary, COUNT(*) FROM {posts} "
            f"WHERE platform IN ('youtube', 'x') AND {nondemo} AND {window} "
            f"GROUP BY platform, pilot_topic_primary"
        ),
        "releases": (
            f"SELECT repo_full_name, COUNT(*) FROM {repos} "
            f"WHERE resource_type = 'release' AND {nondemo} AND {window} "
            f"GROUP BY repo_full_name"
        ),
        "candidates": (
            f"SELECT p.platform, p.pilot_topic_primary, CAST(CAST(p.created_at AS DATE) AS STRING), p.source_url "
            f"FROM {posts} p "
            # Evidence comes from YouTube only: on 2026-12-11 the newest entity-matched
            # X posts were mostly job seekers, networking and product promos, while
            # YouTube titles were on topic. X still counts in the topic cards.
            f"WHERE p.platform = 'youtube' AND p.{nondemo} "
            f"AND p.created_at >= current_date() - INTERVAL 7 DAYS "
            f"AND p.pilot_topic_primary IN ({topic_list}) "
            f"AND NOT coalesce(p.language_unsupported, false) "
            # Skip job-seeking / hiring posts and retweets: they name technologies
            # without being about them (seen on X, 2026-12-10).
            f"AND NOT lower(p.content_text) RLIKE '{OFF_TOPIC_PATTERN}' "
            f"AND EXISTS (SELECT 1 FROM {entities} e WHERE e.tenant_id = p.tenant_id "
            f"AND e.platform = p.platform AND e.post_id = p.post_id) "
            f"ORDER BY p.created_at DESC LIMIT 50"
        ),
    }


def export(host, token, warehouse_id, catalog, schema, as_of):
    q = build_queries(catalog, schema)
    totals = run_sql(host, token, warehouse_id, q["totals"])
    topics = run_sql(host, token, warehouse_id, q["topics"])
    releases = run_sql(host, token, warehouse_id, q["releases"])
    candidates = run_sql(host, token, warehouse_id, q["candidates"])
    return build_snapshot(totals, topics, releases, candidates, as_of)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="path of the JSON file to write")
    parser.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today, UTC)")
    args = parser.parse_args(argv)

    host = os.environ.get("DATABRICKS_HOST", "").strip()
    token = os.environ.get("DATABRICKS_TOKEN", "").strip()
    if not host or not token:
        print("DATABRICKS_HOST and DATABRICKS_TOKEN must be set", file=sys.stderr)
        return 2
    if not host.startswith("http"):
        host = "https://" + host
    as_of = args.as_of or dt.datetime.now(dt.timezone.utc).date().isoformat()
    try:
        snapshot = export(
            host,
            token,
            os.environ.get("DATABRICKS_WAREHOUSE_ID") or DEFAULT_WAREHOUSE_ID,
            os.environ.get("DATABRICKS_CATALOG") or DEFAULT_CATALOG,
            os.environ.get("DATABRICKS_SCHEMA") or DEFAULT_SCHEMA,
            as_of,
        )
    except SnapshotError as exc:
        print(f"export failed: {exc}", file=sys.stderr)
        return 1
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
    print(f"wrote {args.out} (asOf {as_of})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
