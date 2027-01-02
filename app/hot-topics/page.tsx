import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter } from "../site-footer";
import { HeroBars } from "../hero-bars";
import { formatSnapshotDate } from "../data/evidence-snapshot";
import { githubStarsAsOf, githubTopics, githubTopicsWeek } from "../data/github-topics";
import { hotTopics, hotTopicsWeek } from "../data/hot-topics";
import { GithubBars, TopicMap } from "../topic-charts";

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
        <section className="ds-hero ds-hero-band">
          <HeroBars />
          <h1>Hot topics in AI</h1>
          <p className="ds-lede">
            <strong>{hotTopicsWeek}.</strong> See where each topic is hot. Open one for the sources and an idea to write about.
          </p>
          <h2 className="visually-hidden">Topics by source</h2>
          <TopicMap topics={hotTopics} />
          <p className="ds-source">
            {hotTopicsWeek}. Hacker News stories, new GitHub repositories and channels out of 14 on YouTube. Compare
            bars within a column, not across. Matched by keyword; accuracy not measured.{" "}
            <a href="#method">How the list is made</a>
          </p>
        </section>

        <section className="ds-section" id="github" aria-labelledby="github-title">
          <h2 id="github-title">Hot on GitHub</h2>
          <p className="ds-caption">Stars gained by new projects this week, estimated. Open a topic for the projects.</p>
          <GithubBars topics={githubTopics} />
          <p className="ds-source">
            New GitHub repositories with 100 or more stars, {githubTopicsWeek}; star counts from{" "}
            {formatSnapshotDate(githubStarsAsOf)}. Stars show attention, not use. We have not checked the code.{" "}
            <a href="/how-it-works#data">How topics are ranked</a>
          </p>
        </section>

        <section className="ds-section ds-section-split" id="method" aria-labelledby="method-title">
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
