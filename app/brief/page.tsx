import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter } from "../site-footer";
import { WeeklySection } from "../weekly-section";
import { briefPath, briefs, formatWeekRange, rssPath, weekLabel } from "../data/briefs";

const title = "Weekly brief | Social Intelligence";
const description =
  "Weekly topics, tool mentions and GitHub releases for marketers at AI and developer-tool companies.";

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/brief" },
  openGraph: { type: "website", title, description, images: ["/og.png"] },
  twitter: { card: "summary_large_image", title, description, images: ["/og.png"] },
};

export default function BriefIndex() {
  return (
    <>
      <SiteHeader page="brief" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero">
          <h1>Weekly brief</h1>
          <p className="ds-lede">
            What marketers at AI and developer-tool companies are hearing about, week by week, from
            YouTube and X posts and GitHub releases. Counts come from keyword rules, about 55%
            accurate on a sealed test.
          </p>
          {briefs.length > 0 ? (
            <ul className="ds-link-list">
              {briefs.map((brief) => (
                <li key={brief.week}>
                  <a href={briefPath(brief.week)}>
                    {weekLabel(brief.week)}: {formatWeekRange(brief.weekStart, brief.weekEnd)}
                  </a>
                  <p>{brief.headline}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ds-caption">The first brief appears after a full week of collection.</p>
          )}
          <p className="ds-source">
            <a href={rssPath}>RSS feed</a>
          </p>
        </section>

        <WeeklySection />
      </main>
      <SiteFooter />
    </>
  );
}
