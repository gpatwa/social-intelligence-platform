import type { Metadata } from "next";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { PipelineStatusPanel } from "./pipeline-status";
import { evidenceSnapshot, formatSnapshotDate } from "./data/evidence-snapshot";
import { topicSignals } from "./data/topic-signals";
import {
  adoptionAsOf,
  adoptionCaveat,
  adoptionCopy,
  adoptionRows,
  formatCount,
  formatGrowth,
} from "./data/adoption";
import { formatWeeklyCell, formatWeeklyChange, weekly } from "./data/weekly";
import { briefPath, briefs } from "./data/briefs";

export const metadata: Metadata = {
  alternates: { canonical: "https://signals.koraiq.dev/" },
};

const youtubeTopic = topicSignals.topics.reduce((best, t) =>
  t.youtubePosts > best.youtubePosts ? t : best,
);
const kpis = [
  { value: topicSignals.youtubeTotal.toLocaleString("en-GB"), label: "YouTube videos, 30 days" },
  { value: topicSignals.xTotal.toLocaleString("en-GB"), label: "X posts, 30 days" },
  {
    value: adoptionRows.reduce((sum, r) => sum + r.releases30d, 0).toLocaleString("en-GB"),
    label: `GitHub releases, 30 days, ${adoptionRows.length} repos`,
  },
  {
    value: `${topicSignals.youtubeTotal > 0 ? Math.round((youtubeTopic.youtubePosts / topicSignals.youtubeTotal) * 100) : 0}%`,
    // Lowercase for the sentence, but keep acronyms such as MCP intact.
    label: `of videos about ${youtubeTopic.name === "MCP" ? youtubeTopic.name : youtubeTopic.name.toLowerCase()}`,
  },
];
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
const githubNotes = topicSignals.topics.filter((t) => t.github);

// Three findings computed from the snapshot counts. No model writes them.
const byYoutube = [...topicSignals.topics].sort((a, b) => b.youtubePosts - a.youtubePosts);
const topX = [...topicSignals.topics].sort((a, b) => b.xPosts - a.xPosts)[0];
const quiet = byYoutube[byYoutube.length - 1];
const evidenceFor = (name: string) =>
  evidenceSnapshot.items.find((item) => name.startsWith(item.topic));
const findings = [
  {
    kicker: "Most covered",
    topic: byYoutube[0],
    fact:
      `${byYoutube[0].youtubePosts} of ${topicSignals.youtubeTotal} YouTube videos in 30 days.` +
      (byYoutube[0].id === topX.id
        ? ` Also leads on X: ${topX.xPosts} of ${topicSignals.xTotal} posts.`
        : ""),
  },
  {
    kicker: "Second most covered",
    topic: byYoutube[1],
    fact: `${byYoutube[1].youtubePosts} of ${topicSignals.youtubeTotal} YouTube videos in 30 days.`,
  },
  {
    kicker: "Rarely covered",
    topic: quiet,
    fact: `${quiet.youtubePosts} of ${topicSignals.youtubeTotal} videos. A gap to write into, or a weak keyword rule: check before relying on it.`,
  },
];
const weeklyPlatforms = [
  { key: "youtube", name: "YouTube", unit: "videos" },
  { key: "x", name: "X", unit: "posts" },
] as const;
const topicName = (id: string) => topicSignals.topics.find((t) => t.id === id)?.name ?? id;
const weeklyRange = (from: string, to: string) =>
  `${formatSnapshotDate(from)} to ${formatSnapshotDate(to)}`;

// Written by hand as starting points. They are not generated from the posts.
const angles: Record<string, string> = {
  governance_security: "A checklist for approving what an agent may do, with an audit trail example.",
  reliability: "What broke after launch: retries, state and monitoring, told from one real workflow.",
  evals: "How to tell whether an agent does the job before each release.",
  framework: "Which framework for which job, compared on one task.",
  mcp: "Connect one internal tool to an agent, step by step.",
  build_vs_buy: "A plain buy-or-build guide, including what switching later costs.",
};

