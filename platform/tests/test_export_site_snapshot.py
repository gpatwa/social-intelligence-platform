import importlib.util
import io
import json
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_site_snapshot.py"
spec = importlib.util.spec_from_file_location("export_site_snapshot", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TOTALS = [("youtube", 264), ("x", 111)]
TOPICS = [
    ("youtube", "governance_security", 95), ("x", "governance_security", 28),
    ("youtube", "reliability", 52), ("x", "reliability", 3),
    ("youtube", "evals", 20), ("x", "evals", 9),
    ("youtube", "framework", 12), ("x", "framework", 17),
    ("youtube", "mcp", 8), ("x", "mcp", 15),
    ("youtube", "build_vs_buy", 1), ("x", "build_vs_buy", 1),
    ("youtube", None, 76),
]
RELEASES = [
    ("langchain-ai/langgraph", 10), ("crewAIInc/crewAI", 9), ("pydantic/pydantic-ai", 8),
    ("openai/openai-agents-python", 6), ("google/adk-python", 4), ("microsoft/agent-framework", 2),
    ("modelcontextprotocol/servers", 4), ("other/repo", 99),
]
CANDS = [
    ("x", "mcp", "2026-12-10", "https://x.com/i/web/status/1"),
    ("x", "evals", "2026-12-10", "https://x.com/i/web/status/2"),
    ("youtube", "governance_security", "2026-12-11", "https://www.youtube.com/watch?v=abc"),
]


class BuildSnapshotTests(unittest.TestCase):
    def build(self, **kw):
        args = dict(totals=TOTALS, topic_counts=TOPICS, releases=RELEASES, candidates=CANDS, as_of="2026-12-11")
        args.update(kw)
        return mod.build_snapshot(**args)

    def test_expected_dict(self):
        snap = self.build()
        self.assertEqual(snap["asOf"], "2026-12-11")
        self.assertEqual(snap["window"], "30 days")
        self.assertEqual((snap["youtubeTotal"], snap["xTotal"]), (264, 111))
        self.assertEqual(
            [(t["id"], t["youtubePosts"], t["xPosts"]) for t in snap["topics"]],
            [("governance_security", 95, 28), ("reliability", 52, 3), ("evals", 20, 9),
             ("framework", 12, 17), ("mcp", 8, 15), ("build_vs_buy", 1, 1)],
        )
        by_id = {t["id"]: t for t in snap["topics"]}
        self.assertEqual(by_id["framework"]["github"], "39 releases across 6 framework repos in 30 days")
        self.assertEqual(by_id["mcp"]["github"], "4 releases in the reference servers repo in 30 days")
        self.assertNotIn("github", by_id["evals"])
        self.assertEqual(
            snap["evidence"],
            [
                {"platform": "YouTube", "topic": "Governance and security", "published": "2026-12-11",
                 "url": "https://www.youtube.com/watch?v=abc"},
                {"platform": "X", "topic": "MCP", "published": "2026-12-10", "url": "https://x.com/i/web/status/1"},
                {"platform": "X", "topic": "Evals", "published": "2026-12-10", "url": "https://x.com/i/web/status/2"},
            ],
        )
        json.dumps(snap)

    def test_sorting_ties_by_id(self):
        topics = [("youtube", "mcp", 5), ("youtube", "evals", 5), ("youtube", "reliability", 9)]
        snap = self.build(topic_counts=topics)
        self.assertEqual([t["id"] for t in snap["topics"][:3]], ["reliability", "evals", "mcp"])
        self.assertEqual(len(snap["topics"]), 6)

    def test_github_omitted_when_zero_and_k_counts_repos(self):
        snap = self.build(releases=[("langchain-ai/langgraph", 3), ("crewAIInc/crewAI", 2)])
        by_id = {t["id"]: t for t in snap["topics"]}
        self.assertEqual(by_id["framework"]["github"], "5 releases across 2 framework repos in 30 days")
        self.assertNotIn("github", by_id["mcp"])
        snap = self.build(releases=[])
        self.assertTrue(all("github" not in t for t in snap["topics"]))

    def test_evidence_distinct_topics_newest_first(self):
        cands = [
            ("x", "mcp", "2026-12-09", "https://x.com/a"),
            ("x", "mcp", "2026-12-11", "https://x.com/b"),
            ("x", "evals", "2026-12-10", "https://x.com/c"),
            ("youtube", "reliability", "2026-12-08", "https://www.youtube.com/watch?v=1"),
            ("youtube", "framework", "2026-12-07", "https://www.youtube.com/watch?v=2"),
        ]
        ev = self.build(candidates=cands)["evidence"]
        topics = [e["topic"] for e in ev]
        self.assertEqual(len(set(topics)), len(topics))
        self.assertLessEqual(len(ev), 3)
        self.assertEqual([e["published"] for e in ev], sorted((e["published"] for e in ev), reverse=True))
        self.assertEqual({e["platform"] for e in ev}, {"X", "YouTube"})
        self.assertEqual(ev[0]["url"], "https://x.com/b")

    def test_includes_youtube_even_if_x_is_newer(self):
        cands = [
            ("x", "mcp", "2026-12-11", "https://x.com/1"),
            ("x", "evals", "2026-12-11", "https://x.com/2"),
            ("x", "reliability", "2026-12-11", "https://x.com/3"),
            ("youtube", "framework", "2026-12-05", "https://www.youtube.com/watch?v=z"),
        ]
        ev = self.build(candidates=cands)["evidence"]
        self.assertEqual(len(ev), 3)
        self.assertIn("YouTube", {e["platform"] for e in ev})
        self.assertIn("X", {e["platform"] for e in ev})

    def test_bad_urls_dropped(self):
        cands = CANDS + [
            ("x", "reliability", "2026-12-12", "https://evil.example/x"),
            ("youtube", "framework", "2026-12-12", "http://www.youtube.com/watch?v=1"),
            ("x", "framework", "2026-12-12", None),
        ]
        urls = [e["url"] for e in self.build(candidates=cands)["evidence"]]
        self.assertTrue(all(u.startswith(("https://x.com/", "https://www.youtube.com/")) for u in urls))
        self.assertNotIn("https://evil.example/x", urls)

    def test_raises_on_zero_totals(self):
        with self.assertRaises(mod.SnapshotError):
            self.build(totals=[("youtube", 0), ("x", 0)])
        with self.assertRaises(mod.SnapshotError):
            self.build(totals=[])

    def test_raises_on_empty_evidence(self):
        with self.assertRaises(mod.SnapshotError):
            self.build(candidates=[])
        with self.assertRaises(mod.SnapshotError):
            self.build(candidates=[("x", "mcp", "2026-12-10", "https://evil.example/")])


def arow(eid, name, repo, stars, growth=10, forks=5, rel=1, last="2026-12-08", men=2, snap="2026-12-10"):
    return (eid, name, repo, men, stars, forks, growth, rel, last, snap)


class AdoptionTests(unittest.TestCase):
    def build(self, **kw):
        args = dict(totals=TOTALS, topic_counts=TOPICS, releases=RELEASES, candidates=CANDS, as_of="2026-12-11")
        args.update(kw)
        return mod.build_snapshot(**args)

    def test_without_adoption_still_works(self):
        snap = self.build()
        self.assertEqual(snap["adoption"], [])
        self.assertIsNone(snap["adoptionAsOf"])

    def test_sort_stars_desc_nulls_last_then_name(self):
        rows = [arow("b", "B", "o/b", 5), arow("n", "N", "o/n", None), arow("a", "A", "o/a", 5), arow("c", "C", "o/c", 9)]
        snap = self.build(adoption=rows)
        self.assertEqual([i["name"] for i in snap["adoption"]], ["C", "A", "B", "N"])

    def test_negative_growth_is_reset(self):
        snap = self.build(adoption=[arow("m", "M", "o/m", 268, growth=-14350), arow("k", "K", "o/k", 1, growth=0)])
        by = {i["name"]: i for i in snap["adoption"]}
        self.assertIsNone(by["M"]["starsGrowth30d"])
        self.assertTrue(by["M"]["starsReset"])
        self.assertEqual(by["K"]["starsGrowth30d"], 0)
        self.assertFalse(by["K"]["starsReset"])

    def test_null_releases_and_mentions_become_zero(self):
        row = ("x", "X", "o/x", None, 3, 1, 2, None, None, "2026-12-10")
        item = self.build(adoption=[row])["adoption"][0]
        self.assertEqual((item["releases30d"], item["mentions30d"], item["lastRelease"]), (0, 0, None))
        self.assertEqual(item["repoUrl"], "https://github.com/o/x")

    def test_bad_repo_dropped(self):
        rows = [arow("a", "A", "o/a", 1), arow("b", "B", "bad repo/x", 2), arow("c", "C", "no-slash", 3), arow("d", "D", "a/b/c", 4)]
        self.assertEqual([i["name"] for i in self.build(adoption=rows)["adoption"]], ["A"])

    def test_empty_adoption_ok(self):
        snap = self.build(adoption=[])
        self.assertEqual(snap["adoption"], [])

    def test_as_of_is_max_snapshot_date(self):
        rows = [arow("a", "A", "o/a", 1, snap="2026-12-09"), arow("b", "B", "o/b", 2, snap="2026-12-10")]
        self.assertEqual(self.build(adoption=rows)["adoptionAsOf"], "2026-12-10")

    def test_adoption_query_is_built(self):
        self.assertIn("gold_entity_adoption", mod.build_queries("dev", "s")["adoption"])


class HttpTests(unittest.TestCase):
    TOKEN = "dapi-SECRET-TOKEN-123"

    def test_token_not_in_http_error(self):
        err = urllib.error.HTTPError(
            "https://h/api", 401, "Unauthorized " + self.TOKEN, {"X-Auth": self.TOKEN}, io.BytesIO(self.TOKEN.encode())
        )
        with mock.patch.object(mod.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(mod.SnapshotError) as ctx:
                mod.run_sql("https://h", self.TOKEN, "wh", "SELECT 1")
        self.assertNotIn(self.TOKEN, str(ctx.exception))
        self.assertNotIn(self.TOKEN, repr(ctx.exception))
        self.assertIn("401", str(ctx.exception))

    def test_token_not_in_generic_error(self):
        with mock.patch.object(mod.urllib.request, "urlopen", side_effect=OSError("boom " + self.TOKEN)):
            with self.assertRaises(mod.SnapshotError) as ctx:
                mod.run_sql("https://h", self.TOKEN, "wh", "SELECT 1")
        self.assertNotIn(self.TOKEN, str(ctx.exception))

    def test_polls_until_succeeded(self):
        def resp(payload):
            m = mock.MagicMock()
            m.__enter__.return_value.read.return_value = json.dumps(payload).encode()
            return m

        replies = [
            resp({"statement_id": "s1", "status": {"state": "PENDING"}}),
            resp({"statement_id": "s1", "status": {"state": "SUCCEEDED"}, "result": {"data_array": [["x", "1"]]}}),
        ]
        with mock.patch.object(mod.urllib.request, "urlopen", side_effect=replies):
            rows = mod.run_sql("https://h", self.TOKEN, "wh", "SELECT 1", sleep=lambda s: None)
        self.assertEqual(rows, [["x", "1"]])

    def test_failed_state_raises(self):
        m = mock.MagicMock()
        m.__enter__.return_value.read.return_value = json.dumps(
            {"statement_id": "s", "status": {"state": "FAILED"}}
        ).encode()
        with mock.patch.object(mod.urllib.request, "urlopen", return_value=m):
            with self.assertRaises(mod.SnapshotError):
                mod.run_sql("https://h", self.TOKEN, "wh", "SELECT 1")

    def test_identifier_validation(self):
        with self.assertRaises(mod.SnapshotError):
            mod.build_queries("dev; DROP", "ok")
        with self.assertRaises(mod.SnapshotError):
            mod.build_queries("dev", "a.b")
        self.assertIn("dev.social_intelligence_dev.silver_social_posts", mod.build_queries("dev", "social_intelligence_dev")["totals"])


if __name__ == "__main__":
    unittest.main()
