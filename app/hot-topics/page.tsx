import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter } from "../site-footer";
import { hotTopics, hotTopicsWeek } from "../data/hot-topics";

const title = "Hot topics | Social Intelligence";
const description = `AI topics people discussed on Hacker News, GitHub and YouTube, ${hotTopicsWeek}, with links to the sources.`;

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/hot-topics" },
  openGraph: { type: "website", title, description, images: ["https://signals.koraiq.dev/og/hot-topics.png"] },
  twitter: { card: "summary_large_image", title, description, images: ["https://signals.koraiq.dev/og/hot-topics.png"] },
};

export default function HotTopics() {
  return (
    <>
      <SiteHeader page="hot-topics" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero">
          <p className="ds-source">{hotTopicsWeek}</p>
          <h1>Hot topics in AI</h1>
          <p className="ds-lede">
            {hotTopics.length} topics from Hacker News, new GitHub repositories and 14 AI channels on YouTube.
            The order comes from a score, and a person marked each one hot.
          </p>
          <p className="ds-source">
            Topics are matched by keyword in titles and short descriptions. We have not measured how
            accurate that is. <a href="#method">How the list is made</a>
          </p>
        </section>

        <section className="ds-section" aria-labelledby="list-title">
          <h2 id="list-title">Topics, highest score first</h2>
          <ol className="ds-hot">
            {hotTopics.map((topic) => (
              <li key={topic.id} id={topic.id}>
                <h3>{topic.name}</h3>
                <p>{topic.summary}</p>
                <p className="ds-hot-counts">
                  <span className="ds-chip">{topic.label}</span>
                  <span>{`Hacker News stories: ${topic.hnStories[0]} (${topic.hnStories[1]} the week before)`}</span>
                  <span>{`New GitHub repositories: ${topic.newRepos[0]} (${topic.newRepos[1]} the week before)`}</span>
                  <span>{`YouTube channels: ${topic.creators[0]} of 14 (${topic.creators[1]} the week before)`}</span>
                </p>
                {topic.idea ? (
                  <p>
                    <strong>Content idea:</strong> {topic.idea}
                  </p>
                ) : null}
                <ul className="ds-link-list">
                  {topic.sources.map((source) => (
                    <li key={source.url}>
                      <a href={source.url} target="_blank" rel="noopener noreferrer">
                        {source.label} ↗
                      </a>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        </section>

        <section className="ds-section" id="method" aria-labelledby="method-title">
          <h2 id="method-title">How the list is made</h2>
          <ul className="ds-method">
            <li>
              We collect Hacker News stories with 20 or more points, the most-starred new GitHub repositories
              and videos of four minutes or more from 14 channels, without searching for any topic.
            </li>
            <li>
              The score is 40% speed against the three weeks before, 30% size and 30% spread across sources.
            </li>
            <li>
              “Hot” means two sources back the topic and at least one is rising. “Debated on HN” and “Creators
              are discussing” mean one source is rising. “Steady” means widely discussed but not rising.
            </li>
            <li>High-scoring topics that a person did not mark hot are left out.</li>
            <li>
              Topic names, summaries and content ideas were drafted with Claude, an AI made by Anthropic. Several
              topics here are about Anthropic, so check the linked sources.
            </li>
            <li>We chose the links by title and have not checked their claims.</li>
          </ul>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
