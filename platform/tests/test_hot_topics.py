from datetime import date
import json
from pathlib import Path
import re
import unittest

from social_intelligence import hot_topics as ht
from social_intelligence.connectors.youtube import YouTubeApiError

AS_OF = date(2026, 12, 25)


def story(i, title, day, points=200, comments=100):
    return {"id": str(i), "title": title, "date": day, "points": points, "comments": comments, "url": f"u{i}"}


def repo(name, day="2026-12-18", stars=1400, forks=100, description="skydive clone"):
    return {"name": name, "description": description, "date": day, "stars": stars, "forks": forks, "url": name}


def video(i, channel, title, day="2026-12-20"):
    return {"id": str(i), "channel": channel, "title": title, "date": day, "url": "v"}


def draft(topics, hn=(), github=(), youtube=()):
    data = {"asOf": AS_OF.isoformat(), "hn": list(hn), "github": list(github), "youtube": list(youtube)}
    return ht.score(data, topics)


TOPIC = {"id": "sky", "name": "Skydive", "match": ["skydive"]}


class HotTopicsTest(unittest.TestCase):
    def test_week_boundaries(self):
        self.assertIsNone(ht._week_index(AS_OF, AS_OF))
        self.assertEqual(ht._week_index(date(2026, 12, 24), AS_OF), 0)
        self.assertEqual(ht._week_index(date(2026, 12, 18), AS_OF), 0)
        self.assertEqual(ht._week_index(date(2026, 12, 17), AS_OF), 1)
        self.assertEqual(ht._week_index(date(2026, 11, 27), AS_OF), 3)
        self.assertIsNone(ht._week_index(date(2026, 11, 26), AS_OF))

    def test_hot_needs_two_sources(self):
        github = [repo("a/x"), repo("b/x")]
        only = draft([TOPIC], github=github)["topics"][0]
        self.assertEqual(only["label"], "Rising on GitHub")
        both = draft([TOPIC], github=github, youtube=[video(1, "A", "Skydive"), video(2, "B", "skydive!")])
        self.assertEqual(both["topics"][0]["label"], "Hot")
        self.assertGreater(both["topics"][0]["score"], only["score"])

    def test_one_channel_gets_one_vote(self):
        result = draft([TOPIC], youtube=[video(i, "A", "Skydive") for i in range(9)])["topics"][0]
        self.assertEqual(result["counts"]["channels"][0], 1)
        self.assertEqual(result["label"], "Too little evidence")

    def test_github_list_ranks_on_github_signals_only(self):
        def score(github, topics=(TOPIC,)):
            data = {"asOf": AS_OF.isoformat(), "hn": [], "github": github, "youtube": []}
            return ht.score_github(data, topics)["topics"]

        rising = score([repo("a/x"), repo("b/x"), repo("c/x")])[0]
        self.assertEqual((rising["label"], rising["owners"], rising["newRepos"]), ("Rising", 3, [3, 0, 0, 0]))
        # Two owners are not a topic, and one owner's repositories count as one voice.
        self.assertEqual(score([repo("a/x"), repo("b/x"), repo("b/y")])[0]["label"], "Too little evidence")
        # Spam never counts.
        self.assertEqual(score([repo("a/x"), repo("b/x"), repo("c/x", forks=0)])[0]["owners"], 2)
        # A topic that had more new projects before is cooling, and is listed after a rising one.
        other = {"id": "mcp", "name": "MCP", "match": ["mcp"]}
        github = [repo(f"{o}/s") for o in "abcd"]
        github += [repo(f"{o}/m", description="mcp", stars=9000) for o in "efg"]
        for week, day in enumerate(("2026-12-12", "2026-12-05", "2026-11-28")):
            github += [repo(f"{o}{week}/m", day, description="mcp") for o in "hijkl"]
            github += [repo(f"{o}{week}/z", day, description="other") for o in "qr"]
        ranked = score(github, (other, TOPIC))
        self.assertEqual([(t["id"], t["label"]) for t in ranked], [("sky", "Rising"), ("mcp", "Cooling")])

    def test_cooling_when_every_source_slows(self):
        hn = [story(i, "Skydive", "2026-12-15") for i in range(12)]
        hn += [story(90, "Skydive", "2026-12-20"), story(91, "Skydive", "2026-12-21")]
        self.assertEqual(draft([TOPIC], hn=hn)["topics"][0]["label"], "Cooling")

    def test_last_weeks_launch_is_cooling_even_above_its_average(self):
        youtube = [video(i, f"C{i}", "Skydive", "2026-12-15") for i in range(11)]
        youtube += [video(20, "A", "Skydive"), video(21, "B", "Skydive")]
        self.assertEqual(draft([TOPIC], youtube=youtube)["topics"][0]["label"], "Cooling")

    def test_one_strong_rise_is_not_cooling(self):
        # Two of three sources slow while creators go from 0 to 4.
        hn = [story(i, "Skydive", "2026-12-08") for i in range(9)]
        hn += [story(90 + i, "Skydive", "2026-12-20") for i in range(2)]
        github = [repo(f"old{i}/x", "2026-12-08") for i in range(9)] + [repo("a/x"), repo("b/x")]
        github += [repo(f"other{i}/x", description="unrelated") for i in range(9)]
        youtube = [video(i, f"C{i}", "Skydive") for i in range(4)]
        self.assertEqual(draft([TOPIC], hn, github, youtube[:2])["topics"][0]["label"], "Cooling")
        self.assertEqual(draft([TOPIC], hn, github, youtube)["topics"][0]["label"], "Hot")

    def test_each_item_counts_for_the_first_matching_topic_only(self):
        broad = {"id": "any", "name": "Any", "match": ["skydive", "agent"]}
        hn = [story(1, "Skydive agent", "2026-12-20", 2000), story(2, "New agent", "2026-12-20", 2000)]
        counts = {t["id"]: t["counts"]["hnStories"][0] for t in draft([TOPIC, broad], hn=hn)["topics"]}
        self.assertEqual(counts, {"sky": 1, "any": 1})

    def test_draft_keeps_the_topics_that_produced_it(self):
        self.assertEqual(draft([TOPIC])["topicsFile"], [TOPIC])

    def test_review_page_is_blind_and_shuffled(self):
        topics = [{"id": f"t{i:02}", "name": f"<Topic {i:02}>", "match": [f"word{i:02}"]} for i in range(15)]
        hn = [{**story(i, f"word{i:02}", "2026-12-20", 5000 - i), "url": f"https://example.com/{i}"} for i in range(15)]
        result = draft(topics, hn=hn)
        page = ht.review_page(result)
        shown = re.findall(r'<section id="(\w+)"', page)
        ranked = [topic["id"] for topic in result["topics"]]
        self.assertEqual(sorted(shown), sorted(ranked[:14]))
        self.assertNotEqual(shown, ranked[:14])
        self.assertEqual(page, ht.review_page(result))
        self.assertIn("&lt;Topic 00&gt;", page)
        for hidden in ("<Topic", "Debated on HN", "Cooling", "__"):
            self.assertNotIn(hidden, page)
        with self.assertRaises(ht.HotTopicsError):
            ht.review_page(draft(topics[:13], hn=hn))

    def test_flat_topic_is_steady(self):
        days = ("2026-12-20", "2026-12-15", "2026-12-08", "2026-12-01")
        hn = [story(10 * w + i, "Skydive", day) for w, day in enumerate(days) for i in range(4)]
        self.assertEqual(draft([TOPIC], hn=hn)["topics"][0]["label"], "Steady")

    def test_repository_counts_are_scaled_for_weeks_full_of_spam(self):
        repos = [repo(f"a{i}/x") for i in range(10)]
        repos += [repo(f"b{i}/x", "2026-12-15") for i in range(30)]
        scale = ht._repo_scale(repos, AS_OF)
        self.assertEqual([round(value, 2) for value in scale], [1.0, 0.33, 0.0, 0.0])

    def test_repo_match_narrows_repositories_only(self):
        topic = {**TOPIC, "repoMatch": ["skydive alternative"]}
        result = draft([topic], hn=[story(1, "Skydive", "2026-12-20", 2000)], github=[repo("a/x")])["topics"][0]
        self.assertEqual((result["counts"]["hnStories"][0], result["counts"]["newRepos"][0]), (1, 0))

    def test_week_stars_are_estimated_only_for_young_repositories(self):
        self.assertEqual(ht._week_stars(repo("a/x", "2026-12-11", stars=1400), AS_OF), 700)
        self.assertEqual(ht._week_stars(repo("a/x", "2026-12-22", stars=300), AS_OF), 300)
        self.assertEqual(ht._week_stars(repo("a/x", "2026-12-01", stars=9999), AS_OF), 0)

    def test_spam_is_dropped_and_doubtful_repositories_are_reviewed(self):
        self.assertEqual(ht.repo_quality(repo("a/x", stars=231, forks=0), {}), "drop")
        self.assertEqual(ht.repo_quality(repo("a/x", description="Uncensored AI"), {}), "drop")
        self.assertEqual(ht.repo_quality(repo("a/x", stars=2000, forks=5), {}), "review")
        self.assertEqual(ht.repo_quality(repo("a/x"), {"a": 4}), "review")
        self.assertEqual(ht.repo_quality(repo("a/x"), {"a": 1}), "ok")
        result = draft([TOPIC], github=[repo("a/x", stars=9000, forks=0), repo("b/x", stars=9000, forks=0)])
        self.assertEqual(result["topics"][0]["counts"]["newRepos"][0], 0)
        self.assertEqual(result["collected"]["githubDropped"], 2)

    def test_exclude_pattern_and_duplicate_ids(self):
        topic = {**TOPIC, "exclude": ["parachute"]}
        hn = [story(1, "Skydive parachute recall", "2026-12-20", 2000)]
        self.assertEqual(draft([topic], hn=hn)["topics"][0]["counts"]["hnStories"][0], 0)
        with self.assertRaises(ht.HotTopicsError):
            draft([TOPIC, TOPIC])

    def test_youtube_reads_views_and_leaves_out_shorts(self):
        calls, stats, refuse = [], [], False

        class Client:
            def list(self, resource, params, *, bucket):
                if resource != "search":
                    stats.append((resource, bucket, params["id"]))
                    if refuse:
                        raise YouTubeApiError(403, "quotaExceeded", "no")
                    return {"items": [{"id": "v1", "statistics": {"viewCount": "42"}}, {"id": "v2", "statistics": {}}]}
                calls.append((resource, bucket, params))
                if params["videoDuration"] == "long":
                    return {"items": []}
                item = {"id": {"videoId": "v" + params.get("pageToken", "1")},
                        "snippet": {"title": "Q&amp;A", "publishedAt": "2026-12-20T00:00:00Z"}}
                return {"items": [item], **({} if "pageToken" in params else {"nextPageToken": "2"})}

        rows = ht.collect_youtube(AS_OF, [{"id": "UCabc", "name": "A"}], Client())
        self.assertEqual([(row["id"], row["title"]) for row in rows], [("v1", "Q&A"), ("v2", "Q&A")])
        self.assertEqual({(resource, bucket) for resource, bucket, _ in calls}, {("search", "search")})
        self.assertEqual([p["videoDuration"] for _, _, p in calls], ["medium", "medium", "long"])
        self.assertEqual(calls[0][2]["publishedAfter"], "2026-11-27T00:00:00Z")
        self.assertEqual(calls[0][2]["publishedBefore"], "2026-12-25T00:00:00Z")
        self.assertEqual(stats, [("videos:batchGetStats", "core", "v1,v2")])
        self.assertEqual([row.get("views") for row in rows], [42, None])
        # The main list does not need views, so a refusal must not stop the run.
        refuse = True
        rows = ht.collect_youtube(AS_OF, [{"id": "UCabc", "name": "A"}], Client())
        self.assertEqual([row.get("views") for row in rows], [None, None])

    def test_hn_and_github_requests(self):
        urls = []

        def get(url, headers=None):
            urls.append(url)
            return {"hits": [], "items": []}

        self.assertEqual(ht.collect_hn(AS_OF, get), [])
        self.assertEqual(ht.collect_github(AS_OF, "", get), [])
        self.assertEqual(len(urls), 28 + 4)
        self.assertIn("2026-12-18..2026-12-24", urls[28])

    def test_channel_file(self):
        path = Path(__file__).parents[1] / "config" / "hot_topics" / "channels.json"
        channels = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len({c["id"] for c in channels}), 14)
        self.assertTrue(all(c["id"].startswith("UC") and len(c["id"]) == 24 for c in channels))



