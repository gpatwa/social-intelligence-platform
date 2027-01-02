import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter } from "../site-footer";
import { briefPath, briefTitle, briefs, formatWeekRange, rssPath, weekLabel } from "../data/briefs";

const title = "Past briefs | Social Intelligence";
const description =
  "Archived weekly briefs on AI-agent topics, November and December 2026. Hot topics replaced them.";

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/brief" },
  openGraph: { type: "website", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
  twitter: { card: "summary_large_image", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
};

export default function BriefIndex() {
  return (
    <>
      <SiteHeader page="brief" />
      <main id="main" tabIndex={-1}>
        <section className="ds-hero">
          <h1>Past briefs</h1>
          <p className="ds-lede">
            An archive. These briefs counted a fixed list of AI-agent topics, so they could not show
            what was new. We stopped them after 20 December 2026. See <a href="/hot-topics">hot topics</a> instead.
          </p>
          {briefs.length > 0 ? (
            <ul className="ds-link-list">
              {briefs.map((brief) => (
                <li key={brief.week}>
                  <a href={briefPath(brief.week)}>
                    {weekLabel(brief.week)}: {formatWeekRange(brief.weekStart, brief.weekEnd)}
                  </a>
                  <p>{briefTitle(brief)}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ds-caption">No briefs are available.</p>
          )}
          <p className="ds-source">
            <a href={rssPath}>RSS feed</a>
          </p>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
