"""Daily star counts for established AI repositories, and the growth between two days.

GitHub gives a repository's total stars, not what it gained lately, so growth needs
saved counts. ``snapshot`` finds AI repositories by topic and description and saves
their totals. ``growth`` compares two snapshots.

``growth`` also reads the daily CSV files of github.com/EvanLi/Github-Ranking, which
hold the top 100 repositories per language and go back further than our own files.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import json
import math
import os
import re
import sys
import time
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.parse import quote

MIN_STARS = 1000
ACTIVE_DAYS = 30
SEARCH_CAP = 1000  # GitHub search returns at most this many results for one query
PAGE = 100
PAUSE_SECONDS = 2.1  # search allows 30 requests a minute
TOPICS = (
    "ai", "ai-agent", "ai-agents", "agent", "agents", "agentic-ai", "artificial-intelligence",
    "generative-ai", "llm", "llms", "chatgpt", "claude", "claude-code", "codex", "openai", "mcp", "rag",
)
WORDS = ("AI", "LLM", "agent", "Claude")
AI_TEXT = re.compile(
    r"\b(ai|llms?|agents?|agentic|claude|chatgpt|gpt|codex|openai|deepseek|gemini|rag|mcp|genai|"
    r"language models?|diffusion|skills?)\b|大模型|智能体",
    re.I,
)
MIN_GAIN = 200  # stars a week; below this a percentage says little
GAIN_SHARE = 0.7  # of the score; the rest is percentage growth
MIN_FORK_SHARE = 0.005  # fewer new forks than this per new star looks bought
COPY_FACTOR = 5  # a new repository with the name of one this much bigger is taken for a copy

COMMON_WORDS = {"your", "with", "from", "that", "this", "agent", "agents", "open", "source", "code"}


class GithubStarsError(RuntimeError):
    """A failure whose message never holds a token."""


# --- snapshot ----------------------------------------------------------------


def _search(query: str, low: int, high: int | None, get: Callable[[str], Any], pause: Callable[[], None]):
    """Every result of a query, split by star count when it has more than search returns."""

    def page(number: int) -> Any:
        stars = f"stars:{low}..{high}" if high is not None else f"stars:>={low}"
        pause()
        return get(
            "https://api.github.com/search/repositories?"
            f"q={quote(f'{query} {stars}')}&sort=stars&per_page={PAGE}&page={number}"
        )

    first = page(1)
    total = int(first["total_count"])
    if total > SEARCH_CAP and (high is None or high > low):
        middle = low * 2 if high is None else (low + high) // 2
        yield from _search(query, low, middle, get, pause)
        yield from _search(query, middle + 1, high, get, pause)
        return
    yield from first["items"]
    for number in range(2, min(math.ceil(total / PAGE), SEARCH_CAP // PAGE) + 1):
        items = page(number)["items"]
        yield from items
        if len(items) < PAGE:
            break


def snapshot(
    today: date, get: Callable[[str], Any], pause: Callable[[], None] = lambda: time.sleep(PAUSE_SECONDS)
) -> dict[str, Any]:
    active = f"pushed:>={today - timedelta(days=ACTIVE_DAYS)}"
    queries = [f"topic:{topic} {active}" for topic in TOPICS] + [f"{word} in:description {active}" for word in WORDS]
    repos: dict[str, dict[str, Any]] = {}
    for query in queries:
        for item in _search(query, MIN_STARS, None, get, pause):
            repos[item["full_name"]] = {
                "name": item["full_name"],
                "stars": int(item["stargazers_count"]),
                "forks": int(item["forks_count"]),
                "created": item["created_at"][:10],
                "description": (item.get("description") or "")[:300],
                "topics": item.get("topics") or [],
            }
    if not repos:
        raise GithubStarsError("GitHub returned no repositories")
    return {"date": today.isoformat(), "repos": sorted(repos.values(), key=lambda repo: repo["name"])}


def load_snapshot(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        if not path.endswith(".csv"):
            return json.load(handle)
        day = re.search(r"\d{4}-\d{2}-\d{2}", os.path.basename(path))
        if day is None:
            raise GithubStarsError("a CSV file name must hold its date")
        repos = {}
        for row in csv.DictReader(handle):
            name = row["repo_url"].removeprefix("https://github.com/")
            repos[name] = {
                "name": name, "stars": int(row["stars"]), "forks": int(row["forks"]),
                "description": row["description"], "topics": [],
            }
        return {"date": day.group(), "repos": list(repos.values())}


# --- growth ------------------------------------------------------------------


def _ranks(values: Mapping[str, float]) -> dict[str, float]:
    ordered = sorted(values.values())
    return {key: sum(other <= value for other in ordered) / len(ordered) for key, value in values.items()}


def growth(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    """Rank AI repositories present in both snapshots by stars gained per week."""
    days = (date.fromisoformat(after["date"]) - date.fromisoformat(before["date"])).days
    if not 3 <= days <= 10:
        raise GithubStarsError(f"snapshots are {days} days apart; use 3 to 10")
    old = {repo["name"]: repo for repo in before["repos"]}
    rows = []
    for repo in after["repos"]:
        earlier = old.get(repo["name"])
        words = " ".join([repo["name"].replace("-", " ").replace("_", " "), repo["description"], *repo["topics"]])
        if earlier is None or not AI_TEXT.search(words):
            continue
        gained = repo["stars"] - earlier["stars"]
        forks = repo["forks"] - earlier["forks"]
        if gained * 7 / days < MIN_GAIN:
            continue
        rows.append({
            "name": repo["name"],
            "description": repo["description"],
            "url": f"https://github.com/{repo['name']}",
            "stars": repo["stars"],
            "gained": gained,
            "percent": round(100 * gained / max(1, earlier["stars"]), 1),
            "forksGained": forks,
            "review": forks < gained * MIN_FORK_SHARE,
        })
    gain = _ranks({row["name"]: row["gained"] for row in rows})
    percent = _ranks({row["name"]: row["percent"] for row in rows})
    for row in rows:
        row["score"] = round(100 * (GAIN_SHARE * gain[row["name"]] + (1 - GAIN_SHARE) * percent[row["name"]]))
    rows.sort(key=lambda row: (row["review"], -row["score"], -row["gained"], row["name"]))
    return {
        "status": "draft: not reviewed, not published",
        "from": before["date"],
        "to": after["date"],
        "days": days,
        "compared": len(old.keys() & {repo["name"] for repo in after["repos"]}),
        "repos": rows,
    }


# --- copies ------------------------------------------------------------------


def _short(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.split("/")[-1].lower())


def _words(repo: Mapping[str, Any]) -> set[str]:
    """Telling words of the description, without the project's own name."""
    words = re.findall(r"[a-z0-9]{4,}", (repo.get("description") or "").lower())
    return {word for word in words if word not in COMMON_WORDS and word not in _short(repo["name"])}


