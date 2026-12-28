from datetime import date, datetime, timezone
import json
import unittest

from social_intelligence import hot_topics_x as hx

AS_OF = date(2027, 1, 1)
NOW = datetime(2027, 1, 1, 16, tzinfo=timezone.utc)


class Files:
    def __init__(self, quota=None):
        self.saved = None
        if quota is not None:
            checkpoint = {
                "schema_version": 1, "cursors": {"x-old": "c"}, "quota": quota, "metadata": {"m": 1},
                "updated_at": "2026-12-28T00:00:00+00:00",
            }
            self.saved = json.dumps(checkpoint).encode()

    def download(self, path):
        return self.saved

    def upload(self, path, content):
        self.saved = content


class Client:
    def __init__(self, fail_on=None):
        self.calls, self.fail_on = [], fail_on

    def recent_search(self, params):
        self.calls.append(params)
        if len(self.calls) == self.fail_on:
            raise RuntimeError("down")
        n = len(self.calls)
        return {"data": [
            {"id": f"{n}{i:02}", "text": "AI news", "author_id": f"a{i}", "created_at": params["start_time"],
             "public_metrics": {"like_count": 5, "retweet_count": 2, "quote_count": 1, "reply_count": 1}}
            for i in range(int(params["max_results"]))
        ]}


def quota(month, reads):
    return {"x_read_month": month, "x_reads_this_month": reads, "x_read_day": f"{month}-28", "x_reads_today": 0}


def post(i, person, text, engagement=10):
    return {"id": str(i), "date": "2026-12-28", "person": person, "text": text, "engagement": engagement, "url": f"u{i}"}


class CollectTest(unittest.TestCase):
    def test_reads_the_whole_week_and_charges_the_shared_ledger(self):
        files, client = Files(quota("2026-12", 899)), Client()
        posts = hx.collect_x(AS_OF, NOW, client, hx.ReadBudget(files, "p", NOW))
        self.assertEqual((len(client.calls), len(posts)), (7, 175))
        # X refuses anything older than seven days, so the first day starts late.
        self.assertEqual(client.calls[0]["start_time"], "2026-12-25T17:00:00Z")
        self.assertEqual(client.calls[-1]["end_time"], "2027-01-01T00:00:00Z")
        self.assertEqual({call["sort_order"] for call in client.calls}, {"relevancy"})
        saved = json.loads(files.saved)
        # December's reads do not carry over, and the collector's own state is kept.
        self.assertEqual((saved["quota"]["x_read_month"], saved["quota"]["x_reads_this_month"]), ("2027-01", 175))
        self.assertEqual((saved["cursors"], saved["metadata"]), ({"x-old": "c"}, {"m": 1}))
        self.assertEqual(posts[0]["engagement"], 9)
        self.assertNotIn("a0", json.dumps(posts[0]))

    def test_spends_nothing_unless_the_whole_week_fits(self):
        client = Client()
        with self.assertRaisesRegex(hx.HotTopicsXError, "174 X reads left, 175 needed"):
            hx.collect_x(AS_OF, NOW, client, hx.ReadBudget(Files(quota("2027-01", 726)), "p", NOW))
        self.assertEqual(client.calls, [])

    def test_a_failed_run_keeps_its_billed_reads(self):
        files = Files()
        with self.assertRaises(RuntimeError):
            hx.collect_x(AS_OF, NOW, Client(fail_on=3), hx.ReadBudget(files, "p", NOW))
        self.assertEqual(json.loads(files.saved)["quota"]["x_reads_this_month"], 50)

    def test_refuses_an_unfinished_or_old_week(self):
        for as_of in (date(2027, 1, 2), date(2026, 12, 25)):
            client = Client()
            with self.assertRaises(hx.HotTopicsXError):
                hx.collect_x(as_of, NOW, client, hx.ReadBudget(Files(), "p", NOW))
            self.assertEqual(client.calls, [])


class ScoreTest(unittest.TestCase):
    def test_one_person_cannot_make_a_topic(self):
        topics = [{"id": "a", "name": "A", "match": ["alpha"]}, {"id": "b", "name": "B", "match": ["alpha|beta"]}]
        posts = [post(i, "p1", "alpha", 9000) for i in range(9)]
        posts += [post(20 + i, f"q{i}", "beta secret text") for i in range(3)]
        draft = hx.score_x({"asOf": "2027-01-01", "x": posts}, topics)
        first, second = draft["topics"]
        self.assertEqual((first["id"], first["label"], first["people"]), ("b", "Popular on X", 3))
        # Nine posts by one person count once, and each post counts for one topic only.
        self.assertEqual((second["label"], second["posts"], second["engagement"]), ("Too little evidence", 9, 9000))
        # Drafts can be shared, so they hold no post text.
        self.assertNotIn("secret text", json.dumps(draft))


if __name__ == "__main__":
    unittest.main()
