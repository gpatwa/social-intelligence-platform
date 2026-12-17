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


def cov(y_cur=(100, 7), y_prev=(100, 7), x_cur=(100, 7), x_prev=(100, 7)):
    return [
        ("youtube", "current", *y_cur), ("youtube", "previous", *y_prev),
        ("x", "current", *x_cur), ("x", "previous", *x_prev),
    ]


class WeeklyTests(unittest.TestCase):
    def build(self, weekly, coverage=None, **kw):
        args = dict(totals=TOTALS, topic_counts=TOPICS, releases=RELEASES, candidates=CANDS,
                    as_of="2026-12-11", weekly=weekly, weekly_coverage=cov() if coverage is None else coverage)
        args.update(kw)
        return mod.build_snapshot(**args)

    def topic(self, snap, topic_id="mcp", platform="youtube"):
        return next(t for t in snap["weekly"]["topics"] if t["id"] == topic_id)[platform]

    def call(self, cur, prev, total_cur=100, total_prev=100):
        rows = [("youtube", "mcp", "current", cur), ("youtube", "mcp", "previous", prev)]
        snap = self.build(rows, cov(y_cur=(total_cur, 7), y_prev=(total_prev, 7)))
        return self.topic(snap)

    def test_absent_without_rows(self):
        snap = mod.build_snapshot(TOTALS, TOPICS, RELEASES, CANDS, "2026-12-11")
        self.assertNotIn("weekly", snap)
        self.assertNotIn("weekly", self.build(None))

    def test_windows_from_as_of(self):
        w = self.build([])["weekly"]
        self.assertEqual(
            (w["currentFrom"], w["currentTo"], w["previousFrom"], w["previousTo"]),
            ("2026-12-04", "2026-12-10", "2026-11-27", "2026-12-03"),
        )
        w = self.build([], as_of="2027-03-01")["weekly"]
        self.assertEqual((w["currentFrom"], w["previousFrom"]), ("2027-02-22", "2027-02-15"))

    def test_shape_and_order(self):
        snap = self.build([("youtube", "mcp", "current", 10)])
        self.assertEqual([t["id"] for t in snap["weekly"]["topics"]], mod.TOPIC_IDS)
        self.assertEqual(set(snap["weekly"]["platforms"]), {"youtube", "x"})
        self.assertEqual(snap["weekly"]["platforms"]["x"]["current"], {"total": 100, "activeDays": 7})
        json.dumps(snap)

    def test_shares_use_all_post_denominator(self):
        # 100 total posts in the window, only 10 of them on a pilot topic.
        item = self.call(10, 5, total_cur=200, total_prev=50)
        self.assertEqual((item["currentShare"], item["previousShare"]), (5.0, 10.0))
        self.assertEqual(item["changePoints"], -5.0)
        self.assertEqual(item["call"], "down")

    def test_share_rounding(self):
        item = self.call(1, 1, total_cur=30, total_prev=30)
        self.assertEqual(item["currentShare"], 3.3)

    def test_calls(self):
        self.assertEqual(self.call(20, 10)["call"], "up")
        self.assertEqual(self.call(10, 20)["call"], "down")
        self.assertEqual(self.call(10, 11)["call"], "about the same")
        self.assertEqual(self.call(2, 4)["call"], "too few to call")

    def test_boundary_three_points(self):
        up = self.call(13, 10)
        self.assertEqual((up["changePoints"], up["call"]), (3.0, "up"))
        down = self.call(10, 13)
        self.assertEqual((down["changePoints"], down["call"]), (-3.0, "down"))
        near = self.call(12, 10)
        self.assertEqual((near["changePoints"], near["call"]), (2.0, "about the same"))
        self.assertEqual(self.call(10, 12)["changePoints"], -2.0)

    def test_boundary_five_posts(self):
        # Large change but max(current, previous) is 4: too few. At 5: called.
        self.assertEqual(self.call(4, 0)["call"], "too few to call")
        self.assertEqual(self.call(0, 4)["call"], "too few to call")
        self.assertEqual(self.call(5, 0)["call"], "up")
        self.assertEqual(self.call(0, 5)["call"], "down")

    def test_missing_topic_rows_are_zero(self):
        snap = self.build([])
        item = self.topic(snap, "evals", "x")
        self.assertEqual((item["current"], item["previous"], item["call"]), (0, 0, "too few to call"))

    def test_not_comparable_low_active_days(self):
        snap = self.build([("youtube", "mcp", "current", 10)], cov(y_prev=(100, 3)))
        yt = snap["weekly"]["platforms"]["youtube"]
        self.assertFalse(yt["comparable"])
        self.assertEqual(yt["reason"], "Previous 7 days have posts on only 3 of 7 days")
        item = self.topic(snap)
        self.assertEqual((item["current"], item["currentShare"], item["previousShare"],
                          item["changePoints"], item["call"]), (10, None, None, None, None))
        # The other platform is still compared.
        self.assertTrue(snap["weekly"]["platforms"]["x"]["comparable"])
        self.assertIsNone(snap["weekly"]["platforms"]["x"]["reason"])
        self.assertIsNotNone(self.topic(snap, platform="x")["call"])

    def test_not_comparable_low_total(self):
        snap = self.build([], cov(x_cur=(19, 7)))
        x = snap["weekly"]["platforms"]["x"]
        self.assertFalse(x["comparable"])
        self.assertEqual(x["reason"], "Last 7 days have only 19 posts (at least 20 needed)")

    def test_comparable_at_exact_minimums(self):
        snap = self.build([], cov(y_cur=(20, 5), y_prev=(20, 5)))
        self.assertTrue(snap["weekly"]["platforms"]["youtube"]["comparable"])
        snap = self.build([], cov(y_cur=(20, 4)))
        self.assertFalse(snap["weekly"]["platforms"]["youtube"]["comparable"])

    def test_both_windows_failing_names_both(self):
        snap = self.build([], cov(y_cur=(5, 2), y_prev=(100, 7)))
        reason = snap["weekly"]["platforms"]["youtube"]["reason"]
        self.assertIn("Last 7 days have posts on only 2 of 7 days", reason)
        self.assertIn("Last 7 days have only 5 posts", reason)

    def test_no_coverage_rows_not_comparable(self):
        snap = self.build([], coverage=[])
        self.assertFalse(snap["weekly"]["platforms"]["youtube"]["comparable"])

    def test_as_of_validation(self):
        for bad in ["2026-1-1", "2026-13-01", "2026-12-11'; DROP", "", "20261211", None, "2026-12-11 "]:
            with self.assertRaises(mod.SnapshotError, msg=repr(bad)):
                mod.weekly_windows(bad)
            if bad is not None:  # None means "no weekly queries"
                with self.assertRaises(mod.SnapshotError, msg=repr(bad)):
                    mod.build_queries("dev", "s", bad)

    def test_queries_use_only_validated_literals(self):
        q = mod.build_queries("dev", "social_intelligence_dev", "2026-12-11")
        for name in ("weekly", "weekly_coverage"):
            sql = q[name]
            self.assertNotIn("current_date", sql.lower())
            self.assertIn("DATE'2026-12-11'", sql)
            self.assertIn("DATE'2026-12-04'", sql)
            self.assertIn("DATE'2026-11-27'", sql)
            self.assertIn("created_at < DATE'2026-12-11'", sql)
            self.assertIn("source_id NOT LIKE 'demo-%'", sql)
            self.assertIn("platform IN ('youtube', 'x')", sql)
            self.assertIn("dev.social_intelligence_dev.silver_social_posts", sql)
        self.assertIn("pilot_topic_primary", q["weekly"])
        self.assertIn("COUNT(DISTINCT CAST(created_at AS DATE))", q["weekly_coverage"])
        self.assertNotIn("weekly", mod.build_queries("dev", "s"))


