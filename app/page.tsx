import type { Metadata } from "next";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { githubTopics } from "./data/github-topics";
import { hotTopics, hotTopicsPath, hotTopicsWeek } from "./data/hot-topics";
import { TopTopics } from "./topic-charts";

// The first hot topic's idea is already on the first screen.
const ideas = [hotTopics[1], githubTopics[0], hotTopics[2]].filter((topic) => topic?.idea);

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
        <section className="ds-hero ds-hero-dark" id="top">
          <h1>Know what AI builders are talking about before you write</h1>
          <p className="ds-lede">
            What is hot in AI, <strong>{`week of ${hotTopicsWeek}`}</strong>. Pick a source, then a topic.
          </p>
          <TopTopics hot={hotTopics} github={githubTopics} />
          <p className="ds-source">
            Source: Hacker News, new GitHub repositories and 14 YouTube channels, {hotTopicsWeek}. Matched by
            keyword; accuracy not measured. <a href={`${hotTopicsPath}#method`}>How the list is made</a>
          </p>
        </section>

        <section className="ds-section" id="ideas" aria-labelledby="ideas-title">
          <h2 id="ideas-title">Content ideas from these topics</h2>
          <ul className="ds-angles">
            {ideas.map((topic) => (
              <li key={topic.id}>
                <h3>{topic.idea}</h3>
                <a href={`${hotTopicsPath}#${topic.id}`}>{topic.name}</a>
              </li>
            ))}
          </ul>
          <p className="ds-source">Drafted with AI from this week’s topics, and not tested.</p>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
