# Hot topics draft

**Status: collection is manual and not scheduled.** The owner chose to publish the first list
(18–24 December 2026) at `/hot-topics` before the two-week rule below was met. It shows the 8
topics they marked hot and leaves out the 2 they did not answer. The page reads
`app/data/hot-topics.json`; merging a change to that file publishes it at the next scheduled
site deploy (Monday and Thursday, 13:20 UTC).

The site's fixed topics follow its own search terms, so they cannot show what is
hot. This draft starts from open sources and names topics afterwards.

| Source | What is read | Topic keywords |
|---|---|---|
| Hacker News | Stories with 20 or more points | None |
| GitHub | The 300 most-starred new repositories of each week, 100 stars or more | None |
| YouTube | Uploads of four minutes or more from the 14 channels in `config/hot_topics/channels.json` | None |

X has its own list, below. It does not count towards this score.

## Steps

1. The `Hot topics data (draft)` workflow runs `collect` and keeps four weeks of items as a run artifact.
2. A person or a model proposes `topics.json`: a name, a summary and match patterns for each topic.
   It cannot supply counts or scores. Put narrow topics before broad ones, because each story,
   video or repository counts only for the first topic that matches it. Include at least 14 topics.
3. Commit that file as `config/hot_topics/weeks/<asOf>.json`. The collected data expires after
   90 days; without the topics file a week cannot be scored again.
4. `score` counts the matches, then scores and labels each topic:

```
python -m social_intelligence.hot_topics score --data hot-topics-data.json --topics topics.json --out draft.json
```

5. `review` writes the page the owner judges:

```
python -m social_intelligence.hot_topics review --draft draft.json --out review.html
```

## Score

- **Speed, 40%:** this week against the average of the three weeks before.
- **Size, 30%:** HN points and comments, estimated stars gained and channels, each ranked within its own source.
- **Spread, 30%:** how many sources back the topic, and how many stories, repository owners and channels.

A channel has one vote per topic. **Hot** needs two sources and a rise of at least a
quarter in one of them. A rising topic with one source is named for that source.
**Steady** topics are big but not rising. A topic is **Cooling** when at least half of
its sources are below their usual level, or under half of last week. The exception is a
strong rise: a topic is not Cooling if a source backing it has at least 3 items (stories,
repositories or channels), at least double last week and at least double its usual level.
The weights and thresholds are starting guesses, set on one week of data.

Repository descriptions often list every tool they support, so a broad topic can set
narrower `repoMatch` patterns.

## GitHub list

The home page has a second list, ranked on GitHub alone. It uses the same collected data and its own
topics file, `config/hot_topics/weeks/<asOf>-github.json`:

```
python -m social_intelligence.hot_topics score-github --data hot-topics-data.json --topics topics-github.json --out github.json
```

- **Size, 50%:** estimated stars gained (70%) and forks (30%), ranked among the topics.
- **Speed, 25%:** new projects this week against the three weeks before.
- **Spread, 25%:** different owners with a new project this week; eight earn the full score.

Fewer than three owners is "Too little evidence". Only Rising and Steady topics are published, after the
owner approves them, in `app/data/github-topics.json`. Leave out offensive security tools, and link only
repositories with at least 2 forks per 100 stars. This list covers new projects only.

Pass `--stars <snapshot>` to drop copies: new repositories with the name and description of a much
bigger project by someone else. They can carry malware, and they inflate the counts.

### Established projects growing fast

GitHub shows a repository's total stars, not what it gained this week. `github-stars.yml` saves the
totals of active AI repositories with 1,000 stars or more every day, as artifacts kept for 90 days.
Compare two of them, ideally seven days apart:

```
python -m social_intelligence.github_stars growth --before old.json --after new.json --out growth.json
```

- **Score:** 70% stars gained, 30% percentage growth. At least 200 stars a week.
- **`review: true`:** fewer than 5 new forks per 1,000 new stars, which can mean bought stars. Check before linking.
- **Before 28 December 2026** we have no counts of our own. The command also reads the daily CSV files in
  `Data/` of [EvanLi/Github-Ranking](https://github.com/EvanLi/Github-Ranking) (MIT). They hold only the
  top 100 per language, so many projects are missing. Do not compare a CSV with one of our own files.

## YouTube list

Ranked on the 14 channels alone, with its own topics file (`<asOf>-youtube.json`). It finds topics that
are only hot on YouTube:

```
python -m social_intelligence.hot_topics score-youtube --data hot-topics-data.json --topics topics-youtube.json --out youtube.json
```

- **Spread, 50%:** how many channels covered it this week; eight earn the full score.
- **Views, 30%:** each video against its own channel's median over four weeks, so big channels do not
  decide the list. Newer videos have had less time, which affects every topic of the week.
- **Growth, 20%:** channels this week against the three weeks before.

Fewer than three channels is "Too little evidence". If views are missing for more than 10% of the week's
videos they are left out and `viewsUsed` is false. View counts are not published or written to the result,
and the collected file is kept for 28 days, because YouTube limits how long its data may be stored.

## X list

One relevancy search for each day of the week, 25 posts a day, with a broad AI query
(`QUERY` in `hot_topics_x.py`). It names the field and its main assistants, not topics.

- **Reads:** 175 a week. They are charged to the X collector's ledger, which stops at 900 a month.
  A run does not start unless the whole week fits in what is left.
- **Timing:** X only searches the last seven days, so run it on the day after the week ends.
- **Post text is not published.** X's policy allows only post IDs in shared datasets, and artifacts of
  this repository are public. The file is encrypted for a certificate given at dispatch and kept for one day.
  Site links use our own words, never the post text or author.

```
openssl req -x509 -newkey rsa:3072 -nodes -days 2 -subj /CN=hot-topics -keyout key.pem -out cert.pem
gh workflow run hot-topics-draft.yml -f as_of=<asOf> -f x_certificate="$(base64 -w0 cert.pem)"
openssl cms -decrypt -inform DER -in hot-topics-x.cms -inkey key.pem -recip cert.pem -out x.json
python -m social_intelligence.hot_topics score-x --data x.json --topics topics-x.json --out x-draft.json
```

Score: 60% likes, reposts and replies, counting only each person's best post; 40% how many
different people posted, with eight earning the full score. Fewer than three people is "Too little
evidence". There is no growth score until several weeks exist. Relevancy is X's own ranking, so treat
the list as a rough guide.

## Limits

- Titles and repository descriptions only; no video or article is read.
- Stars gained are estimated from a new repository's age. Established repositories
  need saved daily counts, so they are not scored yet.
- Repositories with 150 or more stars and no forks, or spam wording, are dropped.
  Doubtful ones are counted for review and do not affect a score. Weekly repository counts
  are scaled to the average week, because spam fills a different share of each top 300.
- No paid-placement flags: YouTube refuses this project's detail lookups. A run uses about 28 of the
  100 daily search calls, and about 5 calls for view counts.

## Publishing rule

Publish only after the owner marks at least 8 of the top 10 as hot, two weeks running.

- The review is blind: the top 10 and the next 4 topics are shuffled, with ranks, scores and
  labels hidden. Only the top 10 count towards the 8. The other 4 show whether the
  ranking separates hot topics from ordinary ones.
- Every topic needs an answer before the page copies them. A missing answer counts as not hot.
- Rules are fixed before a week's data is collected, not adjusted after seeing it.

| Week | Hot in top 10 | Notes |
|---|---|---|
| 18–24 December 2026 | 8, with 2 unanswered | Not blind, and the Hot and Cooling rules were set on this week's data |
