"""Content-type facet: one label per post (talk, release, tutorial, ...).

Rules are data (``control_content_type_rules``) matched in Spark SQL by
``02_build_analytics.py``; this module is the reference implementation and test
oracle. The lowest (priority, rule_id) enabled rule that matches wins; a post that
matches nothing is ``other``. The rules have no human labels yet.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from social_intelligence.topic_rules import match_text, validate_pattern

FACET_VERSION = "content-types-v1"
OTHER = "other"
_ID = re.compile(r"[a-z][a-z0-9_]*")


@dataclass(frozen=True)
class ContentTypeRule:
    content_type: str
    rule_id: str
    priority: int
    pattern: str
    exclude_pattern: str = ""
    enabled: bool = True
    note: str = ""

    def __post_init__(self) -> None:
        if not _ID.fullmatch(self.content_type) or self.content_type == OTHER:
            raise ValueError(f"invalid content_type: {self.content_type!r}")
        if not _ID.fullmatch(self.rule_id):
            raise ValueError(f"invalid rule_id: {self.rule_id!r}")
        validate_pattern(self.pattern)
        if self.exclude_pattern:
            validate_pattern(self.exclude_pattern)

    def matches(self, text: str) -> bool:
        if not self.enabled or re.search(self.pattern, text) is None:
            return False
        return not (self.exclude_pattern and re.search(self.exclude_pattern, text))


CONTENT_TYPE_SEED: tuple[ContentTypeRule, ...] = (
    ContentTypeRule("event_talk", "event_talk_terms", 10,
                    r"\b(keynote|conference|summit|meetup|webinar|podcast|episode|interview|fireside chat|panel discussion|livestream|live stream)\b"),
    ContentTypeRule("release_news", "release_news_terms", 20,
                    r"\b(releas(e|ed|es|ing)|launch(ed|es|ing)?|announc(e|es|ed|ing|ement)|introducing|now available|now in (beta|preview)|general availability|changelog)\b"),
    ContentTypeRule("tutorial", "tutorial_terms", 30,
                    r"\b(tutorials?|how to|how-to|step[- ]by[- ]step|crash course|courses?|beginners?|from scratch|walkthrough|guide|getting started|hands[- ]on|build (a|an|your))\b"),
    ContentTypeRule("comparison", "comparison_terms", 40,
                    r"\b(vs\.?|versus|compared?|comparison|alternatives? to|which (one|framework|is better))\b"),
    ContentTypeRule("demo_showcase", "demo_showcase_terms", 50,
                    r"\b(demo|showcase|i built|we built|built (a|an|my)|open[- ]sourced)\b"),
    ContentTypeRule("opinion_analysis", "opinion_analysis_terms", 60,
                    r"\b(why|lessons|learned|mistakes|opinion|hot take|thoughts on|the problem with|myths?|truth about|deep dive|analysis)\b"),
)

_rule_ids = [r.rule_id for r in CONTENT_TYPE_SEED]
_priorities = [r.priority for r in CONTENT_TYPE_SEED]
if len(set(_rule_ids)) != len(_rule_ids):
    raise ValueError("duplicate rule_id in CONTENT_TYPE_SEED")
if len(set(_priorities)) != len(_priorities):
    raise ValueError("duplicate priority in CONTENT_TYPE_SEED")


def content_type(content_text: str | None, rules: Iterable[ContentTypeRule] = CONTENT_TYPE_SEED) -> tuple[str, str]:
    """``(content_type, rule_id)`` of the first matching rule, else ``(OTHER, "")``."""
    text = match_text(content_text)
    for rule in sorted(rules, key=lambda r: (r.priority, r.rule_id)):
        if rule.matches(text):
            return rule.content_type, rule.rule_id
    return OTHER, ""


def seed_tuples() -> list[tuple]:
    """Rows for ``control_content_type_rules`` without the tenant, in column order."""
    return [
        (FACET_VERSION, r.content_type, r.rule_id, r.priority, r.pattern, r.exclude_pattern, r.enabled, r.note)
        for r in CONTENT_TYPE_SEED
    ]