class YouTubeListTest(unittest.TestCase):
    TOPICS = [{"id": "a", "name": "A", "match": ["alpha"]}, {"id": "b", "name": "B", "match": ["beta"]}]

    @staticmethod
    def video(i, channel, title, day="2026-12-20", **views):
        return {"id": f"v{i}", "channel": channel, "title": title, "date": day, "url": f"u{i}", **views}

    def test_channels_count_once_and_three_are_needed(self):
        videos = [self.video(i, "One", "alpha", views=10) for i in range(9)]
        videos += [self.video(20 + i, f"C{i}", "beta", views=10) for i in range(3)]
        result = ht.score_youtube({"asOf": "2026-12-25", "youtube": videos}, self.TOPICS)
        self.assertEqual([(t["id"], t["label"], t["channels"][0]) for t in result["topics"]],
                         [("b", "Rising", 3), ("a", "Too little evidence", 1)])

    def test_views_are_compared_with_the_channels_own_usual(self):
        videos = []
        for i, channel in enumerate("PQR"):
            videos.append(self.video(i, channel, "alpha", views=300))
            videos += [self.video(100 + 10 * i + n, channel, "other", "2026-12-10", views=100) for n in range(3)]
        for i, channel in enumerate("XYZ"):
            videos.append(self.video(50 + i, channel, "beta", views=90000))
            videos += [self.video(200 + 10 * i + n, channel, "other", "2026-12-10", views=100000) for n in range(3)]
        result = ht.score_youtube({"asOf": "2026-12-25", "youtube": videos}, self.TOPICS)
        self.assertTrue(result["viewsUsed"])
        self.assertEqual([t["id"] for t in result["topics"]], ["a", "b"])
        # Kept out of the draft because YouTube limits how long view counts may be stored.
        self.assertNotIn("views", result["topics"][0]["videos"][0])

    def test_missing_views_are_left_out_of_the_score(self):
        videos = [self.video(i, f"C{i}", "alpha") for i in range(8)]
        result = ht.score_youtube({"asOf": "2026-12-25", "youtube": videos}, self.TOPICS)
        self.assertFalse(result["viewsUsed"])
        self.assertEqual(result["topics"][0]["score"], 100)


if __name__ == "__main__":
    unittest.main()
