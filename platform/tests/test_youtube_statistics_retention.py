import ast
import json
import re
import unittest
from datetime import datetime, timezone
from pathlib import Path

PLATFORM = Path(__file__).resolve().parents[1]
NOTEBOOK = PLATFORM / "notebooks" / "17_expire_youtube_statistics.py"
SOURCE = NOTEBOOK.read_text(encoding="utf-8")


def notebook_functions():
    """Run the notebook's pure functions; Spark is unavailable in unit tests."""
    names = {"redact_statistics", "landing_file_time", "inspect_landing_file"}
    tree = ast.parse(SOURCE)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {"json": json, "re": re, "datetime": datetime, "timezone": timezone}
    exec(compile(tree, str(NOTEBOOK), "exec"), namespace)
    return namespace


FUNCTIONS = notebook_functions()
redact = FUNCTIONS["redact_statistics"]


def video(views=12500, statistics=None, title="A title"):
    if statistics is None:
        statistics = {"viewCount": "12500", "likeCount": "840", "commentCount": "42"}
    return json.dumps(
        {
            "post_id": "video-001",
            "source_title": title,
            "views": views,
            "likes": 840 if views else 0,
            "comments": 42 if views else 0,
            "source_payload": json.dumps(
                {"id": "video-001", "snippet": {"title": title}, "statistics": statistics}
            ),
        },
        sort_keys=True,
    )


class RedactionTests(unittest.TestCase):
    def test_counts_are_removed_and_the_video_is_kept(self):
        redacted = redact(video())
        post = json.loads(redacted)
        self.assertEqual((post["views"], post["likes"], post["comments"]), (0, 0, 0))
        self.assertEqual(post["post_id"], "video-001")
        self.assertEqual(post["source_title"], "A title")
        self.assertEqual(
            json.loads(post["source_payload"]), {"id": "video-001", "snippet": {"title": "A title"}}
        )
        for count in ("12500", "840", "viewCount"):
            self.assertNotIn(count, redacted)

    def test_a_second_pass_and_events_without_statistics_change_nothing(self):
        once = redact(video())
        self.assertEqual(redact(once), once)
        without = video(views=0, statistics={})
        self.assertEqual(redact(without), without)

    def test_a_count_of_zero_is_still_a_statistic(self):
        payload = video(views=0, statistics={"viewCount": "0"})
        self.assertNotIn("viewCount", redact(payload))

    def test_text_that_mentions_a_count_is_untouched(self):
        title = 'He typed "views": 5 and {"viewCount": 7}'
        self.assertEqual(json.loads(redact(video(title=title)))["source_title"], title)

    def test_nested_comment_counts_are_removed(self):
        source = {"snippet": {"topLevelComment": {"snippet": {"likeCount": 3, "textOriginal": "hi"}}, "totalReplyCount": 2}}
        payload = json.dumps({"likes": 3, "source_payload": json.dumps(source)})
        self.assertEqual(
            json.loads(json.loads(redact(payload))["source_payload"]),
            {"snippet": {"topLevelComment": {"snippet": {"textOriginal": "hi"}}}},
        )

    def test_unreadable_content_is_dropped(self):
        self.assertIsNone(redact(None))
        self.assertEqual(redact("{broken"), "{}")
        self.assertIsNone(json.loads(redact('{"source_payload": "{broken"}'))["source_payload"])


class LandingFileTests(unittest.TestCase):
    def test_only_youtube_batches_are_dated(self):
        name = "youtube-20261225T070935-1c6f57d74a474b378471440e04859594.json"
        self.assertEqual(
            FUNCTIONS["landing_file_time"](name), datetime(2026, 12, 25, 7, 9, 35, tzinfo=timezone.utc)
        )
        for other in ("x-20261225T070935-1c6f.json", "part-00000.json", "youtube-latest.json"):
            self.assertIsNone(FUNCTIONS["landing_file_time"](other))

    def test_a_file_is_flagged_only_when_it_holds_statistics(self):
        inspect = FUNCTIONS["inspect_landing_file"]
        with_counts = json.dumps({"event_id": "a", "payload": video()})
        without = json.dumps({"event_id": "b", "payload": video(views=0, statistics={})})
        self.assertEqual(inspect([with_counts + "\n", without + "\n"]), ({"a", "b"}, True))
        self.assertEqual(inspect([without + "\n", "\n"]), ({"b"}, False))


class SafetyTests(unittest.TestCase):
    """Static guards for the parts that need Spark."""

    def test_report_mode_is_the_notebook_default_and_exits_before_any_change(self):
        self.assertIn('dbutils.widgets.dropdown("mode", "report"', SOURCE)
        stop = SOURCE.index('if mode == "report":')
        code = SOURCE[SOURCE.index("redact_udf ="):]
        offset = SOURCE.index("redact_udf =")
        for change in ("MERGE INTO", "dbutils.fs.rm(", "VACUUM {ns}"):
            self.assertEqual(code.count(change), 1, change)
            self.assertLess(stop, offset + code.index(change), change)

    def test_only_live_youtube_events_are_in_scope(self):
        connector = (PLATFORM / "src/social_intelligence/connectors/youtube.py").read_text(encoding="utf-8")
        self.assertIn('CONNECTOR_TYPE = "youtube_data_api_v3"', SOURCE)
        self.assertIn('"connector_type": "youtube_data_api_v3"', connector)

    def test_longest_storage_stays_within_thirty_days(self):
        limit = int(re.search(r"1 <= retention_days <= (\d+)", SOURCE).group(1))
        longest_gap_between_runs, vacuum_wait = 4, 11
        self.assertLessEqual(limit + longest_gap_between_runs + vacuum_wait, 30)

    def test_job_expires_statistics_before_the_refresh(self):
        job = (PLATFORM / "resources/external_ingestion.job.yml").read_text(encoding="utf-8")
        self.assertIn("? * MON,THU", job)
        self.assertIn("mode: enforce", job)
        refresh = job[job.index("- task_key: refresh_analytics\n"):job.index("02_build_analytics.py")]
        self.assertIn("task_key: expire_youtube_statistics", refresh)


if __name__ == "__main__":
    unittest.main()