export default function Home() {
  return (
    <>
      <SiteHeader page="home" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero" id="top">
          <h1>Know what AI builders are talking about before you write</h1>
          <p className="ds-lede">
            For marketers at AI and developer-tool companies. Topics from YouTube
            and X, with links to the source posts, refreshed twice a week.
          </p>
          <ol className="ds-findings" aria-label="Findings, last 30 days">
            {findings.map((finding) => {
              const evidence = evidenceFor(finding.topic.name);
              return (
                <li key={finding.kicker}>
                  <span className="ds-source">{finding.kicker}</span>
                  <h3>{finding.topic.name}</h3>
                  <p>{finding.fact}</p>
                  {evidence ? (
                    <a href={evidence.url} target="_blank" rel="noopener noreferrer">
                      See a source video ↗
                    </a>
                  ) : (
                    <a href="#topics">See the counts</a>
                  )}
                </li>
              );
            })}
          </ol>
          <ul className="ds-kpis" aria-label="Key numbers, last 30 days">
            {kpis.map((kpi) => (
              <li className="ds-kpi" key={kpi.label}>
                <span className="ds-kpi-value">{kpi.value}</span>
                <span className="ds-kpi-label">{kpi.label}</span>
              </li>
            ))}
          </ul>
          <p className="ds-source">
            Source: Databricks silver tables, 30 days to {formatSnapshotDate(topicSignals.asOf)}.
            Topic labels from keyword rules, about 55% accurate on a sealed test.
          </p>
          <div className="ds-actions">
            <a className="ds-btn ds-btn-primary" href="#angles">
              See content angles
            </a>
            <a className="ds-btn ds-btn-secondary" href="/how-it-works">
              How it works
            </a>
          </div>
        </section>

        <section className="ds-section" id="topics" aria-labelledby="topics-title">
          <h2 id="topics-title">Topics in the last 30 days</h2>
          <p className="ds-caption">
            Share of collected posts per pilot topic. Sorted by YouTube videos;
            keyword rules, not a ranking. {topicSignals.startHere}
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

          {githubNotes.length > 0 ? (
            <div className="ds-notes">
              <h3>GitHub release notes, 30 days</h3>
              <ul>
                {githubNotes.map((note) => (
                  <li key={note.id}>
                    <b>{note.name}:</b> {note.github}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <p className="ds-source">{topicSignals.caveat}</p>

          <ul className="ds-channels" aria-label="Channels">
            {topicSignals.channels.map((channel) => (
              <li key={channel.name} data-state={channel.state === "Collecting" ? "on" : "off"}>
                {channel.name} · {channel.state}
              </li>
            ))}
          </ul>

          <div className="ds-next">
            <h3>What happens next</h3>
            <ul>
              {topicSignals.next.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </section>

        <section className="ds-section" id="weekly" aria-labelledby="weekly-title">
          <h2 id="weekly-title">Week over week</h2>
          <p className="ds-caption">
            <a href={briefs[0] ? briefPath(briefs[0].week) : "/brief"}>Read the latest weekly brief</a>
          </p>
          {weekly ? (
            <>
              <p className="ds-caption">
                Posts per pilot topic in the last 7 days ({weeklyRange(weekly.currentFrom, weekly.currentTo)})
                against the 7 days before ({weeklyRange(weekly.previousFrom, weekly.previousTo)}).
              </p>
              {weeklyPlatforms.map((platform) => {
                const info = weekly.platforms[platform.key];
                return (
                  <div key={platform.key}>
                    <h3>{platform.name}</h3>
                    {info.comparable ? (
                      <div className="ds-table-scroll">
                        <table className="ds-table ds-table-numeric">
                          <caption className="visually-hidden">
                            {`${platform.name} ${platform.unit} per topic, last 7 days against the previous 7 days, to ${formatSnapshotDate(weekly.currentTo)}`}
                          </caption>
                          <thead>
                            <tr>
                              <th scope="col">Topic</th>
                              <th scope="col">Last 7 days</th>
                              <th scope="col">Previous 7 days</th>
                              <th scope="col">Change</th>
                            </tr>
                          </thead>
                          <tbody>
                            {weekly.topics.map((topic) => {
                              const item = topic[platform.key];
                              return (
                                <tr key={topic.id}>
                                  <th scope="row">{topicName(topic.id)}</th>
                                  <td>{formatWeeklyCell(item.current, item.currentShare)}</td>
                                  <td>{formatWeeklyCell(item.previous, item.previousShare)}</td>
                                  <td>{formatWeeklyChange(item)}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="ds-caption">Not enough data to compare: {info.reason}.</p>
                    )}
                  </div>
                );
              })}
              <p className="ds-source">
                Source: Databricks silver_social_posts, last 7 days{" "}
                {weeklyRange(weekly.currentFrom, weekly.currentTo)}, previous 7 days{" "}
                {weeklyRange(weekly.previousFrom, weekly.previousTo)}. Share of all posts we collected on
                that platform in the window.
              </p>
              <p className="ds-source">
                A week is compared only if it has posts on at least 5 of 7 days and at least 20 posts;
                collection gaps can change counts. Topic labels from keyword rules, about 55% accurate on
                a sealed test.
              </p>
            </>
          ) : (
            <p className="ds-caption">Week-over-week data is not available in this snapshot.</p>
          )}
        </section>

        <section className="ds-section" id="angles" aria-labelledby="angles-title">
          <h2 id="angles-title">Content angles to try</h2>
          <p className="ds-caption">
            Suggestions written by hand for each topic, ordered by how often it
            came up. They are not generated from the posts and are not tested.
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
          <h2 id="evidence-title">Latest evidence</h2>
          <p className="ds-caption">{evidenceSnapshot.measurement}</p>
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
                  <th scope="col">Source link</th>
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
                        Open ↗
                        <span className="visually-hidden">
                          {` (${item.platform} post from ${formatSnapshotDate(item.published)}, opens in a new tab)`}
                        </span>
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ds-source">
            Staging pilot. Static snapshot from {formatSnapshotDate(evidenceSnapshot.asOf)}, picked
            automatically from {evidenceSnapshot.source}. Refreshed twice a week. Recommendation:
            none approved yet. Named reviewer: first review pending. Measured result: not started.
            No post text, author or ranking score is shown.
          </p>
        </section>

        {adoptionRows.length > 0 ? (
          <section className="ds-section" id="adoption" aria-labelledby="adoption-title">
            <h2 id="adoption-title">{adoptionCopy.heading.replace(/\.$/, "")}</h2>
            <p className="ds-caption">
              {adoptionCopy.intro}
              {adoptionAsOf ? ` Snapshot of ${formatSnapshotDate(adoptionAsOf)}.` : ""}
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
            <p className="ds-source">{adoptionCaveat(adoptionRows, adoptionAsOf, formatSnapshotDate)}</p>
            <p className="ds-source">
              Source: Databricks gold_entity_adoption and gold_repo_adoption tables,{" "}
              {adoptionAsOf ? formatSnapshotDate(adoptionAsOf) : "date unknown"}.
            </p>
          </section>
        ) : null}

        <PipelineStatusPanel />

        <section className="ds-section" aria-labelledby="how-title">
          <h2 id="how-title">How it works</h2>
          <ul className="ds-link-list">
            <li>
              <a href="/how-it-works">How it works</a>
              <p>The decision steps, data path, connectors and what is ready for a pilot.</p>
            </li>
            <li>
              <a href="/pilot">Pilot tools</a>
              <p>Draft a seven-day staging plan and compare agent stack options.</p>
            </li>
          </ul>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
