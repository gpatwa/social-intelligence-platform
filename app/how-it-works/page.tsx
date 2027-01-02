import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter, githubUrl } from "../site-footer";
import { PipelineStatusPanel } from "../pipeline-status";
import { evidenceSnapshot } from "../data/evidence-snapshot";
import { topicSignals } from "../data/topic-signals";

const title = "How it works — Social Intelligence";
const description =
  "Decision steps, Snowflake serving, connectors, architecture and pilot readiness for Social Intelligence.";

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/how-it-works" },
  openGraph: { type: "website", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
  twitter: { card: "summary_large_image", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
};

const baQueryPackUrl =
  "https://github.com/gpatwa/social-intelligence-platform/blob/main/platform/sql/snowflake_ba_starter_queries.sql";

const capabilities = [
  {
    title: "Market opportunities",
    copy: "Translate accelerating conversations into product-level opportunities with explicit fit, confidence, expiry, and evidence.",
    control: "0–100 explainable priority",
  },
  {
    title: "Creative recommendations",
    copy: "Generate a testable audience, channel, hypothesis, and creative brief without hiding the source signal or product mapping.",
    control: "Gated by human approval",
  },
  {
    title: "Campaign intelligence",
    copy: "Turn only approved recommendations into aggregate control-versus-treatment test briefs with a human-owned handoff.",
    control: "No PII, aggregate measurement",
  },
  {
    title: "Conservative learning",
    copy: "Calculate observed lift, retain the measurement boundary, and feed only quality-gated results into offline ranking.",
    control: "Gated offline feedback",
  },
];

const decisionLoop = [
  {
    title: "Opportunity",
    copy: "Social momentum, evidence strength, and explicit product and commercial fit.",
    detail: "Reproducible",
  },
  {
    title: "Recommendation",
    copy: "Audience, channel, hypothesis, creative brief, metric, and approval rationale.",
    detail: "Governed",
  },
  {
    title: "Experiment",
    copy: "A fixed control and treatment with target lift, budget, and margin guardrails.",
    detail: "Controlled",
  },
  {
    title: "Learning",
    copy: "Measured lift, incremental revenue, contribution margin, and reusable context.",
    detail: "Compounding",
  },
];

const servingSteps = [
  { name: "Validate", detail: "Gold quality gates must pass before any external publish." },
  { name: "Publish", detail: "Dedicated key-pair publisher uses an auto-resuming load warehouse." },
  {
    name: "Analyze",
    detail: "BA users query curated signal, evidence, decision, and aggregate campaign marts with a read-only role.",
  },
];

const connectorRoadmap = [
  {
    name: "YouTube",
    status: "Implemented",
    detail: "Scheduled discovery collection (several runs a day) lands governed, replayable events for the Databricks pipeline. Current state is in the status panel on this page.",
  },
  {
    name: "X",
    status: "Implemented",
    detail: "Budget-capped recent search and curated account monitoring land governed events; trend snapshots are switched off.",
  },
  {
    name: "GitHub",
    status: "Implemented",
    detail: "Daily repository snapshots and releases for a curated agent-framework watchlist, kept as an adoption signal separate from post scoring.",
  },
  {
    name: "Instagram",
    status: "Needs authorization",
    detail: "Graph API collector, checkpoints, and governed source registration exist but are switched off until a Meta account is linked and authorized.",
  },
  {
    name: "Reddit",
    status: "Approval pending",
    detail: "Held behind Reddit Data API access approval; no scraping or credential workarounds.",
  },
  {
    name: "Bluesky",
    status: "Next",
    detail: "The next candidate for open public-conversation trend signals.",
  },
];

const architecture = [
  { name: "Control plane", detail: "Sources, collection rules, event contracts, ownership, and policy." },
  { name: "Data plane", detail: "Replayable events, validation, deduplication, enrichment, and tenant-scoped metrics." },
  { name: "Experience plane", detail: "Unified signals, dashboards, alerts, review queues, and future product APIs." },
];

const availableNow = [
  "Trend and challenge detection",
  "YouTube, X and GitHub collectors (only the YouTube collector reports to the status panel)",
  "Durable checkpoints and replayable events",
  "Quota controls, retries, and source health",
  "Scheduled Databricks analytics workflow",
  "Guarded Snowflake serving for BA SQL",
  "Direct-link, explainable ranked evidence",
  "Seven-day internal pilot planner and scorecard",
  "CLI + MCP enterprise Agent Stack Advisor",
];

const deferred = [
  "Google quota for engagement enrichment",
  "Meta authorization and Reddit API approval",
  "Production workload identity and managed secrets",
  "Provider deletion and retention workflows",
  "Production storage, reconciliation, and DR",
];

export default function HowItWorks() {
  return (
    <>
      <SiteHeader page="how-it-works" />
      <main id="main" tabIndex={-1}>
        <div className="ds-hero">
          <h1>How it works</h1>
          <p className="ds-lede">
            The platform separates collection from analytics. Teams can see what is
            changing, why it matters, and whether the data is healthy enough to trust.
          </p>
        </div>

        <section className="ds-section ds-section-split" id="data" aria-labelledby="data-title">
          <h2 id="data-title">Where the numbers come from</h2>
          <p className="ds-caption">
            Hot topics start without topic search terms; <a href="/hot-topics#method">how that list is made</a>. Hot on
            GitHub ranks only new repositories with 100 or more stars: 50% stars gained and forks, 25% growth in new
            projects against the three weeks before, 25% how many different owners are building. Stars gained are
            estimated from each repository&apos;s age, and likely spam is removed. We have not measured how accurate
            the topic matching is. The rest of this section describes the archived briefs.
          </p>
          <p className="ds-caption">
            We collect public YouTube videos, X posts and GitHub activity with our own search terms, so counts
            describe that sample, not the whole market. The YouTube terms include &quot;agent governance&quot;,
            &quot;agent guardrails&quot;, &quot;agent observability&quot; and &quot;agent reliability&quot;, which favours those
            topics; there is no term for build vs buy.
          </p>
          <p className="ds-caption">
            A weekly change is called up or down only if it is at least 3 points and passes a 99% two-proportion
            test. With about 150 videos a week, that takes a move of roughly 12 points.
          </p>
          <p className="ds-caption">{evidenceSnapshot.measurement}</p>
          <p className="ds-source">{topicSignals.caveat}</p>
          <ul className="ds-channels" aria-label="Channels">
            {topicSignals.channels.map((channel) => (
              <li key={channel.name} data-state={channel.state === "Collecting" ? "on" : "off"}>
                {channel.name} · {channel.state}
              </li>
            ))}
          </ul>
          <p className="ds-source">
            Staging pilot. Source tables: Databricks silver_social_posts, gold_entity_adoption and
            gold_repo_adoption. Recommendation: none approved yet. Named reviewer: first review pending.
            Measured result: not started.
          </p>
          <div className="ds-next">
            <h3>What happens next</h3>
            <ul>
              {topicSignals.next.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </section>

        <PipelineStatusPanel />

        <section className="ds-section ds-section-split" id="decision" aria-labelledby="decision-title">
          <h2 id="decision-title">Decision steps</h2>
          <p className="ds-caption">
            Every recommendation carries its source evidence, product mapping,
            confidence, approval state, experiment design, and commercial outcome.
          </p>
          <ol className="ds-rows">
            {decisionLoop.map((stage, index) => (
              <li key={stage.title}>
                <h3>{`${index + 1}. ${stage.title}`}</h3>
                <p>{stage.copy}</p>
                <span>{stage.detail}</span>
              </li>
            ))}
          </ol>
          <ul className="ds-chips" aria-label="Decision safeguards">
            <li>Human approval before activation</li>
            <li>No automatic ad spend</li>
            <li>Incremental revenue and margin</li>
            <li>Snowflake-ready decision records</li>
          </ul>
        </section>

        <section className="ds-section ds-section-split" id="serving" aria-labelledby="serving-title">
          <h2 id="serving-title">Analyst serving in Snowflake</h2>
          <p className="ds-caption">
            The pipeline publishes only validated Gold marts into a dedicated
            read-only analytics schema. Analysts can inspect opportunities,
            approvals, experiments, wins, revenue, and margin without raw payloads,
            provider credentials, or unverified events.
          </p>
          <ol className="ds-rows">
            {servingSteps.map((step, index) => (
              <li key={step.name}>
                <h3>{`${index + 1}. ${step.name}`}</h3>
                <p>{step.detail}</p>
              </li>
            ))}
          </ol>
          <div className="ds-actions">
            <a className="ds-btn ds-btn-secondary" href={baQueryPackUrl} target="_blank" rel="noreferrer">
              Open BA query pack ↗
            </a>
          </div>
        </section>

        <section className="ds-section ds-section-split" id="product" aria-labelledby="product-title">
          <h2 id="product-title">Product outputs</h2>
          <p className="ds-caption">What the platform produces from public conversation, and the control on each output.</p>
          <div className="ds-table-scroll">
            <table className="ds-table ds-table-text">
              <caption className="visually-hidden">Product outputs and their controls</caption>
              <thead>
                <tr>
                  <th scope="col">Output</th>
                  <th scope="col">What it does</th>
                  <th scope="col">Control</th>
                </tr>
              </thead>
              <tbody>
                {capabilities.map((item) => (
                  <tr key={item.title}>
                    <th scope="row">{item.title}</th>
                    <td>{item.copy}</td>
                    <td>{item.control}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ds-section ds-section-split" id="connectors" aria-labelledby="connectors-title">
          <h2 id="connectors-title">Connectors</h2>
          <p className="ds-caption">
            New sources must use approved APIs, durable checkpoints, request controls,
            and the same replayable event contract before they reach product metrics.
          </p>
          <div className="ds-table-scroll">
            <table className="ds-table ds-table-text">
              <caption className="visually-hidden">Connector status by source</caption>
              <thead>
                <tr>
                  <th scope="col">Source</th>
                  <th scope="col">Status</th>
                  <th scope="col">Detail</th>
                </tr>
              </thead>
              <tbody>
                {connectorRoadmap.map((connector) => (
                  <tr key={connector.name}>
                    <th scope="row">{connector.name}</th>
                    <td>{connector.status}</td>
                    <td>{connector.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ds-section ds-section-split" id="architecture" aria-labelledby="architecture-title">
          <h2 id="architecture-title">Architecture</h2>
          <p className="ds-caption">
            Logical separation gives the platform security and ownership boundaries
            without splitting the MVP into a fleet of services. Raw events remain
            immutable, so downstream decisions can be replayed, audited, and improved.
          </p>
          <ol className="ds-rows">
            {architecture.map((plane) => (
              <li key={plane.name}>
                <h3>{plane.name}</h3>
                <p>{plane.detail}</p>
              </li>
            ))}
          </ol>
          <p className="ds-source">Shared foundation: identity, governance, audit, observability.</p>
        </section>

        <section className="ds-section ds-section-split" id="readiness" aria-labelledby="readiness-title">
          <h2 id="readiness-title">What is ready and what is deferred</h2>
          <div className="ds-columns">
            <article className="ds-card">
              <h3>Available now</h3>
              <p className="ds-muted">Pilot-ready</p>
              <ul>
                {availableNow.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
            <article className="ds-card">
              <h3>Deferred production controls</h3>
              <p className="ds-muted">After pilot proof</p>
              <ul>
                {deferred.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          </div>
        </section>

        <section className="ds-section ds-section-split" id="pilot" aria-labelledby="pilot-title">
          <h2 id="pilot-title">Start with approved sources</h2>
          <p className="ds-caption">
            The path runs from external collection through Databricks analytics to
            Snowflake serving. The next source can reuse the same controls,
            checkpoints, event envelope, and delivery path.
          </p>
          <div className="ds-actions">
            <a className="ds-btn ds-btn-secondary" href={githubUrl} target="_blank" rel="noreferrer">
              Read the source ↗
            </a>
            <a className="ds-btn ds-btn-secondary" href={baQueryPackUrl} target="_blank" rel="noreferrer">
              Use the BA query pack ↗
            </a>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
