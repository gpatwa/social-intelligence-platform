"""Weekly hot list for X: the week's most relevant AI posts, ranked by topic.

One search per day of the week, sorted by relevancy, so posts have had time to
collect likes and no single day fills the sample. Reads are charged to the same
ledger as the X collector, so both together stay inside one monthly budget.

Post text must not be published. The workflow encrypts what ``collect_x`` returns,
and ``score_x`` returns counts and links only.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from typing import Any, Mapping, Sequence

from social_intelligence.connectors.checkpoint import ConnectorCheckpoint
from social_intelligence.connectors.x import (
    RECENT_SEARCH_MARGIN,
    RECENT_SEARCH_WINDOW,
    SEARCH_MIN_RESULTS,
    XReadLedger,
)

# Broad on purpose: it names the field and its main assistants, not topics.
QUERY = (
    '(AI OR "artificial intelligence" OR LLM OR ChatGPT OR Claude OR Gemini OR Grok) lang:en '
    "-is:retweet -is:reply -has:cashtags -crypto -airdrop -giveaway -memecoin"
)
POSTS_PER_DAY = 25  # 175 a week, so five weekly runs fit in 900 reads
WEEKLY_READS = 7 * POSTS_PER_DAY
MONTHLY_READS = 900
MIN_PEOPLE = 3
FULL_SPREAD = 8  # different people that earn the full spread score
WEIGHTS = {"size": 0.6, "spread": 0.4}


class HotTopicsXError(RuntimeError):
    """A failure whose message never holds a token."""


class ReadBudget:
    """The X collector's read ledger, kept in its checkpoint file."""

    def __init__(self, files: Any, path: str, now: datetime) -> None:
        self._files, self._path, self._now = files, path, now
        raw = files.download(path)
        self._checkpoint = (
            ConnectorCheckpoint.from_dict(json.loads(raw)) if raw is not None else ConnectorCheckpoint.empty(now)
        )
        self._ledger = XReadLedger.from_quota(
            self._checkpoint.quota, now, daily_budget=WEEKLY_READS, monthly_budget=MONTHLY_READS
        )

    @property
    def remaining(self) -> int:
        return self._ledger.remaining

    @property
    def used_this_month(self) -> int:
        return self._ledger.reads_this_month

    def charge(self, reads: int) -> None:
        """Save billed reads at once, so a later failure cannot hide them."""
        self._ledger.charge(reads)
        saved = ConnectorCheckpoint(
            cursors=self._checkpoint.cursors,
            quota={**dict(self._checkpoint.quota), **self._ledger.to_quota()},
            metadata=self._checkpoint.metadata,
            updated_at=self._now,
        )
        self._files.upload(self._path, (json.dumps(saved.to_dict(), indent=2, sort_keys=True) + "\n").encode())


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _count(value: Any) -> int:
    return max(0, int(value or 0))


def collect_x(as_of: date, now: datetime, client: Any, budget: Any) -> list[dict[str, Any]]:
    """The seven days before ``as_of``. X only searches the last seven days."""
    earliest = now - RECENT_SEARCH_WINDOW + RECENT_SEARCH_MARGIN
    midnight = datetime.combine(as_of, time(), timezone.utc)
    if midnight > now - timedelta(minutes=1):
        raise HotTopicsXError("the week has not ended yet")
    windows = [(midnight - timedelta(days=n), midnight - timedelta(days=n - 1)) for n in range(7, 0, -1)]
    windows = [(max(start, earliest), end) for start, end in windows if end > earliest]
    if len(windows) < 5:
        raise HotTopicsXError("X only searches the last seven days; collect this week sooner")
    # All or nothing: a partial week would favour the days that were read.
    if budget.remaining < len(windows) * POSTS_PER_DAY:
        raise HotTopicsXError(f"{budget.remaining} X reads left, {len(windows) * POSTS_PER_DAY} needed")
    posts: dict[str, dict[str, Any]] = {}
    for start, end in windows:
        response = client.recent_search({
            "query": QUERY,
            "start_time": _stamp(start),
            "end_time": _stamp(end),
            "max_results": str(max(SEARCH_MIN_RESULTS, POSTS_PER_DAY)),
            "sort_order": "relevancy",
            "tweet.fields": "id,text,author_id,created_at,public_metrics",
        })
        items = response.get("data", [])
        budget.charge(len(items))
        for item in items:
            metrics = item.get("public_metrics", {})
            posts[str(item["id"])] = {
                "id": str(item["id"]),
                "date": str(item["created_at"])[:10],
                # Enough to count people without keeping who they are.
                "person": sha256(str(item.get("author_id", "")).encode()).hexdigest()[:12],
                "text": str(item.get("text", "")),
                "engagement": sum(
                    _count(metrics.get(key)) for key in ("like_count", "retweet_count", "quote_count", "reply_count")
                ),
                "url": f"https://x.com/i/web/status/{item['id']}",
            }
    if not posts:
        raise HotTopicsXError("X returned no posts")
    return sorted(posts.values(), key=lambda post: post["id"])


def score_x(data: Mapping[str, Any], topics: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Rank topics by likes, reposts and replies, and by how many people posted."""
    from social_intelligence.hot_topics import _matcher, _percentiles

    if len({topic["id"] for topic in topics}) != len(topics):
        raise HotTopicsXError("topic ids must be unique")
    matchers = [(topic["id"], _matcher(topic)) for topic in topics]
    owned: dict[str, list[Mapping[str, Any]]] = {topic["id"]: [] for topic in topics}
    for post in data["x"]:
        # The first topic that matches owns the post, so none counts twice.
        owner = next((topic_id for topic_id, matches in matchers if matches(post["text"])), None)
        if owner is not None:
            owned[owner].append(post)
    best: dict[str, dict[str, int]] = {}
    for topic_id, posts in owned.items():
        people: dict[str, int] = {}
        for post in posts:
            people[post["person"]] = max(people.get(post["person"], 0), post["engagement"])
        best[topic_id] = people
    size = _percentiles({key: float(sum(people.values())) for key, people in best.items()})
    results = []
    for topic in topics:
        people = best[topic["id"]]
        parts = {"size": size[topic["id"]], "spread": min(1.0, len(people) / FULL_SPREAD)}
        results.append({
            "id": topic["id"],
            "name": topic["name"],
            "summary": topic.get("summary", ""),
            "label": "Popular on X" if len(people) >= MIN_PEOPLE else "Too little evidence",
            "score": round(100 * sum(WEIGHTS[key] * value for key, value in parts.items())),
            "posts": len(owned[topic["id"]]),
            "people": len(people),
            "engagement": sum(people.values()),
            "evidence": [
                {"url": post["url"], "date": post["date"], "engagement": post["engagement"]}
                for post in sorted(owned[topic["id"]], key=lambda post: -post["engagement"])[:5]
            ],
        })
    results.sort(key=lambda r: (r["label"] == "Too little evidence", -r["score"], r["id"]))
    as_of = date.fromisoformat(data["asOf"])
    return {
        "status": "draft: not reviewed, not published",
        "asOf": data["asOf"],
        "weekStart": (as_of - timedelta(days=7)).isoformat(),
        "weekEnd": (as_of - timedelta(days=1)).isoformat(),
        "postsRead": len(data["x"]),
        "postsMatched": sum(len(posts) for posts in owned.values()),
        "topics": results,
        "topicsFile": list(topics),
    }
