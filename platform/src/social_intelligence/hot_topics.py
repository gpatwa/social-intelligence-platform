"""Weekly hot-topic draft from Hacker News, new GitHub repositories and AI creators.

Three steps, so every count can be reproduced from saved files:

``collect``  reads four weeks of public items with no topic keywords and writes JSON.
``score``    matches those items to a reviewed topics file, scores and labels them.
``review``   writes a page for judging the draft without seeing ranks, scores or labels.

A person or a model may propose the topics file (a name plus match patterns). It
never supplies counts or scores. Nothing here publishes to the site.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import html
import json
import math
import os
import random
import re
import statistics
import sys
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .connectors.databricks_files import DatabricksFilesClient
from .connectors.external_x import ExternalXConfig
from .connectors.retry import RetryPolicy
from .connectors.x import XApiClient
from .connectors.youtube import VIDEO_STATS_RESOURCE, YouTubeApiClient, YouTubeApiError
from .github_stars import copies, load_snapshot
from .hot_topics_x import QUERY, ReadBudget, collect_x, score_x

WEEKS = 4
HN_MIN_POINTS = 20
REPO_MIN_STARS = 100
REPO_PAGES = 3  # GitHub search returns at most 100 per page; top 300 repositories a week
YOUNG_REPO_DAYS = 14

# A source backs a topic only at or above these levels.
HN_MIN_STORIES, HN_MIN_ENGAGEMENT, HN_SINGLE_STORY = 2, 300, 1000
REPO_MIN_OWNERS, REPO_MIN_WEEK_STARS = 2, 1000
CHANNEL_MIN = 2
RISING = 1.25  # at least a quarter above the usual weekly level in one source
# A source rising this strongly keeps its topic from being called Cooling.
SURGE_MIN_ITEMS, SURGE = 3, 2.0
LISTED, DECOYS = 10, 4  # topics that count towards the publishing rule, and lower-ranked ones mixed in
WEIGHTS = {"speed": 0.4, "size": 0.3, "spread": 0.3}

# The GitHub list ranks on GitHub alone. Stars and forks are the size.
GITHUB_WEIGHTS = {"size": 0.5, "speed": 0.25, "spread": 0.25}
GITHUB_STAR_SHARE = 0.7  # of size; the rest is forks, which are harder to fake
GITHUB_MIN_OWNERS = 3
GITHUB_FULL_SPREAD = 8  # different owners that earn the full spread score
YOUTUBE_WEIGHTS = {"spread": 0.5, "views": 0.3, "speed": 0.2}
YOUTUBE_MIN_CHANNELS = 3
YOUTUBE_FULL_SPREAD = 8  # different channels that earn the full spread score

SPAM_TEXT = re.compile(
    r"adapted from a trending|uncensored|nsfw|18\+|girlfriend|jailbreak|\bcracked?\b|破甲|破限", re.I
)
SOURCES = ("hn", "github", "youtube")
SOURCE_ONLY_LABEL = {"hn": "Debated on HN", "github": "Rising on GitHub", "youtube": "Creators are discussing"}


class HotTopicsError(RuntimeError):
    """A failure whose message never holds a token or key."""


class _HttpFailure(HotTopicsError):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.retryable = status is None or status in (403, 429) or status >= 500


class _NoQuota:
    """A manual run makes about 28 search calls; YouTube enforces the real limit."""

    def consume(self, bucket: str, units: int, endpoint: str) -> None:
        return None


def _get_json(url: str, headers: Mapping[str, str] | None = None) -> Any:
    host = url.split("/")[2]

    def operation() -> Any:
        request = Request(url, headers={"User-Agent": "social-intelligence-collector", **(headers or {})})
        try:
            with urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise _HttpFailure(error.code, f"{host} returned {error.code}") from None
        except (URLError, TimeoutError) as error:
            raise _HttpFailure(None, f"{host} unreachable: {getattr(error, 'reason', error)}") from None

    # GitHub search allows 30 requests a minute, so back off far enough to outlast it.
    policy = RetryPolicy(max_attempts=5, base_delay_seconds=4, max_delay_seconds=40)
    return policy.run(operation, lambda error: getattr(error, "retryable", False))


def _week_index(day: date, as_of: date) -> int | None:
    """0 is the seven days ending the day before ``as_of``; 1 to 3 are earlier weeks."""
    age = (as_of - day).days
    return (age - 1) // 7 if 1 <= age <= WEEKS * 7 else None


# --- collect -----------------------------------------------------------------


def collect_hn(as_of: date, get: Callable[..., Any] = _get_json) -> list[dict[str, Any]]:
    rows = {}
    for back in range(1, WEEKS * 7 + 1):
        start = int(datetime.combine(as_of - timedelta(days=back), datetime.min.time(), timezone.utc).timestamp())
        filters = f"created_at_i>={start},created_at_i<{start + 86400},points>={HN_MIN_POINTS}"
        query = urlencode({"tags": "story", "hitsPerPage": 1000, "numericFilters": filters})
        for hit in get(f"https://hn.algolia.com/api/v1/search_by_date?{query}")["hits"]:
            rows[hit["objectID"]] = {
                "id": hit["objectID"],
                "title": hit.get("title") or "",
                "date": hit["created_at"][:10],
                "points": int(hit.get("points") or 0),
                "comments": int(hit.get("num_comments") or 0),
                "url": f"https://news.ycombinator.com/item?id={hit['objectID']}",
            }
    return sorted(rows.values(), key=lambda r: r["id"])


def collect_github(as_of: date, token: str = "", get: Callable[..., Any] = _get_json) -> list[dict[str, Any]]:
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    rows = {}
    for week in range(WEEKS):
        end = as_of - timedelta(days=week * 7 + 1)
        query = quote(f"created:{end - timedelta(days=6)}..{end} stars:>={REPO_MIN_STARS}")
        for page in range(1, REPO_PAGES + 1):
            url = f"https://api.github.com/search/repositories?q={query}&sort=stars&per_page=100&page={page}"
            items = get(url, headers)["items"]
            for repo in items:
                rows[repo["full_name"]] = {
                    "name": repo["full_name"],
                    "description": repo.get("description") or "",
                    "date": repo["created_at"][:10],
                    "stars": int(repo.get("stargazers_count") or 0),
                    "forks": int(repo.get("forks_count") or 0),
                    "url": repo["html_url"],
                }
            if len(items) < 100:
                break
    return sorted(rows.values(), key=lambda r: r["name"])


def collect_youtube(as_of: date, channels: Sequence[Mapping[str, str]], client: Any) -> list[dict[str, Any]]:
    """Uploads of four minutes or more, from the search quota (100 calls a day).

    View counts come from ``videos:batchGetStats``, which has its own allowance;
    ``playlistItems`` and ``videos`` are refused for this project. ``medium`` is 4 to 20 minutes and ``long`` is over 20, which
    leaves out Shorts. Costs two calls per channel, more only past 50 uploads.
    """
    rows = {}
    for channel in channels:
        for length in ("medium", "long"):
            params = {
                "part": "snippet",
                "type": "video",
                "order": "date",
                "maxResults": "50",
                "channelId": channel["id"],
                "videoDuration": length,
                "publishedAfter": f"{as_of - timedelta(days=WEEKS * 7)}T00:00:00Z",
                "publishedBefore": f"{as_of}T00:00:00Z",
                "fields": "nextPageToken,items(id/videoId,snippet(title,publishedAt))",
            }
            for _ in range(2):
                page = client.list("search", params, bucket="search")
                for item in page.get("items", []):
                    video_id = item["id"]["videoId"]
                    rows[video_id] = {
                        "id": video_id,
                        "channel": channel["name"],
                        "title": html.unescape(item["snippet"]["title"]),
                        "date": item["snippet"]["publishedAt"][:10],
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                    }
                if not page.get("nextPageToken"):
                    break
                params = {**params, "pageToken": page["nextPageToken"]}
    ids = sorted(rows)
    try:
        for start in range(0, len(ids), 50):
            params = {"part": "statistics", "id": ",".join(ids[start:start + 50]), "fields": "items(id,statistics)"}
            for item in client.list(VIDEO_STATS_RESOURCE, params, bucket="core").get("items", []):
                if item["id"] in rows and "viewCount" in item.get("statistics", {}):
                    rows[item["id"]]["views"] = int(item["statistics"]["viewCount"])
    except YouTubeApiError as error:
        # The main list does not need views, so carry on without them.
        print(f"youtube views unavailable: {error.reason}", file=sys.stderr)
    return sorted(rows.values(), key=lambda r: r["id"])


# --- spam --------------------------------------------------------------------


def repo_quality(repo: Mapping[str, Any], owner_counts: Mapping[str, int]) -> str:
    """``drop``, ``review`` or ``ok``. Reviewed repositories are listed, not counted."""
    stars, forks = repo["stars"], repo["forks"]
    if SPAM_TEXT.search(f"{repo['name']} {repo['description']}") or (stars >= 150 and forks == 0):
        return "drop"
    if stars >= 300 and forks / stars < 0.005 or forks > stars * 0.8:
        return "review"
    if owner_counts.get(repo["name"].split("/")[0], 0) >= 4:
        return "review"
    return "ok"


# --- score -------------------------------------------------------------------


def _week_stars(repo: Mapping[str, Any], as_of: date) -> float:
    """Estimated stars gained in the last seven days by a repository under 15 days old.

    Assumes an even rate since creation. An older repository needs saved daily
    star counts, which do not exist yet, so it scores 0 and never a guess.
    """
    age = (as_of - date.fromisoformat(repo["date"])).days
    if not 1 <= age <= YOUNG_REPO_DAYS:
        return 0.0
    return repo["stars"] * min(7, age) / age


def _speed(current: float, earlier: Sequence[float]) -> float:
    """This week against the average of the earlier weeks: 1.0 is steady."""
    return (current + 1) / (sum(earlier) / len(earlier) + 1)


def _percentiles(values: Mapping[str, float]) -> dict[str, float]:
    ordered = sorted(value for value in values.values() if value > 0)
    return {
        key: (sum(other <= value for other in ordered) / len(ordered) if value > 0 else 0.0)
        for key, value in values.items()
    }


def _matcher(topic: Mapping[str, Any], key: str = "match") -> Callable[[str], bool]:
    include = [re.compile(pattern, re.I) for pattern in topic.get(key, topic["match"])]
    exclude = [re.compile(pattern, re.I) for pattern in topic.get("exclude", [])]
    return lambda text: any(p.search(text) for p in include) and not any(p.search(text) for p in exclude)


def _repo_scale(repos: Iterable[Mapping[str, Any]], as_of: date) -> list[float]:
    """Per-week factors that make repository counts comparable.

    Each week holds the top 300 before spam is removed, and spam takes a very
    different share from week to week, so counts are scaled to the average week.
    """
    totals = [0] * WEEKS
    for repo in repos:
        index = _week_index(date.fromisoformat(repo["date"]), as_of)
        if index is not None:
            totals[index] += 1
    average = sum(totals) / WEEKS
    return [average / total if total else 0.0 for total in totals]


def _assign(
    topics: Sequence[Mapping[str, Any]], data: Mapping[str, Any], repos: Sequence[Mapping[str, Any]]
) -> dict[str, dict[str, list[Mapping[str, Any]]]]:
    """Give each item to the first topic in the file that matches it, so none counts twice."""
    owned: dict[str, dict[str, list[Mapping[str, Any]]]] = {t["id"]: {s: [] for s in SOURCES} for t in topics}
    # Repository descriptions often list every tool they support, so a broad topic
    # can set narrower ``repoMatch`` patterns.
    rows = {"hn": data["hn"], "github": repos, "youtube": data["youtube"]}
    for source in SOURCES:
        key = "repoMatch" if source == "github" else "match"
        matchers = [(topic["id"], _matcher(topic, key)) for topic in topics]
        for row in rows[source]:
            text = f"{row['name']} {row['description']}" if source == "github" else row["title"]
            owner = next((topic_id for topic_id, matches in matchers if matches(text)), None)
            if owner is not None:
                owned[owner][source].append(row)
    return owned


def _measure(owned: Mapping[str, Sequence[Mapping[str, Any]]], repos: Sequence[Mapping[str, Any]], as_of: date):
    def weeks(rows: Iterable[Mapping[str, Any]]) -> list[list[Mapping[str, Any]]]:
        out: list[list[Mapping[str, Any]]] = [[] for _ in range(WEEKS)]
        for row in rows:
            index = _week_index(date.fromisoformat(row["date"]), as_of)
            if index is not None:
                out[index].append(row)
        return out

    hn, videos, code = weeks(owned["hn"]), weeks(owned["youtube"]), weeks(owned["github"])
    scaled = [len(week) * factor for week, factor in zip(code, _repo_scale(repos, as_of))]
    channels = [len({row["channel"] for row in week}) for week in videos]
    engagement = sum(row["points"] + row["comments"] for row in hn[0])
    top_story = max((row["points"] + row["comments"] for row in hn[0]), default=0)
    young = [row for week in code for row in week if _week_stars(row, as_of) > 0]
    week_stars = sum(_week_stars(row, as_of) for row in young)
    owners = len({row["name"].split("/")[0] for row in young})
    backed = {
        "hn": (len(hn[0]) >= HN_MIN_STORIES and engagement >= HN_MIN_ENGAGEMENT) or top_story >= HN_SINGLE_STORY,
        "github": owners >= REPO_MIN_OWNERS and week_stars >= REPO_MIN_WEEK_STARS,
        "youtube": channels[0] >= CHANNEL_MIN,
    }
    speed = {
        "hn": _speed(len(hn[0]), [len(week) for week in hn[1:]]),
        "github": _speed(scaled[0], scaled[1:]),
        "youtube": _speed(channels[0], channels[1:]),
    }
    this_week = {"hn": len(hn[0]), "github": scaled[0], "youtube": channels[0]}
    last_week = {"hn": len(hn[1]), "github": scaled[1], "youtube": channels[1]}
    items = {"hn": len(hn[0]), "github": len(code[0]), "youtube": channels[0]}
    return {
        "backed": backed,
        "speed": speed,
        # Slower than usual, or under half of last week: last week's news is not hot.
        "slowing": {s: speed[s] < 1 or this_week[s] < last_week[s] / 2 for s in SOURCES},
        # At least double both last week and its usual level.
        "surging": {
            s: items[s] >= SURGE_MIN_ITEMS and speed[s] >= SURGE and this_week[s] >= SURGE * last_week[s]
            for s in SOURCES
        },
        "size": {"hn": engagement, "github": week_stars, "youtube": channels[0]},
        "voices": len(hn[0]) + owners + channels[0],
        "counts": {
            "hnStories": [len(week) for week in hn],
            "hnEngagement": engagement,
            "newRepos": [len(week) for week in code],
            "estimatedWeekStars": round(week_stars),
            "channels": channels,
        },
        "evidence": {
            "hn": sorted(hn[0], key=lambda r: -(r["points"] + r["comments"]))[:4],
            "github": sorted(young, key=lambda r: -r["stars"])[:4],
            "youtube": sorted(videos[0], key=lambda r: (r["date"], r["id"]), reverse=True)[:5],
        },
    }


def label_for(
    backed: Mapping[str, bool],
    speed: Mapping[str, float],
    slowing: Mapping[str, bool],
    surging: Mapping[str, bool],
) -> str:
    sources = [source for source in SOURCES if backed[source]]
    if not sources:
        return "Too little evidence"
    surge = any(surging[source] for source in sources)
    if not surge and 2 * sum(slowing[source] for source in sources) >= len(sources):
        return "Cooling"
    if all(speed[source] < RISING for source in sources):
        return "Steady"
    return "Hot" if len(sources) >= 2 else SOURCE_ONLY_LABEL[sources[0]]


def score(data: Mapping[str, Any], topics: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    ids = [topic["id"] for topic in topics]
    if len(set(ids)) != len(ids):
        raise HotTopicsError("topic ids must be unique")
    as_of = date.fromisoformat(data["asOf"])
    owners: dict[str, int] = {}
    for repo in data["github"]:
        owner = repo["name"].split("/")[0]
        owners[owner] = owners.get(owner, 0) + 1
    quality = {repo["name"]: repo_quality(repo, owners) for repo in data["github"]}
    good = [repo for repo in data["github"] if quality[repo["name"]] == "ok"]

    owned = _assign(topics, data, good)
    measured = {topic["id"]: _measure(owned[topic["id"]], good, as_of) for topic in topics}
    ranks = {s: _percentiles({key: m["size"][s] for key, m in measured.items()}) for s in SOURCES}
    results = []
    for topic in topics:
        m = measured[topic["id"]]
        used = [source for source in SOURCES if m["backed"][source]]
        parts = {"speed": 0.0, "size": 0.0, "spread": 0.0}
        if used:
            # Four times the usual weekly level, or more, earns the full speed score.
            growth = [min(max(math.log2(m["speed"][s]), 0), 2) / 2 for s in used]
            parts["speed"] = sum(growth) / len(used)
            parts["size"] = sum(ranks[s][topic["id"]] for s in used) / len(used)
            parts["spread"] = 0.5 * len(used) / len(SOURCES) + 0.5 * min(1.0, m["voices"] / 20)
        results.append({
            "id": topic["id"],
            "name": topic["name"],
            "summary": topic.get("summary", ""),
            "label": label_for(m["backed"], m["speed"], m["slowing"], m["surging"]),
            "score": round(100 * sum(WEIGHTS[key] * value for key, value in parts.items())),
            "parts": {key: round(value, 2) for key, value in parts.items()},
            "sources": used,
            "counts": m["counts"],
            "evidence": m["evidence"],
        })
    order = {"Steady": 1, "Cooling": 2, "Too little evidence": 3}
    results.sort(key=lambda r: (order.get(r["label"], 0), -r["score"], r["id"]))
    return {
        "status": "draft: not reviewed, not published",
        "asOf": data["asOf"],
        "weekStart": (as_of - timedelta(days=7)).isoformat(),
        "weekEnd": (as_of - timedelta(days=1)).isoformat(),
        "collected": {
            "hn": len(data["hn"]),
            "youtube": len(data["youtube"]),
            "github": len(data["github"]),
            "githubDropped": sum(value == "drop" for value in quality.values()),
            "githubReview": sum(value == "review" for value in quality.values()),
        },
        "topics": results,
        # The input that produced this draft, so it can be scored again.
        "topicsFile": list(topics),
    }


def score_github(
    data: Mapping[str, Any], topics: Sequence[Mapping[str, Any]], established: Sequence[Mapping[str, Any]] = ()
) -> dict[str, Any]:
    """Rank topics among new repositories by GitHub signals only.

    ``established`` is a star snapshot, used to drop copies of bigger projects.
    """
    if len({topic["id"] for topic in topics}) != len(topics):
        raise HotTopicsError("topic ids must be unique")
    as_of = date.fromisoformat(data["asOf"])
    owners: dict[str, int] = {}
    for repo in data["github"]:
        owner = repo["name"].split("/")[0]
        owners[owner] = owners.get(owner, 0) + 1
    good = [repo for repo in data["github"] if repo_quality(repo, owners) == "ok"]
    copied = copies(good, established)
    good = [repo for repo in good if repo["name"] not in copied]
    scale = _repo_scale(good, as_of)
    owned = _assign(topics, {"hn": [], "youtube": []}, good)

    rows = {}
    for topic in topics:
        weeks: list[list[Mapping[str, Any]]] = [[] for _ in range(WEEKS)]
        for repo in owned[topic["id"]]["github"]:
            index = _week_index(date.fromisoformat(repo["date"]), as_of)
            if index is not None:
                weeks[index].append(repo)
        scaled = [len(week) * factor for week, factor in zip(weeks, scale)]
        young = [repo for week in weeks for repo in week if _week_stars(repo, as_of) > 0]
        rows[topic["id"]] = {
            "weeks": weeks,
            "young": young,
            "speed": _speed(scaled[0], scaled[1:]),
            "stars": sum(_week_stars(repo, as_of) for repo in young),
            "forks": float(sum(repo["forks"] for repo in young)),
            "owners": len({repo["name"].split("/")[0] for repo in weeks[0]}),
        }
    stars = _percentiles({key: row["stars"] for key, row in rows.items()})
    forks = _percentiles({key: row["forks"] for key, row in rows.items()})

    results = []
    for topic in topics:
        row = rows[topic["id"]]
        if row["owners"] < GITHUB_MIN_OWNERS:
            label = "Too little evidence"
        elif row["speed"] >= RISING:
            label = "Rising"
        else:
            label = "Steady" if row["speed"] >= 1 else "Cooling"
        parts = {
            "size": GITHUB_STAR_SHARE * stars[topic["id"]] + (1 - GITHUB_STAR_SHARE) * forks[topic["id"]],
            "speed": min(max(math.log2(row["speed"]), 0), 2) / 2,
            "spread": min(1.0, row["owners"] / GITHUB_FULL_SPREAD),
        }
        results.append({
            "id": topic["id"],
            "name": topic["name"],
            "summary": topic.get("summary", ""),
            "label": label,
            "score": round(100 * sum(GITHUB_WEIGHTS[key] * value for key, value in parts.items())),
            "parts": {key: round(value, 2) for key, value in parts.items()},
            "newRepos": [len(week) for week in row["weeks"]],
            "owners": row["owners"],
            "estimatedWeekStars": round(row["stars"]),
            "repos": sorted(row["weeks"][0], key=lambda repo: -repo["stars"]),
        })
    order = {"Cooling": 1, "Too little evidence": 2}
    results.sort(key=lambda r: (order.get(r["label"], 0), -r["score"], r["id"]))
    return {
        "status": "draft: not reviewed, not published",
        "asOf": data["asOf"],
        "weekStart": (as_of - timedelta(days=7)).isoformat(),
        "weekEnd": (as_of - timedelta(days=1)).isoformat(),
        "copiesDropped": sorted(copied),
        "topics": results,
        "topicsFile": list(topics),
    }


def _view_lift(videos: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Each video's views against its channel's usual, so big channels do not decide the list."""
    channels: dict[str, list[int]] = {}
    for video in videos:
        if "views" in video:
            channels.setdefault(video["channel"], []).append(video["views"])
    return {
        video["id"]: video["views"] / max(1, statistics.median(channels[video["channel"]]))
        for video in videos
        if "views" in video
    }


