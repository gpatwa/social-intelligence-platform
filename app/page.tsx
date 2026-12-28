import type { Metadata } from "next";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { formatSnapshotDate } from "./data/evidence-snapshot";
import { githubStarsAsOf, githubTopics, githubTopicsWeek, roundStars } from "./data/github-topics";
import { hotTopicEvidence, hotTopics, hotTopicsPath, hotTopicsWeek } from "./data/hot-topics";

const topHot = hotTopics[0];
// The first topic's idea is already on the first screen.
const ideas = [...hotTopics.slice(1), ...githubTopics].filter((topic) => topic.idea);

const title = "Social Intelligence: what AI builders are talking about";
const description =
  "Hot AI topics from Hacker News, GitHub and YouTube, with content ideas and links to the sources. For marketers at AI and developer-tool companies.";
const images = [{ url: "https://signals.koraiq.dev/og/hot-topics.png", width: 1200, height: 630, alt: `Hot topics in AI, ${hotTopicsWeek}` }];

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/" },
  openGraph: { type: "website", url: "https://signals.koraiq.dev/", title, description, images },
  twitter: { card: "summary_large_image", title, description, images },
};

export default function Home() {
  return (
    <>
      <SiteHeader page="home" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero" id="top">
          <h1>Know what AI builders are talking about before you write</h1>
          <p className="ds-lede">
            For marketers at AI and developer-tool companies. What
            is hot in AI, ideas to write about, and the sources to check.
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
                <a className="ds-btn ds-btn-secondary" href="#github">
                  Hot on GitHub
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

        <section className="ds-section" id="github" aria-labelledby="github-title">
          <h2 id="github-title">Hot on GitHub, {githubTopicsWeek}</h2>
          <p className="ds-caption">
            What developers are building and starring, ranked by stars gained, forks, growth in new projects and
            how many people are building.
          </p>
          <ol className="ds-hot">
            {githubTopics.map((topic) => (
              <li key={topic.id}>
                <h3>{topic.name}</h3>
                <p>{topic.summary}</p>
                <p className="ds-hot-counts">
                  <span className="ds-chip">{topic.label}</span>
                  <span>{`New projects: ${topic.newRepos[0]} (${topic.newRepos[1]} the week before)`}</span>
                  <span>{`Stars gained: about ${roundStars(topic.weekStars)}`}</span>
                </p>
                <ul className="ds-link-list">
                  {topic.repos.map((repo) => (
                    <li key={repo.url}>
                      <a href={repo.url} target="_blank" rel="noopener noreferrer">
                        {repo.name} ↗
                      </a>{" "}
                      {`${repo.about}, ${repo.stars.toLocaleString("en-US")} stars`}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
          <p className="ds-source">
            Source: new GitHub repositories with 100 or more stars, {githubTopicsWeek}; star counts from{" "}
            {formatSnapshotDate(githubStarsAsOf)}. Stars show attention, not use. We have not checked the code.{" "}
            <a href="/how-it-works#data">How topics are ranked</a>
          </p>
        </section>

        <section className="ds-section" id="ideas" aria-labelledby="ideas-title">
          <h2 id="ideas-title">Content ideas from these topics</h2>
          <p className="ds-caption">Drafted with AI from the two lists above, and not tested.</p>
          <ul className="ds-angles">
            {ideas.map((topic) => (
              <li key={topic.id}>
                <h3>{topic.name}</h3>
                <p>{topic.idea}</p>
              </li>
            ))}
          </ul>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
