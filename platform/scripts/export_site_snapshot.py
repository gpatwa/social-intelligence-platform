#!/usr/bin/env python3
"""Export the landing-page data snapshot from Databricks (stdlib only).

Env: DATABRICKS_HOST, DATABRICKS_TOKEN, DATABRICKS_WAREHOUSE_ID (optional).
The token is never printed. Nothing is written when the safety checks fail.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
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
ERROR_CODE = re.compile(r"[A-Z_]{1,60}")
# Unknown messages are printed as plain words only: letters, at most 20 of them, with
# ordinary punctuation around. IDs, tokens, addresses, paths and numbers become [x].
PLAIN_WORD = re.compile(r"[('\"]*[A-Za-z]{1,20}(?:['-][A-Za-z]{1,20})?[)'\".,:;!?]*")
MAX_ERROR_WORDS = 40
# Text in a Databricks error message, and what we print instead of it.
KNOWN_ERRORS = {
    "free daily limit": "the workspace has used its free daily compute limit",
    "cannot create the resource": "Databricks could not start the SQL warehouse",
}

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
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
AS_OF_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Week-over-week rules: a window must meet both, per platform, to be compared.
MIN_ACTIVE_DAYS = 5
MIN_TOTAL = 20
MIN_TOPIC_POSTS = 5  # below this in both windows a topic is "too few to call"
CHANGE_POINTS = 3.0  # smallest share change (percentage points) worth calling up or down
# The change must also be larger than sampling chance explains: a two-proportion z test at 99%.
# 99% rather than 95% because up to 12 topic and channel pairs are tested each week.
CHANGE_Z = 2.576
WEEK_DAYS = 7
# Weekly brief pages: ISO weeks (Monday to Sunday, UTC).
MAX_BRIEFS = 52  # a year of weekly pages, so brief URLs stay live
BRIEF_LOOKBACK_WEEKS = 53  # one more than MAX_BRIEFS, so each brief has a previous week
# Higher than MIN_TOTAL: in outage weeks (24 to 34 YouTube posts) a handful of posts swings shares widely.
BRIEF_MIN_TOTAL = 100  # posts a channel-week needs to be published or compared in a brief
# A collection rule with at least this share of a channel-week's posts is a "main" rule.
BRIEF_MAIN_RULE_SHARE = 0.10
RULES_CHANGED_REASON = "Collection rules changed between the two weeks"
BRIEF_MAX_TOOLS = 8
BRIEF_MAX_RELEASES = 10
BRIEF_EVIDENCE_PER_WEEK = 30  # newest candidates kept per week, so older weeks keep links
# Names as the site shows them in topic tables (app/data/topic-signals.ts).
BRIEF_TOPIC_NAMES = {**TOPIC_NAMES, "reliability": "Reliability in production"}
RELEASE_URL_PREFIX = "https://github.com/"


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


def _int_or_none(value):
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _build_adoption(rows):
    """rows: (entity_id, name, repo, mentions_30d, stars, forks, stars_growth_30d,
    releases_30d, last_release_date, snapshot_date). Returns (items, as_of)."""
    items = []
    dates = []
    for row in rows or []:
        entity_id, name, repo, mentions, stars, forks, growth, releases, last_release, snap_date = row
        repo = str(repo or "")
        if not REPO_NAME.match(repo):
            continue
        growth = _int_or_none(growth)
        reset = growth is not None and growth < 0
        if reset:
            growth = None
        items.append(
            {
                "entityId": str(entity_id),
                "name": str(name),
                "repo": repo,
                "repoUrl": "https://github.com/" + repo,
                "stars": _int_or_none(stars),
                "forks": _int_or_none(forks),
                "starsGrowth30d": growth,
                "starsReset": reset,
                "releases30d": _int_or_none(releases) or 0,
                "lastRelease": str(last_release)[:10] if last_release else None,
                "mentions30d": _int_or_none(mentions) or 0,
            }
        )
        if snap_date:
            dates.append(str(snap_date)[:10])
    items.sort(key=lambda i: (i["stars"] is None, -(i["stars"] or 0), i["name"]))
    return items, (max(dates) if dates else None)


def weekly_windows(as_of):
    """Validate as_of (YYYY-MM-DD) and return the two 7-day windows.
    Each window is [from, to) in SQL terms; *To dates here are inclusive."""
    if not isinstance(as_of, str) or not AS_OF_PATTERN.match(as_of):
        raise SnapshotError("as_of must be a YYYY-MM-DD date")
    try:
        end = dt.date.fromisoformat(as_of)
    except ValueError:
        raise SnapshotError("as_of must be a valid date") from None
    one = dt.timedelta(days=1)
    cur_from = end - dt.timedelta(days=WEEK_DAYS)
    prev_from = end - dt.timedelta(days=2 * WEEK_DAYS)
    return {
        "asOf": end,
        "currentFrom": cur_from,
        "previousFrom": prev_from,
        "currentTo": end - one,
        "previousTo": cur_from - one,
    }


def _window_problem(label, total, days, verb="have", empty=None, min_total=MIN_TOTAL):
    """verb and empty let a singular label ("This week") read correctly."""
    problems = []
    if total == 0 and days == 0:
        # One plain sentence instead of two zero-count complaints.
        return [empty or f"No posts in the {label.lower()}"]
    if days < MIN_ACTIVE_DAYS:
        problems.append(f"{label} {verb} posts on only {days} of {WEEK_DAYS} days")
    if total < min_total:
        problems.append(f"{label} {verb} only {total} posts (at least {min_total} needed)")
    return problems


def _share(count, total):
    return round(count / total * 100, 1)


def _beyond_chance(cur, prev, cur_total, prev_total):
    """True when the two shares differ by more than sampling chance explains."""
    pooled = (cur + prev) / (cur_total + prev_total)
    error = math.sqrt(pooled * (1 - pooled) * (1 / cur_total + 1 / prev_total))
    return error > 0 and abs(cur / cur_total - prev / prev_total) / error >= CHANGE_Z


def _compare(cur, prev, cur_total, prev_total):
    """Return (current share, previous share, change in points, call)."""
    cs = _share(cur, cur_total)
    ps = _share(prev, prev_total)
    change = round(cs - ps, 1)
    if max(cur, prev) < MIN_TOPIC_POSTS:
        call = "too few to call"
    elif abs(change) < CHANGE_POINTS or not _beyond_chance(cur, prev, cur_total, prev_total):
        call = "no clear change"
    else:
        call = "up" if change > 0 else "down"
    return cs, ps, change, call


def _build_weekly(weekly_rows, coverage_rows, as_of):
    """weekly_rows: [(platform, topic_id, period, n)];
    coverage_rows: [(platform, period, total, active_days)]."""
    win = weekly_windows(as_of)
    keys = ("youtube", "x")
    periods = ("current", "previous")
    cov = {k: {p: {"total": 0, "activeDays": 0} for p in periods} for k in keys}
    for platform, period, total, days in coverage_rows or []:
        k = str(platform).strip().lower()
        p = str(period).strip().lower()
        if k in cov and p in cov[k]:
            cov[k][p]["total"] += _int_or_none(total) or 0
            cov[k][p]["activeDays"] = max(cov[k][p]["activeDays"], _int_or_none(days) or 0)
    counts = {t: {k: {p: 0 for p in periods} for k in keys} for t in TOPIC_IDS}
    for platform, topic_id, period, n in weekly_rows or []:
        k = str(platform).strip().lower()
        p = str(period).strip().lower()
        if topic_id in counts and k in cov and p in periods:
            counts[topic_id][k][p] += _int_or_none(n) or 0

    platforms = {}
    for k in keys:
        problems = _window_problem("Last 7 days", cov[k]["current"]["total"], cov[k]["current"]["activeDays"])
        problems += _window_problem("Previous 7 days", cov[k]["previous"]["total"], cov[k]["previous"]["activeDays"])
        platforms[k] = {
            "comparable": not problems,
            "reason": "; ".join(problems) if problems else None,
            "current": cov[k]["current"],
            "previous": cov[k]["previous"],
        }

    topics = []
    for topic_id in TOPIC_IDS:
        entry = {"id": topic_id}
        for k in keys:
            cur = counts[topic_id][k]["current"]
            prev = counts[topic_id][k]["previous"]
            item = {"current": cur, "previous": prev,
                    "currentShare": None, "previousShare": None, "changePoints": None, "call": None}
            if platforms[k]["comparable"]:
                cs, ps, change, call = _compare(cur, prev, cov[k]["current"]["total"], cov[k]["previous"]["total"])
                item.update(currentShare=cs, previousShare=ps, changePoints=change, call=call)
            entry[k] = item
        topics.append(entry)

    return {
        "currentFrom": win["currentFrom"].isoformat(),
        "currentTo": win["currentTo"].isoformat(),
        "previousFrom": win["previousFrom"].isoformat(),
        "previousTo": win["previousTo"].isoformat(),
        "platforms": platforms,
        "topics": topics,
    }


def _week_key(monday):
    year, week, _ = monday.isocalendar()
    return f"{year}-w{week:02d}"


def _week_date(value):
    return dt.date.fromisoformat(str(value)[:10])


def _whole(percent):
    """Whole percent, halves rounded up as the site does."""
    return int(percent + 0.5)


def _brief_headline(topics):
    keys = (("youtube", "YouTube", "YouTube videos", "videos"), ("x", "X", "X posts", "posts"))
    movers = []
    leaders = []
    for channel_order, (k, channel, noun, unit) in enumerate(keys):
        for topic_order, topic in enumerate(topics):
            item = topic[k]
            name = BRIEF_TOPIC_NAMES[topic["id"]]
            if item["share"] is None:
                continue
            if item["call"] in ("up", "down"):
                change = item["changePoints"]
                verb = "rose" if item["call"] == "up" else "fell"
                before = item["share"] - change
                text = f"{name} {verb} from {_whole(before)}% to {_whole(item['share'])}% of {noun}"
                movers.append(((-abs(change), channel_order, topic_order), text))
            text = f"{name} led {channel} with {_whole(item['share'])}% of {unit}"
            leaders.append(((-item["share"], channel_order, topic_order), item["share"], text))
    if movers:
        return min(movers)[1]
    if leaders:
        _, share, text = min(leaders)
        if share > 0:
            return text
    return "No tracked topic appeared in this week's posts"


def build_briefs(topic_rows, coverage_rows, tool_rows, release_rows, evidence_rows, as_of, entity_names=None,
                 rule_rows=None):
    """Pure. topic_rows: [(platform, week_start, topic_id, n)];
    coverage_rows: [(platform, week_start, total, active_days)];
    tool_rows: [(week_start, entity_id, posts)];
    release_rows: [(week_start, repo, title, url, date)];
    evidence_rows: [(week_start, platform, topic_id, date, url)];
    rule_rows: optional [(platform, week_start, collection_rule_id, n)]; a change in a channel's main
    rules makes its week not comparable (None skips the check).
    week_start is the Monday as YYYY-MM-DD. Returns briefs, newest first."""
    end = weekly_windows(as_of)["asOf"]  # validates as_of
    names = entity_names or {}
    one_week = dt.timedelta(days=WEEK_DAYS)
    this_monday = end - dt.timedelta(days=end.weekday())
    # The oldest queried week is only a comparison base: its previous week is unknown.
    oldest = this_monday - MAX_BRIEFS * one_week
    keys = ("youtube", "x")

    coverage = {}
    for platform, week_start, total, days in coverage_rows or []:
        key = (str(platform).strip().lower(), _week_date(week_start))
        old_total, old_days = coverage.get(key, (0, 0))
        coverage[key] = (old_total + (_int_or_none(total) or 0), max(old_days, _int_or_none(days) or 0))

    counts = {}
    for platform, week_start, topic_id, n in topic_rows or []:
        key = (str(platform).strip().lower(), _week_date(week_start), topic_id)
        counts[key] = counts.get(key, 0) + (_int_or_none(n) or 0)

    rule_counts = {}
    for platform, week_start, rule_id, n in rule_rows or []:
        by_rule = rule_counts.setdefault((str(platform).strip().lower(), _week_date(week_start)), {})
        by_rule[str(rule_id)] = by_rule.get(str(rule_id), 0) + (_int_or_none(n) or 0)
    main_rules = {}
    for key, by_rule in rule_counts.items():
        total = sum(by_rule.values())
        main_rules[key] = {r for r, n in by_rule.items() if total and n / total >= BRIEF_MAIN_RULE_SHARE}

    def problems(platform, monday, label):
        total, days = coverage.get((platform, monday), (0, 0))
        return _window_problem(
            label, total, days, verb="has", empty=f"No posts {label.lower()}", min_total=BRIEF_MIN_TOTAL
        )

    briefs = []
    for monday in sorted({week for _, week in coverage}, reverse=True):
        sunday = monday + dt.timedelta(days=WEEK_DAYS - 1)
        if sunday >= end or monday < oldest:
            continue
        previous = monday - one_week
        channels = {}
        passes = {}
        for k in keys:
            total, days = coverage.get((k, monday), (0, 0))
            current_problems = problems(k, monday, "This week")
            all_problems = current_problems + problems(k, previous, "Previous week")
            # A week without rule rows has no posts, which is already reported above.
            # Rules changed = a main rule of one week has no posts at all in the other week
            # (a rule was added or replaced). Main rules whose share merely moves up or down
            # (channel upload cadence) do not count.
            now_main, before_main = main_rules.get((k, monday)), main_rules.get((k, previous))
            now_all = set(rule_counts.get((k, monday), {}))
            before_all = set(rule_counts.get((k, previous), {}))
            if now_main is not None and before_main is not None and (
                (now_main - before_all) or (before_main - now_all)
            ):
                all_problems.append(RULES_CHANGED_REASON)
            passes[k] = not current_problems
            channels[k] = {
                "total": total,
                "activeDays": days,
                "comparable": not all_problems,
                "reason": "; ".join(all_problems) if all_problems else None,
            }
        if not any(passes.values()):
            continue

        topics = []
        for topic_id in TOPIC_IDS:
            entry = {"id": topic_id}
            for k in keys:
                count = counts.get((k, monday, topic_id), 0)
                item = {"count": count, "share": None, "changePoints": None, "call": None}
                if passes[k]:
                    item["share"] = _share(count, channels[k]["total"])
                if channels[k]["comparable"]:
                    _, _, change, call = _compare(
                        count, counts.get((k, previous, topic_id), 0),
                        channels[k]["total"], coverage[(k, previous)][0],
                    )
                    item.update(changePoints=change, call=call)
                entry[k] = item
            topics.append(entry)

        tools = {}
        for week_start, entity_id, n in tool_rows or []:
            if _week_date(week_start) == monday:
                tools[str(entity_id)] = tools.get(str(entity_id), 0) + (_int_or_none(n) or 0)
        tool_items = [{"entityId": e, "name": str(names.get(e) or e), "mentions": n} for e, n in tools.items()]
        tool_items.sort(key=lambda t: (-t["mentions"], t["name"]))

        releases = []
        for week_start, repo, title, url, published in release_rows or []:
            url = str(url or "")
            if _week_date(week_start) == monday and url.startswith(RELEASE_URL_PREFIX):
                releases.append(
                    {"repo": str(repo), "title": str(title or repo), "url": url, "date": str(published)[:10]}
                )
        releases.sort(key=lambda r: r["date"], reverse=True)

        evidence = _pick_evidence(
            [row[1:] for row in evidence_rows or [] if _week_date(row[0]) == monday]
        )

        briefs.append(
            {
                "week": _week_key(monday),
                "weekStart": monday.isoformat(),
                "weekEnd": sunday.isoformat(),
                "channels": channels,
                "topics": topics,
                "headline": _brief_headline(topics),
                "tools": tool_items[:BRIEF_MAX_TOOLS],
                "releases": releases[:BRIEF_MAX_RELEASES],
                "evidence": evidence,
            }
        )
        if len(briefs) >= MAX_BRIEFS:
            break
    return briefs


def build_snapshot(totals, topic_counts, releases, candidates, as_of, adoption=None,
                   weekly=None, weekly_coverage=None):
    """Pure. totals: [(platform, n)]; topic_counts: [(platform, topic_id, n)];
    releases: [(repo, n)]; candidates: [(platform, topic_id, date, url)];
    adoption: optional rows from the "adoption" query;
    weekly / weekly_coverage: optional rows from the "weekly" and "weekly_coverage"
    queries. The "weekly" key is added only when weekly is not None."""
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

    adoption_items, adoption_as_of = _build_adoption(adoption)

    snapshot = {
        "asOf": as_of,
        "adoption": adoption_items,
        "adoptionAsOf": adoption_as_of,
        "window": "30 days",
        "youtubeTotal": total_by["youtube"],
        "xTotal": total_by["x"],
        "topics": topics,
        "evidence": evidence,
    }
    if weekly is not None:
        snapshot["weekly"] = _build_weekly(weekly, weekly_coverage, as_of)
    return snapshot


# ----------------------------------------------------------------------- Databricks


def _check_ident(value, what):
    if not IDENT.match(value or ""):
        raise SnapshotError(f"invalid {what} name")
    return value


def _plain_words(text):
    words = str(text or "").split()[:MAX_ERROR_WORDS]
    return " ".join(word if PLAIN_WORD.fullmatch(word) else "[x]" for word in words)


def _error_reason(exc):
    """The error code, then a fixed phrase for a known message or its plain words."""
    try:
        body = json.loads(exc.read().decode())
        code, message = str(body.get("error_code") or ""), str(body.get("message") or "")
    except Exception:  # noqa: BLE001 - the reason is optional, the status code is enough
        return ""
    reason = f" {code}" if ERROR_CODE.fullmatch(code) else ""
    for text, meaning in KNOWN_ERRORS.items():
        if text in message.lower():
            return f"{reason}: {meaning}"
    words = _plain_words(message)
    return f"{reason}: {words}" if words else reason


def _request(url, token, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        # Never echo headers, URL or raw body: these logs are public.
        raise SnapshotError(f"Databricks request failed with HTTP {exc.code}{_error_reason(exc)}") from None
    except Exception as exc:  # noqa: BLE001 - message must not carry the token
        raise SnapshotError(f"Databricks request failed ({type(exc).__name__})") from None


def _warehouse_status(base, token, warehouse_id):
    """State and health of the warehouse, for the log when it refuses a statement."""
    try:
        info = _request(f"{base}/api/2.0/sql/warehouses/{warehouse_id}", token)
    except SnapshotError as exc:
        return f"warehouse status unavailable ({exc})"
    health = info.get("health") or {}
    reason = health.get("failure_reason") or {}
    parts = {
        "state": info.get("state"),
        "health": health.get("status"),
        "summary": health.get("summary"),
        "details": health.get("details"),
        "reason": str(reason.get("code") or "").replace("_", " "),
    }
    return "warehouse " + ", ".join(f"{key}: {_plain_words(value)}" for key, value in parts.items() if value)


def run_sql(host, token, warehouse_id, statement, sleep=time.sleep, clock=time.monotonic):
    base = host.rstrip("/")
    body = {"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "50s", "on_wait_timeout": "CONTINUE"}
    try:
        resp = _request(f"{base}/api/2.0/sql/statements", token, body)
    except SnapshotError as exc:
        raise SnapshotError(f"{exc}; {_warehouse_status(base, token, warehouse_id)}") from None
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


def _weekly_queries(posts, nondemo, as_of):
    win = weekly_windows(as_of)  # validates as_of; only the validated literal reaches SQL
    end = f"DATE'{win['asOf'].isoformat()}'"
    cur_from = f"DATE'{win['currentFrom'].isoformat()}'"
    prev_from = f"DATE'{win['previousFrom'].isoformat()}'"
    period = (
        f"CASE WHEN created_at >= {cur_from} THEN 'current' ELSE 'previous' END"
    )
    where = (
        f"WHERE platform IN ('youtube', 'x') AND {nondemo} "
        f"AND created_at >= {prev_from} AND created_at < {end}"
    )
    return {
        "weekly": (
            f"SELECT platform, pilot_topic_primary, {period} AS period, COUNT(*) FROM {posts} "
            f"{where} GROUP BY platform, pilot_topic_primary, {period}"
        ),
        "weekly_coverage": (
            f"SELECT platform, {period} AS period, COUNT(*), "
            f"COUNT(DISTINCT CAST(created_at AS DATE)) FROM {posts} "
            f"{where} GROUP BY platform, {period}"
        ),
    }


def _brief_queries(posts, repos, entities, nondemo, as_of):
    end = weekly_windows(as_of)["asOf"]  # validates as_of; only computed dates reach SQL
    monday = end - dt.timedelta(days=end.weekday())
    start = monday - dt.timedelta(weeks=BRIEF_LOOKBACK_WEEKS)
    topic_list = ", ".join(f"'{t}'" for t in TOPIC_IDS)

    def week(column):
        return f"CAST(CAST(date_trunc('WEEK', {column}) AS DATE) AS STRING)"

    def span(column):
        # Only whole weeks that ended before as_of.
        return f"{column} >= DATE'{start.isoformat()}' AND {column} < DATE'{monday.isoformat()}'"

    where = f"WHERE platform IN ('youtube', 'x') AND {nondemo} AND {span('created_at')}"
    return {
        "brief_topics": (
            f"SELECT platform, {week('created_at')} AS week_start, pilot_topic_primary, COUNT(*) FROM {posts} "
            f"{where} GROUP BY platform, {week('created_at')}, pilot_topic_primary"
        ),
        "brief_coverage": (
            f"SELECT platform, {week('created_at')} AS week_start, COUNT(*), "
            f"COUNT(DISTINCT CAST(created_at AS DATE)) FROM {posts} "
            f"{where} GROUP BY platform, {week('created_at')}"
        ),
        "brief_tools": (
            f"SELECT {week('p.created_at')} AS week_start, e.entity_id, COUNT(DISTINCT p.post_id) "
            f"FROM {entities} e JOIN {posts} p "
            f"ON p.tenant_id = e.tenant_id AND p.platform = e.platform AND p.post_id = e.post_id "
            f"WHERE p.platform IN ('youtube', 'x') AND p.{nondemo} AND {span('p.created_at')} "
            f"GROUP BY {week('p.created_at')}, e.entity_id"
        ),
        "brief_releases": (
            f"SELECT {week('created_at')} AS week_start, repo_full_name, source_title, source_url, "
            f"CAST(CAST(created_at AS DATE) AS STRING) FROM {repos} "
            f"WHERE resource_type = 'release' AND {nondemo} AND {span('created_at')}"
        ),
        "brief_rules": (
            f"SELECT platform, {week('created_at')} AS week_start, collection_rule_id, COUNT(*) FROM {posts} "
            f"{where} GROUP BY platform, {week('created_at')}, collection_rule_id"
        ),
        # Same evidence rules as the "candidates" query.
        "brief_evidence": (
            f"SELECT {week('p.created_at')} AS week_start, p.platform, p.pilot_topic_primary, "
            f"CAST(CAST(p.created_at AS DATE) AS STRING), p.source_url "
            f"FROM {posts} p "
            f"WHERE p.platform = 'youtube' AND p.{nondemo} AND {span('p.created_at')} "
            f"AND p.pilot_topic_primary IN ({topic_list}) "
            f"AND NOT coalesce(p.language_unsupported, false) "
            f"AND NOT lower(p.content_text) RLIKE '{OFF_TOPIC_PATTERN}' "
            f"AND EXISTS (SELECT 1 FROM {entities} e WHERE e.tenant_id = p.tenant_id "
            f"AND e.platform = p.platform AND e.post_id = p.post_id) "
            f"QUALIFY row_number() OVER (PARTITION BY {week('p.created_at')} ORDER BY p.created_at DESC) "
            f"<= {BRIEF_EVIDENCE_PER_WEEK} "
            f"ORDER BY p.created_at DESC"
        ),
    }


def build_queries(catalog, schema, as_of=None):
    _check_ident(catalog, "catalog")
    _check_ident(schema, "schema")
    posts = f"{catalog}.{schema}.silver_social_posts"
    repos = f"{catalog}.{schema}.silver_repo_activity"
    entities = f"{catalog}.{schema}.silver_post_entities"
    nondemo = "source_id NOT LIKE 'demo-%'"
    window = "created_at >= current_date() - INTERVAL 30 DAYS"
    topic_list = ", ".join(f"'{t}'" for t in TOPIC_IDS)
    adoption_t = f"{catalog}.{schema}.gold_entity_adoption"
    repo_t = f"{catalog}.{schema}.gold_repo_adoption"
    weekly = _weekly_queries(posts, nondemo, as_of) if as_of is not None else {}
    briefs = _brief_queries(posts, repos, entities, nondemo, as_of) if as_of is not None else {}
    return {
        **weekly,
        **briefs,
        "adoption": (
            f"SELECT e.entity_id, e.display_name, e.github_repo, e.mentions_30d, e.stars, e.forks, "
            f"e.stars_growth_30d, r.releases_30d, CAST(CAST(r.last_release_at AS DATE) AS STRING), "
            f"CAST(e.latest_snapshot_date AS STRING) "
            f"FROM {adoption_t} e LEFT JOIN {repo_t} r "
            f"ON r.tenant_id = e.tenant_id AND r.repo_full_name = e.github_repo "
            f"WHERE e.github_repo IS NOT NULL"
        ),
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
    q = build_queries(catalog, schema, as_of)
    totals = run_sql(host, token, warehouse_id, q["totals"])
    topics = run_sql(host, token, warehouse_id, q["topics"])
    releases = run_sql(host, token, warehouse_id, q["releases"])
    candidates = run_sql(host, token, warehouse_id, q["candidates"])
    adoption = run_sql(host, token, warehouse_id, q["adoption"])
    extra = {}
    try:
        extra["weekly"] = run_sql(host, token, warehouse_id, q["weekly"])
        extra["weekly_coverage"] = run_sql(host, token, warehouse_id, q["weekly_coverage"])
    except SnapshotError as exc:
        extra = {}
        print(f"week-over-week queries failed ({exc}); exporting without the weekly key", file=sys.stderr)
    snapshot = build_snapshot(totals, topics, releases, candidates, as_of, adoption=adoption, **extra)
    snapshot["briefs"] = _export_briefs(host, token, warehouse_id, catalog, schema, q, as_of, adoption)
    return snapshot


def _export_briefs(host, token, warehouse_id, catalog, schema, q, as_of, adoption):
    """Briefs are optional: any failure gives an empty list, never a failed export."""
    try:
        rows = [
            run_sql(host, token, warehouse_id, q[name])
            for name in ("brief_topics", "brief_coverage", "brief_tools", "brief_releases", "brief_evidence")
        ]
        # All tracked entities (the adoption rows only cover those with a GitHub repo).
        name_rows = run_sql(
            host, token, warehouse_id,
            f"SELECT entity_id, display_name FROM {catalog}.{schema}.gold_entity_adoption",
        )
        names = {str(r[0]): r[1] for r in name_rows if r[1]}
        rule_rows = run_sql(host, token, warehouse_id, q["brief_rules"])
        return build_briefs(*rows, as_of, entity_names=names, rule_rows=rule_rows)
    except Exception as exc:  # noqa: BLE001 - run_sql messages never carry the token
        detail = str(exc) if isinstance(exc, SnapshotError) else type(exc).__name__
        print(f"warning: weekly briefs failed ({detail}); exporting with no briefs", file=sys.stderr)
        return []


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
