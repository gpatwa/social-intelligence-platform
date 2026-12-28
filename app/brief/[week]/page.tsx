import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { SiteHeader } from "../../site-header";
import { SiteFooter } from "../../site-footer";
import {
  briefImage,
  briefPath,
  briefTitle,
  briefs,
  formatBriefChange,
  formatWeekRange,
  siteOrigin,
  topicName,
  weekLabel,
  type Brief,
} from "../../data/briefs";
import { formatSnapshotDate } from "../../data/evidence-snapshot";
import { approvedIdea } from "../../data/brief-ideas";

type Props = { params: Promise<{ week: string }> };

const channels = [
  { key: "youtube", name: "YouTube", unit: "videos" },
  { key: "x", name: "X", unit: "posts" },
] as const;

function findBrief(week: string) {
  return /^\d{4}-w\d{2}$/.test(week) ? briefs.find((b) => b.week === week) : undefined;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const brief = findBrief((await params).week);
  if (!brief) return {};
  const title = `Weekly brief, ${weekLabel(brief.week)} | Social Intelligence`;
  const description = briefTitle(brief);
  const url = `${siteOrigin}${briefPath(brief.week)}`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: { type: "article", url, title, description, images: [briefImage(brief)] },
    twitter: { card: "summary_large_image", title, description, images: [briefImage(brief)] },
  };
}

