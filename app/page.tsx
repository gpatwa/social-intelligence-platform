import type { Metadata } from "next";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { evidenceSnapshot, formatSnapshotDate } from "./data/evidence-snapshot";
import { topicSignals } from "./data/topic-signals";
import { adoptionAsOf, adoptionCopy, adoptionRows, formatCount, formatGrowth } from "./data/adoption";
import { angles } from "./data/angles";
import { approvedIdea } from "./data/brief-ideas";
import { hotTopicEvidence, hotTopics, hotTopicsPath, hotTopicsWeek } from "./data/hot-topics";
import { briefCard, briefImage, briefPath, briefTitle, briefs, formatWeekRange, rssPath } from "./data/briefs";

const topHot = hotTopics[0];
const latest = briefs[0];
const card = latest ? briefCard(latest) : null;

const title = "Social Intelligence: what AI builders are talking about";
const description =
  "Hot AI topics from Hacker News, GitHub and YouTube, with content ideas and links to the sources. For marketers at AI and developer-tool companies.";
const images = latest ? [briefImage(latest)] : ["/og.png"];

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/" },
  openGraph: { type: "website", url: "https://signals.koraiq.dev/", title, description, images },
  twitter: { card: "summary_large_image", title, description, images },
};

// Bars share one scale: the largest share (either channel) fills the track.
const maxShare = Math.max(
  0.0001,
  ...topicSignals.topics.map((t) =>
    Math.max(
      topicSignals.youtubeTotal > 0 ? t.youtubePosts / topicSignals.youtubeTotal : 0,
      topicSignals.xTotal > 0 ? t.xPosts / topicSignals.xTotal : 0,
    ),
  ),
);
const byYoutube = [...topicSignals.topics].sort((a, b) => b.youtubePosts - a.youtubePosts);
const topicId = (name: string) => topicSignals.topics.find((t) => t.name === name)?.id ?? "";
// The idea shown first belongs to the most covered topic in the latest brief.
const ideaTopic = card?.rows.length
  ? card.rows.reduce((best, row) => (row.share > best.share ? row : best)).name
  : byYoutube[0].name;
const weekIdea = approvedIdea(latest?.week);