def copies(new: Iterable[Mapping[str, Any]], established: Sequence[Mapping[str, Any]]) -> set[str]:
    """New repositories that carry the name and description of a much bigger one.

    A shared name alone is common ("skills", "atlas"), so the descriptions must agree
    too. Every other new repository of an owner caught this way is dropped as well.
    """
    new = list(new)
    biggest: dict[str, Mapping[str, Any]] = {}
    for repo in established:
        key = _short(repo["name"])
        if key and repo["stars"] > biggest.get(key, {"stars": 0})["stars"]:
            biggest[key] = repo
    found = set()
    for repo in new:
        original = biggest.get(_short(repo["name"]))
        if (
            original is not None
            and original["name"].split("/")[0].lower() != repo["name"].split("/")[0].lower()
            and original["stars"] >= COPY_FACTOR * repo["stars"]
            and len(_words(original) & _words(repo)) >= 2
        ):
            found.add(repo["name"])
    owners = {name.split("/")[0] for name in found}
    return {repo["name"] for repo in new if repo["name"].split("/")[0] in owners}


def main(argv: Sequence[str] | None = None) -> int:
    from social_intelligence.hot_topics import _get_json

    parser = argparse.ArgumentParser(description="Save and compare star counts of AI repositories")
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("snapshot")
    save.add_argument("--out", required=True)
    compare = commands.add_parser("growth")
    compare.add_argument("--before", required=True)
    compare.add_argument("--after", required=True)
    compare.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "growth":
            result = growth(load_snapshot(args.before), load_snapshot(args.after))
        else:
            headers = {"Accept": "application/vnd.github+json"}
            if os.environ.get("GITHUB_TOKEN"):
                headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
            result = snapshot(datetime.now(timezone.utc).date(), lambda url: _get_json(url, headers))
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, separators=(",", ":"))
        print(json.dumps({"repos": len(result["repos"])}))
        return 0
    except (RuntimeError, OSError, ValueError, KeyError) as error:
        print(f"github stars failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
