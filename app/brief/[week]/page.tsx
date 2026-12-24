import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { SiteHeader } from "../../site-header";
import { SiteFooter } from "../../site-footer";
import {
  briefImage,
  briefPath,
  briefs,
  formatBriefChange,
  formatWeekRange,
  siteOrigin,
  topicName,
  weekLabel,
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
  const description = brief.headline;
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

  return (
    <>
      <SiteHeader page="brief" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero">
          <h1>
            {weekLabel(brief.week)}: {range}
          </h1>
          <p className="ds-lede">{brief.headline}</p>
          {channels.map((channel) => {
            const info = brief.channels[channel.key];
            return (
              <p className="ds-source" key={channel.key}>
                {channel.name}: {info.total} {channel.unit} that week, on {info.activeDays} of 7 days.
                {info.reason ? ` Not comparable with the previous week: ${info.reason}.` : ""}
              </p>
            );
          })}
        </section>

        {idea ? (
          <section className="ds-section" aria-labelledby="brief-idea-title">
            <h2 id="brief-idea-title">Content idea</h2>
            <h3>{idea.idea}</h3>
            <p className="ds-caption">{idea.why}</p>
            <ul className="ds-link-list">
              {idea.sources.map((url, i) => (
                <li key={url}>
                  <a href={url} target="_blank" rel="noopener noreferrer">
                    Example video {i + 1} ↗
                  </a>
                </li>
              ))}
            </ul>
            <p className="ds-source">
              Topic: {topicName(idea.topic)}. Drafted with AI from that week&apos;s video titles, approved
              by a person on {formatSnapshotDate(idea.approvedOn ?? "")}. Not tested.
            </p>
          </section>
        ) : null}

        <section className="ds-section" aria-labelledby="brief-topics-title">
          <h2 id="brief-topics-title">Topics</h2>
          <p className="ds-caption">
            Posts per pilot topic, {range}. Share is of all posts collected on that channel that week.
          </p>
          <div className="ds-table-scroll">
            <table className="ds-table ds-table-numeric">
              <caption className="visually-hidden">
                {`Posts, share and change from the previous week per topic and channel, ${range}`}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Topic</th>
                  {channels.flatMap((channel) =>
                    [`${channel.name} ${channel.unit}`, `${channel.name} share`, `${channel.name} vs previous week`].map(
                      (label) => (
                        <th scope="col" key={label}>
                          {label}
                        </th>
                      ),
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {brief.topics.map((topic) => (
                  <tr key={topic.id}>
                    <th scope="row">{topicName(topic.id)}</th>
                    {channels.flatMap((channel) => {
                      const item = topic[channel.key];
                      return [
                        <td key={`${channel.key}-count`}>{item.count}</td>,
                        <td key={`${channel.key}-share`}>
                          {item.share === null ? "n/a" : `${item.share.toFixed(1)}%`}
                        </td>,
                        <td key={`${channel.key}-change`}>{formatBriefChange(item)}</td>,
                      ];
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="ds-source">
            Source: Databricks silver_social_posts, {range}. Keyword rules, about 55% accurate on a
            sealed test. Not a ranking. No post text, author or score is shown.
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
                Source: Databricks silver_post_entities, YouTube and X, {range}. Keyword matching;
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
                Source: Databricks silver_repo_activity, {range}. Newest first, at most 10.
              </p>
            </>
          ) : (
            <p className="ds-caption">No releases were collected for that week.</p>
          )}
        </section>

        <section className="ds-section" aria-labelledby="brief-posts-title">
          <h2 id="brief-posts-title">Posts to read</h2>
          {brief.evidence.length > 0 ? (
            <ul className="ds-link-list">
              {brief.evidence.map((item) => (
                <li key={item.url}>
                  <a href={item.url} target="_blank" rel="noopener noreferrer">
                    {item.topic}: {item.platform}, {formatSnapshotDate(item.published)} ↗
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
              <Link href="/brief">All weekly briefs</Link>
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
