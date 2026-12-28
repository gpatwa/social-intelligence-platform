from datetime import date
import json
import os
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from social_intelligence import github_stars as gs


def item(i, stars, name=None):
    return {"full_name": name or f"o{i}/r{i}", "stargazers_count": stars, "forks_count": 5,
            "created_at": "2022-12-07T00:00:00Z", "description": None, "topics": ["llm"]}


def repo(name, stars, forks=100, description="An AI agent"):
    return {"name": name, "stars": stars, "forks": forks, "description": description, "topics": []}


def snap(day, *repos):
    return {"date": day, "repos": list(repos)}


class SnapshotTest(unittest.TestCase):
    def test_splits_a_query_that_has_more_results_than_search_returns(self):
        pool = [item(i, 1000 + i) for i in range(1500)]
        queries = []

        def get(url):
            params = parse_qs(urlparse(url).query)
            queries.append(params["q"][0])
            stars = params["q"][0].split("stars:")[1]
            low, high = (stars.split("..") if ".." in stars else (stars[2:], "999999999"))
            found = [r for r in pool if int(low) <= r["stargazers_count"] <= int(high)]
            start = (int(params["page"][0]) - 1) * gs.PAGE
            assert start < gs.SEARCH_CAP
            return {"total_count": len(found), "items": found[start:start + gs.PAGE]}

        result = gs.snapshot(date(2026, 12, 28), get, lambda: None)
        self.assertEqual(len(result["repos"]), 1500)
        # Old projects count: only the last push has to be recent.
        self.assertTrue(all("pushed:>=2026-11-28" in q and "created:" not in q for q in queries))

    def test_an_empty_answer_is_a_failure(self):
        with self.assertRaises(gs.GithubStarsError):
            gs.snapshot(date(2026, 12, 28), lambda url: {"total_count": 0, "items": []}, lambda: None)


class GrowthTest(unittest.TestCase):
    def test_ranks_by_stars_gained_not_total(self):
        before = snap("2026-12-18", repo("a/giant", 300000), repo("b/riser", 20000), repo("c/quiet", 90000),
                      repo("d/bought", 1000), repo("e/editor", 5000, description="A text editor"))
        after = snap("2026-12-25", repo("a/giant", 300300, 110), repo("b/riser", 26000, 400), repo("c/quiet", 90050, 101),
                     repo("d/bought", 9000, 101), repo("e/editor", 9000, 400, "A text editor"), repo("f/new", 9999))
        rows = gs.growth(before, after)["repos"]
        # Quiet, non-AI and unseen repositories are left out; bought-looking growth goes last.
        self.assertEqual([row["name"] for row in rows], ["b/riser", "a/giant", "d/bought"])
        self.assertEqual((rows[0]["gained"], rows[0]["percent"]), (6000, 30.0))
        self.assertTrue(rows[2]["review"])

    def test_the_threshold_scales_with_the_days_between_snapshots(self):
        rows = gs.growth(snap("2026-12-21", repo("a/a", 1000)), snap("2026-12-25", repo("a/a", 1120, 110)))["repos"]
        self.assertEqual(len(rows), 1)
        with self.assertRaises(gs.GithubStarsError):
            gs.growth(snap("2026-12-25"), snap("2026-12-26"))

    def test_reads_the_public_ranking_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "github-ranking-2026-12-25.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("repo_name,stars,forks,repo_url,description\nr,10,2,https://github.com/o/r,An AI tool\n")
            loaded = gs.load_snapshot(path)
        self.assertEqual((loaded["date"], loaded["repos"][0]["name"]), ("2026-12-25", "o/r"))


class CopiesTest(unittest.TestCase):
    def test_flags_only_much_smaller_repos_of_another_owner(self):
        text = "Run a fleet of bots with your own subscription"
        established = [repo("real/Orca", 200000, description=text), repo("real/tool", 900, description=text)]
        new = [
            repo("fake/orca", 300, description=text), repo("fake/other", 300, description="Something else"),
            repo("Real/orca", 300, description=text), repo("x/tool", 400, description=text),
            repo("y/orca", 300, description="Whale sightings on a map"),
        ]
        # The owner of one copy is not trusted with another; a shared name alone is fine.
        self.assertEqual(gs.copies(new, established), {"fake/orca", "fake/other"})


if __name__ == "__main__":
    unittest.main()