def score_youtube(data: Mapping[str, Any], topics: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Rank topics by how many followed channels cover them, then by views and growth.

    View counts stay out of the result: YouTube limits how long they may be kept.
    """
    if len({topic["id"] for topic in topics}) != len(topics):
        raise HotTopicsError("topic ids must be unique")
    as_of = date.fromisoformat(data["asOf"])
    owned = _assign(topics, {"hn": [], "youtube": data["youtube"]}, [])
    lift = _view_lift(data["youtube"])
    this_week = [v for v in data["youtube"] if _week_index(date.fromisoformat(v["date"]), as_of) == 0]
    # Without views for nearly every video a comparison would be unfair, so leave them out.
    use_views = bool(this_week) and sum(v["id"] in lift for v in this_week) >= 0.9 * len(this_week)
    weights = dict(YOUTUBE_WEIGHTS) if use_views else {**YOUTUBE_WEIGHTS, "views": 0.0}
    total = sum(weights.values())

    rows = {}
    for topic in topics:
        weeks: list[list[Mapping[str, Any]]] = [[] for _ in range(WEEKS)]
        for video in owned[topic["id"]]["youtube"]:
            index = _week_index(date.fromisoformat(video["date"]), as_of)
            if index is not None:
                weeks[index].append(video)
        rows[topic["id"]] = (weeks, [len({video["channel"] for video in week}) for week in weeks])
    views = _percentiles({
        key: statistics.median([lift[v["id"]] for v in weeks[0] if v["id"] in lift] or [0.0])
        for key, (weeks, _) in rows.items()
    })
    results = []
    for topic in topics:
        weeks, channels = rows[topic["id"]]
        speed = _speed(channels[0], channels[1:])
        if channels[0] < YOUTUBE_MIN_CHANNELS:
            label = "Too little evidence"
        elif speed >= RISING:
            label = "Rising"
        else:
            label = "Steady" if speed >= 1 else "Cooling"
        parts = {
            "spread": min(1.0, channels[0] / YOUTUBE_FULL_SPREAD),
            "views": views[topic["id"]],
            "speed": min(max(math.log2(speed), 0), 2) / 2,
        }
        results.append({
            "id": topic["id"],
            "name": topic["name"],
            "summary": topic.get("summary", ""),
            "label": label,
            "score": round(100 * sum(weights[key] * value for key, value in parts.items()) / total),
            "channels": channels,
            "videos": [
                {key: video[key] for key in ("title", "channel", "date", "url")}
                for video in sorted(weeks[0], key=lambda v: (-lift.get(v["id"], 0.0), v["id"]))
            ],
        })
    order = {"Cooling": 1, "Too little evidence": 2}
    results.sort(key=lambda r: (order.get(r["label"], 0), -r["score"], r["id"]))
    matched = {v["id"] for weeks, _ in rows.values() for v in weeks[0]}
    return {
        "status": "draft: not reviewed, not published",
        "asOf": data["asOf"],
        "weekStart": (as_of - timedelta(days=7)).isoformat(),
        "weekEnd": (as_of - timedelta(days=1)).isoformat(),
        "viewsUsed": use_views,
        "videosThisWeek": len(this_week),
        "unmatched": [v["title"] for v in this_week if v["id"] not in matched],
        "topics": results,
        "topicsFile": list(topics),
    }


# --- review ------------------------------------------------------------------

REVIEW_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Hot topics to judge</title>
<style>
:root{color-scheme:light dark}
body{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:auto;padding:24px 20px 0}
h1{line-height:1.15}h2{font-size:20px;margin:0}
section{border-top:1px solid #8888;padding:20px 0}a{color:inherit}ul{padding-left:20px}
button{font:inherit;font-weight:700;min-height:44px;padding:0 16px;margin-right:8px;border:2px solid;border-radius:8px;
background:none;color:inherit;cursor:pointer}
button[aria-pressed=true]{background:CanvasText;color:Canvas}button:disabled{opacity:.45;cursor:default}
footer{position:sticky;bottom:0;background:Canvas;border-top:2px solid;padding:12px 0}
textarea{width:100%;height:220px}
</style></head><body>
<h1>Which of these were hot, __WEEK__?</h1>
<p>__COUNT__ topics in random order. Mark every one. Ranks, scores and labels stay hidden until you have answered.</p>
__TOPICS__
<p id="blocked" hidden>Copying was blocked. Select this text instead:<textarea id="text" readonly></textarea></p>
<footer><button id="copy" disabled>Copy my answers</button> <span id="left" aria-live="polite"></span></footer>
<script>{
const key='hot-topics-review-__AS_OF__',topics=[...document.querySelectorAll('section')],$=id=>document.getElementById(id);
let answers={};try{answers=JSON.parse(localStorage.getItem(key))||{}}catch{}
const draw=()=>{let left=0;for(const t of topics){if(!answers[t.id])left++;
for(const b of t.querySelectorAll('button'))b.setAttribute('aria-pressed',answers[t.id]===b.value)}
$('copy').disabled=left>0;$('left').textContent=left?left+' left':'All answered'};
document.addEventListener('click',e=>{const b=e.target.closest('section button');if(!b)return;
answers[b.closest('section').id]=b.value;try{localStorage.setItem(key,JSON.stringify(answers))}catch{}draw()});
$('copy').onclick=async()=>{const text='My hot-topic answers, __WEEK__:\\n'+topics.map(t=>
t.querySelector('h2').textContent+': '+answers[t.id]).join('\\n');
try{await navigator.clipboard.writeText(text);$('left').textContent='Copied. Paste it in the chat'}
catch{$('blocked').hidden=false;$('text').value=text;$('text').select()}};
draw()}</script></body></html>
"""


def review_page(draft: Mapping[str, Any]) -> str:
    """A page of the top ten and four lower topics, shuffled, with nothing that shows which is which."""
    ranked = [topic for topic in draft["topics"] if topic["sources"]]
    needed = LISTED + DECOYS
    if len(ranked) < needed:
        raise HotTopicsError(f"a review needs {needed} topics with enough evidence, found {len(ranked)}")
    chosen = ranked[:needed]
    # Seeded by the week, so building the page again keeps the same order.
    random.Random(draft["asOf"]).shuffle(chosen)
    sections = []
    for topic in chosen:
        links = "".join(
            f'<li><a href="{html.escape(row["url"])}">{html.escape(row.get("title") or row["name"])}</a></li>'
            for source in SOURCES
            for row in topic["evidence"][source][:2]
            if row["url"].startswith("https://")
        )
        sections.append(
            f'<section id="{html.escape(topic["id"])}"><h2>{html.escape(topic["name"])}</h2>'
            f'<p>{html.escape(topic["summary"])}</p><ul>{links}</ul>'
            '<button value="hot">Hot</button><button value="not hot">Not hot</button></section>'
        )
    values = {
        "__WEEK__": f"{draft['weekStart']} to {draft['weekEnd']}",
        "__COUNT__": str(needed),
        "__AS_OF__": draft["asOf"],
        "__TOPICS__": "\n".join(sections),  # last, so topic text is never treated as a placeholder
    }
    page = REVIEW_PAGE
    for name, value in values.items():
        page = page.replace(name, value)
    return page


# --- command line ------------------------------------------------------------


def _load(path: str) -> Any:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write(path: str, value: Any) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def _collect_x(args: argparse.Namespace) -> int:
    now = datetime.now(timezone.utc)
    as_of = date.fromisoformat(args.as_of) if args.as_of else now.date()
    missing = [
        name for name in ("X_BEARER_TOKEN", "DATABRICKS_HOST", "DATABRICKS_TOKEN") if not os.environ.get(name, "").strip()
    ]
    if missing:
        raise HotTopicsError(f"{', '.join(missing)} must be set")
    # The same checkpoint file as the X collector, so both share one read budget.
    config = ExternalXConfig(
        databricks_host=os.environ["DATABRICKS_HOST"],
        databricks_token=os.environ["DATABRICKS_TOKEN"],
        x_bearer_token=os.environ["X_BEARER_TOKEN"],
        catalog=os.environ.get("DATABRICKS_CATALOG", "dev"),
        schema=os.environ.get("DATABRICKS_SCHEMA", "social_intelligence_dev"),
        tenant_id=os.environ.get("SOCIAL_TENANT_ID", "demo"),
        source_id=os.environ.get("X_SOURCE_ID", "x-api-v2"),
        search_expression=QUERY,
    )
    files = DatabricksFilesClient(host=config.databricks_host, token=config.databricks_token)
    budget = ReadBudget(files, config.checkpoint_path, now)
    client = XApiClient(bearer_token=config.x_bearer_token, retry_policy=RetryPolicy(), max_requests_per_run=14)
    posts = collect_x(as_of, now, client, budget)
    _write(args.out, {"asOf": as_of.isoformat(), "x": posts})
    print(json.dumps({"asOf": as_of.isoformat(), "x": len(posts), "readsThisMonth": budget.used_this_month}))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build an unpublished weekly hot-topic draft")
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("--channels", required=True)
    collect.add_argument("--as-of", help="YYYY-MM-DD; the week ends the day before (default: today, UTC)")
    collect.add_argument("--out", required=True)
    rank = commands.add_parser("score")
    rank.add_argument("--data", required=True)
    rank.add_argument("--topics", required=True)
    rank.add_argument("--out", required=True)
    github = commands.add_parser("score-github")
    github.add_argument("--data", required=True)
    github.add_argument("--topics", required=True)
    github.add_argument("--stars", help="a star snapshot, to drop copies of bigger projects")
    github.add_argument("--out", required=True)
    youtube = commands.add_parser("score-youtube")
    youtube.add_argument("--data", required=True)
    youtube.add_argument("--topics", required=True)
    youtube.add_argument("--out", required=True)
    x_posts = commands.add_parser("collect-x")
    x_posts.add_argument("--as-of", help="YYYY-MM-DD; the week ends the day before (default: today, UTC)")
    x_posts.add_argument("--out", required=True)
    x_rank = commands.add_parser("score-x")
    x_rank.add_argument("--data", required=True)
    x_rank.add_argument("--topics", required=True)
    x_rank.add_argument("--out", required=True)
    review = commands.add_parser("review")
    review.add_argument("--draft", required=True)
    review.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "score":
            _write(args.out, score(_load(args.data), _load(args.topics)))
            return 0
        if args.command == "score-github":
            _write(args.out, score_github(
                _load(args.data), _load(args.topics), load_snapshot(args.stars)["repos"] if args.stars else ()
            ))
            return 0
        if args.command == "score-youtube":
            _write(args.out, score_youtube(_load(args.data), _load(args.topics)))
            return 0
        if args.command == "score-x":
            _write(args.out, score_x(_load(args.data), _load(args.topics)))
            return 0
        if args.command == "collect-x":
            return _collect_x(args)
        if args.command == "review":
            page = review_page(_load(args.draft))
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(page)
            return 0
        as_of = date.fromisoformat(args.as_of) if args.as_of else datetime.now(timezone.utc).date()
        key = os.environ.get("YOUTUBE_API_KEY", "")
        if not key.strip():
            raise HotTopicsError("YOUTUBE_API_KEY must be set")
        client = YouTubeApiClient(api_key=key, quota=_NoQuota(), retry_policy=RetryPolicy())
        data = {
            "asOf": as_of.isoformat(),
            "youtube": collect_youtube(as_of, _load(args.channels), client),
            "hn": collect_hn(as_of),
            "github": collect_github(as_of, os.environ.get("GITHUB_TOKEN", "")),
        }
        empty = [source for source in SOURCES if not data[source]]
        if empty:
            raise HotTopicsError(f"no items from: {', '.join(empty)}")
        _write(args.out, data)
        print(json.dumps({"asOf": data["asOf"], **{source: len(data[source]) for source in SOURCES}}))
        return 0
    except (RuntimeError, OSError, ValueError, KeyError) as error:
        print(f"hot topics failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