class ExportWeeklyFailureTests(unittest.TestCase):
    def test_weekly_failure_does_not_fail_export(self):
        def fake(host, token, wh, statement, **kw):
            if "COUNT(DISTINCT" in statement or "AS period" in statement:
                raise mod.SnapshotError("boom")
            if "gold_entity_adoption" in statement:
                return []
            if "silver_repo_activity" in statement:
                return RELEASES
            if "p.source_url" in statement:
                return [list(c) for c in CANDS]
            if "pilot_topic_primary" in statement:
                return [list(r) for r in TOPICS]
            return [list(r) for r in TOTALS]

        err = io.StringIO()
        with mock.patch.object(mod, "run_sql", side_effect=fake), mock.patch.object(mod.sys, "stderr", err):
            snap = mod.export("https://h", "t", "wh", "dev", "s", "2026-12-11")
        self.assertNotIn("weekly", snap)
        self.assertEqual(snap["youtubeTotal"], 264)
        self.assertEqual(len([l for l in err.getvalue().splitlines() if l]), 1)
        self.assertIn("without the weekly key", err.getvalue())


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


class EmptyWindowReasonTests(unittest.TestCase):
    def test_empty_window_gets_one_plain_sentence(self):
        problems = mod._window_problem("Previous 7 days", 0, 0)
        self.assertEqual(problems, ["No posts in the previous 7 days"])


if __name__ == "__main__":
    unittest.main()