export default async function BriefPage({ params }: Props) {
  const brief = findBrief((await params).week);
  if (!brief) notFound();

  const index = briefs.indexOf(brief);
  const newer = briefs[index - 1];
  const older = briefs[index + 1];
  const range = formatWeekRange(brief.weekStart, brief.weekEnd);
  const idea = approvedIdea(brief.week);
  const title = briefTitle(brief);
  // A channel without enough posts has no shares; one that cannot be compared has no changes.
  const columns = channels.flatMap((channel) => {
    const info = brief.channels[channel.key];
    if (!brief.topics.some((topic) => topic[channel.key].share !== null)) return [];
    const cell = (topic: Brief["topics"][number]) => topic[channel.key];
    return [
      { label: `${channel.name} ${channel.unit}`, value: (t: Brief["topics"][number]) => String(cell(t).count) },
      { label: `${channel.name} share`, value: (t: Brief["topics"][number]) => `${Math.round(cell(t).share ?? 0)}%` },
      ...(info.comparable
        ? [{ label: `${channel.name} vs previous week`, value: (t: Brief["topics"][number]) => formatBriefChange(cell(t)) }]
        : []),
    ];
  });

  return (
    <>
      <SiteHeader page="brief" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero">
          <p className="ds-source">
            Archived weekly brief, {range}. See <Link href="/hot-topics">hot topics</Link> for the current list.
          </p>
          <h1>{title}</h1>
          {title === brief.headline ? null : <p className="ds-lede">{brief.headline}</p>}
        </section>

        {idea ? (
          <section className="ds-section" aria-labelledby="brief-idea-title">
            <h2 id="brief-idea-title">Content idea</h2>
            <h3>{idea.idea}</h3>
            <p className="ds-caption">{idea.why}</p>
            <ul className="ds-link-list">
              {idea.sources.map((source) => (
                <li key={source.url}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer">
                    {source.label} ↗
                  </a>
                </li>
              ))}
            </ul>
            <p className="ds-source">
              Topic: {topicName(idea.topic)}. Drafted with AI from that week&apos;s video titles, approved
              by a person on {formatSnapshotDate(idea.approvedOn ?? "")}. Not tested. We chose the videos by
              title and have not checked their claims.
            </p>
          </section>
        ) : null}

        <section className="ds-section" aria-labelledby="brief-topics-title">
          <h2 id="brief-topics-title">Topics</h2>
          <p className="ds-caption">
            Posts per topic, {range}. Share is of all posts we collected on that channel that week.
          </p>
          <div className="ds-table-scroll">
            <table className="ds-table ds-table-numeric">
              <caption className="visually-hidden">
                {`Posts, share and change from the previous week per topic and channel, ${range}`}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Topic</th>
                  {columns.map((column) => (
                    <th scope="col" key={column.label}>
                      {column.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {brief.topics.map((topic) => (
                  <tr key={topic.id}>
                    <th scope="row">{topicName(topic.id)}</th>
                    {columns.map((column) => (
                      <td key={column.label}>{column.value(topic)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ds-source">
            Source: public YouTube videos and X posts we collected, {range}. A rough guide: topics are matched
            by keyword and were right about 55% of the time in our test.
          </p>
        </section>

        <section className="ds-section" aria-labelledby="brief-tools-title">
          <h2 id="brief-tools-title">Tools mentioned</h2>
          {brief.tools.length > 0 ? (
            <>
              <div className="ds-table-scroll">
                <table className="ds-table ds-table-numeric">
                  <caption className="visually-hidden">{`Most mentioned tools, ${range}`}</caption>
                  <thead>
                    <tr>
                      <th scope="col">Tool</th>
                      <th scope="col">Posts mentioning it</th>
                    </tr>
                  </thead>
                  <tbody>
                    {brief.tools.map((tool) => (
                      <tr key={tool.entityId}>
                        <th scope="row">{tool.name}</th>
                        <td>{tool.mentions}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="ds-source">
                Source: YouTube videos and X posts we collected, {range}. Keyword matching;
                top {brief.tools.length} by posts.
              </p>
            </>
          ) : (
            <p className="ds-caption">No watched tool was mentioned in collected posts that week.</p>
          )}
        </section>

        <section className="ds-section" aria-labelledby="brief-releases-title">
          <h2 id="brief-releases-title">GitHub releases</h2>
          {brief.releases.length > 0 ? (
            <>
              <div className="ds-table-scroll">
                <table className="ds-table">
                  <caption className="visually-hidden">{`Releases in watched repositories, ${range}`}</caption>
                  <thead>
                    <tr>
                      <th scope="col">Repository</th>
                      <th scope="col">Release</th>
                      <th scope="col">Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {brief.releases.map((release) => (
                      <tr key={release.url}>
                        <th scope="row">{release.repo}</th>
                        <td>
                          <a href={release.url} target="_blank" rel="noopener noreferrer">
                            {release.title} ↗
                          </a>
                        </td>
                        <td>
                          <time dateTime={release.date}>{formatSnapshotDate(release.date)}</time>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="ds-source">
                Source: GitHub, {range}. Newest first, at most 10.
              </p>
            </>
          ) : (
            <p className="ds-caption">No releases were collected for that week.</p>
          )}
        </section>

        <section className="ds-section" aria-labelledby="brief-posts-title">
          <h2 id="brief-posts-title">Videos to watch</h2>
          {brief.evidence.length > 0 ? (
            <ul className="ds-link-list">
              {brief.evidence.map((item) => (
                <li key={item.url}>
                  <a href={item.url} target="_blank" rel="noopener noreferrer">
                    {item.platform === "YouTube" ? "Video" : "Post"} on {item.topic}, {formatSnapshotDate(item.published)} ↗
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ds-caption">No matching video was picked for that week.</p>
          )}
          <p className="ds-source">
            Picked automatically: YouTube videos matched by a topic rule and a named technology, not
            checked by hand.
          </p>
        </section>

        <section className="ds-section" aria-labelledby="brief-notes-title">
          <h2 id="brief-notes-title">About the data</h2>
          {channels.map((channel) => {
            const info = brief.channels[channel.key];
            return (
              <p className="ds-source" key={channel.key}>
                {channel.name}: {info.total} {channel.unit} that week, on {info.activeDays} of 7 days.
                {info.reason ? ` Not comparable with the previous week: ${info.reason}.` : ""}
              </p>
            );
          })}
          <p className="ds-source">
            We say up or down only when a change is larger than chance would explain in a sample this
            size. <a href="/how-it-works#data">How we measure</a>
          </p>
        </section>

        <section className="ds-section" aria-label="Other weeks">
          <ul className="ds-link-list">
            {older ? (
              <li>
                <a href={briefPath(older.week)} rel="prev">
                  Previous: {weekLabel(older.week)}
                </a>
              </li>
            ) : null}
            {newer ? (
              <li>
                <a href={briefPath(newer.week)} rel="next">
                  Next: {weekLabel(newer.week)}
                </a>
              </li>
            ) : null}
            <li>
              <Link href="/brief">All past briefs</Link>
            </li>
            <li>
              <Link href="/">Home</Link>
            </li>
          </ul>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