export default function Home() {
  return (
    <>
      <SiteHeader page="home" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero" id="top">
          <h1>Know what AI builders are talking about before you write</h1>
          <p className="ds-lede">
            For marketers at AI and developer-tool companies. Each week: the
            top topics, an idea to write about, and the source posts to check.
          </p>
          <div className="ds-lead">
            <div>
              <p className="ds-source">Top hot topic in AI, {hotTopicsWeek}</p>
              <h2>{topHot.name}</h2>
              <p className="ds-lead-why">{topHot.summary}</p>
              <p className="ds-source">{hotTopicEvidence(topHot)}</p>
              {topHot.idea ? (
                <div className="ds-idea">
                  <h3>Content idea</h3>
                  <p>{topHot.idea}</p>
                </div>
              ) : null}
              <div className="ds-actions">
                <a className="ds-btn ds-btn-primary" href={hotTopicsPath}>
                  See all {hotTopics.length} hot topics
                </a>
                <a className="ds-btn ds-btn-secondary" href="#brief">
                  Weekly brief on AI agents
                </a>
              </div>
            </div>
            <div>
              <h3>Next on the list</h3>
              <ol className="ds-lead-list" start={2}>
                {hotTopics.slice(1, 6).map((topic) => (
                  <li key={topic.id}>
                    <a href={`${hotTopicsPath}#${topic.id}`}>{topic.name}</a>
                    <span>{hotTopicEvidence(topic)}</span>
                  </li>
                ))}
              </ol>
              <p className="ds-source">
                Source: Hacker News, new GitHub repositories and 14 YouTube channels, {hotTopicsWeek}. Ordered
                by score, matched by keyword; accuracy not measured.{" "}
                <a href={`${hotTopicsPath}#method`}>How the list is made</a>
              </p>
            </div>
          </div>
        </section>

        <section className="ds-section" id="brief" aria-labelledby="brief-title">
          <div className="ds-lead">
            <div>
              <p className="ds-source">
                {latest
                  ? `Weekly brief on AI agents, ${formatWeekRange(latest.weekStart, latest.weekEnd)}`
                  : `30 days to ${formatSnapshotDate(topicSignals.asOf)}`}
              </p>
              <h2 id="brief-title">
                {latest
                  ? briefTitle(latest)
                  : `${byYoutube[0].name}: ${byYoutube[0].youtubePosts} of ${topicSignals.youtubeTotal} YouTube videos`}
              </h2>
              {weekIdea ? <p className="ds-lead-why">{weekIdea.why}</p> : null}
              <div className="ds-idea">
                {weekIdea ? (
                  <>
                    <h3>Content idea from this brief</h3>
                    <p>{weekIdea.idea}</p>
                  </>
                ) : (
                  <>
                    <h3>Content idea for the most covered topic, {ideaTopic}</h3>
                    <p>{angles[topicId(ideaTopic)]}</p>
                  </>
                )}
              </div>
              <div className="ds-actions">
                <a className="ds-btn ds-btn-secondary" href={latest ? briefPath(latest.week) : "/brief"}>
                  Read the latest brief
                </a>
                <a className="ds-btn ds-btn-secondary" href="#angles">
                  More content ideas
                </a>
              </div>
              <p className="ds-source">
                A new brief comes out at the start of each week. <a href={rssPath}>Follow by RSS</a>
              </p>
            </div>
            {latest && card ? (
              <div>
                <h3>Share of {card.unit} by topic</h3>
                <ul className="ds-lead-bars">
                  {card.rows.map((row) => (
                    <li key={row.name} data-highlight={row.highlight ? "" : undefined}>
                      <span>{row.name}</span>
                      <span>{Math.round(row.share)}%</span>
                      <span className="ds-track" aria-hidden="true">
                        <span className="ds-fill" style={{ width: `${row.share}%` }} />
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="ds-source">
                  {latest.channels[card.channel].total} {card.unit} found with our own search terms,{" "}
                  {formatWeekRange(latest.weekStart, latest.weekEnd)}. A rough guide, not
                  a measurement: topics are matched by keyword and were right about 55% of the time in our test.{" "}
                  <a href="/how-it-works#data">How we measure</a>
                </p>
              </div>
            ) : null}
          </div>
        </section>

        <section className="ds-section" id="topics" aria-labelledby="topics-title">
          <h2 id="topics-title">Agent topics in the last 30 days</h2>
          <p className="ds-caption">
            A fixed list of topics we search for, separate from the hot topics above. {topicSignals.startHere} Sorted by YouTube videos.
          </p>

          <ul className="ds-legend" aria-label="Legend">
            <li>
              <i className="ds-swatch ds-swatch-youtube" aria-hidden="true" />
              YouTube videos
            </li>
            <li>
              <i className="ds-swatch ds-swatch-x" aria-hidden="true" />
              X posts
            </li>
          </ul>

          <ol className="ds-bars" aria-label="Topics, in order of YouTube videos in the last 30 days">
            {topicSignals.topics.map((topic) => {
              const ytShare = topicSignals.youtubeTotal > 0 ? topic.youtubePosts / topicSignals.youtubeTotal : 0;
              const xShare = topicSignals.xTotal > 0 ? topic.xPosts / topicSignals.xTotal : 0;
              return (
                <li className="ds-bar-row" key={topic.id}>
                  <span className="ds-bar-name">{topic.name}</span>
                  <span className="ds-bar-tracks" aria-hidden="true">
                    <span className="ds-track">
                      <span
                        className="ds-fill ds-fill-youtube"
                        style={{ width: `${(ytShare / maxShare) * 100}%` }}
                      />
                    </span>
                    <span className="ds-track">
                      <span
                        className="ds-fill ds-fill-x"
                        style={{ width: `${(xShare / maxShare) * 100}%` }}
                      />
                    </span>
                  </span>
                  <span className="ds-bar-values">
                    <span>
                      {`${topic.youtubePosts} · ${Math.round(ytShare * 100)}%`}
                      <span className="visually-hidden">
                        {` (${topic.youtubePosts} of ${topicSignals.youtubeTotal} videos)`}
                      </span>
                    </span>
                    <span>
                      {`${topic.xPosts} · ${Math.round(xShare * 100)}%`}
                      <span className="visually-hidden">
                        {` (${topic.xPosts} of ${topicSignals.xTotal} posts)`}
                      </span>
                    </span>
                  </span>
                </li>
              );
            })}
          </ol>

          <p className="ds-source">
            Source: YouTube videos and X posts we collected, 30 days to{" "}
            {formatSnapshotDate(topicSignals.asOf)}.{" "}
            <a href="/how-it-works#data">How topics are matched</a>
          </p>
        </section>

        <section className="ds-section" id="angles" aria-labelledby="angles-title">
          <h2 id="angles-title">Content ideas by agent topic</h2>
          <p className="ds-caption">
            Most covered topic first. Standing ideas drafted with AI; they are not
            based on this week&apos;s posts and are not tested.
          </p>
          <ul className="ds-angles">
            {byYoutube.map((topic) => (
              <li key={topic.id}>
                <h3>{topic.name}</h3>
                <p>{angles[topic.id] ?? topic.why}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="ds-section" id="evidence" aria-labelledby="evidence-title">
          <h2 id="evidence-title">Latest videos</h2>
          <p className="ds-caption">
            The newest YouTube videos that match a topic and name a tool. Picked
            automatically, not checked by hand.
          </p>
          <div className="ds-table-scroll">
            <table className="ds-table">
              <caption className="visually-hidden">
                Recent collected items by date, platform and topic, with a link to each source
              </caption>
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">Platform</th>
                  <th scope="col">Topic</th>
                  <th scope="col">Video</th>
                </tr>
              </thead>
              <tbody>
                {evidenceSnapshot.items.map((item) => (
                  <tr key={item.url}>
                    <th scope="row">
                      <time dateTime={item.published}>{formatSnapshotDate(item.published)}</time>
                    </th>
                    <td>{item.platform}</td>
                    <td>{item.topic}</td>
                    <td>
                      <a href={item.url} target="_blank" rel="noopener noreferrer">
                        Watch ↗
                        <span className="visually-hidden">
                          {` (${item.topic}, ${formatSnapshotDate(item.published)}, opens in a new tab)`}
                        </span>
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ds-source">
            Snapshot from {formatSnapshotDate(evidenceSnapshot.asOf)}, refreshed twice a week.
          </p>
        </section>

        {adoptionRows.length > 0 ? (
          <section className="ds-section" id="adoption" aria-labelledby="adoption-title">
            <h2 id="adoption-title">{adoptionCopy.heading}</h2>
            <p className="ds-caption">
              {adoptionCopy.intro}
            </p>

            <div className="ds-table-scroll">
              <table className="ds-table ds-table-numeric">
                <caption className="visually-hidden">
                  GitHub adoption and conversation volume for the watched agent repositories
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Project</th>
                    <th scope="col">Stars</th>
                    <th scope="col">Stars, 30 days</th>
                    <th scope="col">Forks</th>
                    <th scope="col">Releases, 30 days</th>
                    <th scope="col">Last release</th>
                    <th scope="col">Mentions, 30 days</th>
                  </tr>
                </thead>
                <tbody>
                  {adoptionRows.map((row) => (
                    <tr key={row.entityId}>
                      <th scope="row">
                        <a href={row.repoUrl} target="_blank" rel="noopener noreferrer">
                          {row.name}
                        </a>
                      </th>
                      <td>{formatCount(row.stars)}</td>
                      <td>
                        {row.starsReset ? (
                          <>
                            {adoptionCopy.resetLabel}
                            <sup aria-label="See note below">*</sup>
                          </>
                        ) : (
                          formatGrowth(row.starsGrowth30d)
                        )}
                      </td>
                      <td>{formatCount(row.forks)}</td>
                      <td>{row.releases30d}</td>
                      <td>{row.lastRelease ? formatSnapshotDate(row.lastRelease) : "n/a"}</td>
                      <td>{row.mentions30d}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {adoptionRows.some((r) => r.starsReset) ? (
              <p className="ds-source">* {adoptionCopy.resetFootnote}</p>
            ) : null}
            <p className="ds-source">
              Source: GitHub, {adoptionAsOf ? formatSnapshotDate(adoptionAsOf) : "date unknown"}. Stars and
              forks show attention, not production use. Mentions are keyword matches in the posts we collected.
            </p>
          </section>
        ) : null}
      </main>
      <SiteFooter />
    </>
  );
}
