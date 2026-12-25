# Hot topics draft

**Status: draft for the owner to judge. Not scheduled, not published.**

The site's fixed topics follow its own search terms, so they cannot show what is
hot. This draft starts from open sources and names topics afterwards.

| Source | What is read | Topic keywords |
|---|---|---|
| Hacker News | Stories with 20 or more points | None |
| GitHub | The 300 most-starred new repositories of each week, 100 stars or more | None |
| YouTube | Uploads of four minutes or more from the 14 channels in `config/hot_topics/channels.json` | None |

X is left out: YouTube gives the same creators for free.

## Steps

1. The `Hot topics data (draft)` workflow runs `collect` and keeps four weeks of items as a run artifact.
2. A person or a model proposes `topics.json`: a name, a summary and match patterns for each topic.
   It cannot supply counts or scores.
3. `score` counts the matches, then scores and labels each topic:

```
python -m social_intelligence.hot_topics score --data hot-topics-data.json --topics topics.json --out draft.json
```

## Score

- **Speed, 40%:** this week against the average of the three weeks before.
- **Size, 30%:** HN points and comments, estimated stars gained and channels, each ranked within its own source.
- **Spread, 30%:** how many sources back the topic, and how many stories, repository owners and channels.

A channel has one vote per topic. **Hot** needs two sources. One source alone is
named as such, and a topic that slows in every source is **Cooling**. The weights
are a starting guess.

## Limits

- Titles and repository descriptions only; no video or article is read.
- Stars gained are estimated from a new repository's age. Established repositories
  need saved daily counts, so they are not scored yet.
- Repositories with 150 or more stars and no forks, or spam wording, are dropped.
  Doubtful ones are counted for review and do not affect a score.
- No view counts or paid-placement flags: YouTube refuses this project's detail lookups with
  `quotaExceeded`. A run uses about 28 of the 100 daily search calls.

## Publishing rule

Publish only after the owner marks at least 8 of the top 10 as hot, two weeks running.
