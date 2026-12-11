// An early read of which topics the collected conversation is about, by channel.
// It is NOT a ranking. The numbers live in `site-snapshot.json`, which is
// generated twice a week (Mon, Thu) by `platform/scripts/export_site_snapshot.py` via the site
// deploy workflow (the copy in git is only the last committed fallback). They come from:
//   - Databricks dev `silver_social_posts`, topics assigned by the pilot-topics-v1
//     keyword rules (not reviewed by a person), non-demo rows only, last 30 days,
//     for both YouTube and X;
//   - GitHub releases from `silver_repo_activity`, last 30 days.
// Post text, authors and titles are deliberately not stored here. Only the static
// text (names, why, channels, next) is written by hand, keyed by topic id.

import snapshot from "./site-snapshot.json";

export type TopicSignal = {
  id: string;
  name: string;
  why: string;
  youtubePosts: number;
  xPosts: number;
  github?: string;
};

type SnapshotTopic = {
  id: string;
  youtubePosts: number;
  xPosts: number;
  github?: string;
};

const topicText: Record<string, { name: string; why: string }> = {
  governance_security: {
    name: "Governance and security",
    why: "Approvals, access control and audit for agents that act on company systems.",
  },
  reliability: {
    name: "Reliability in production",
    why: "Keeping agents correct once live: state, retries, failure handling, observability.",
  },
  evals: {
    name: "Evals",
    why: "Measuring whether an agent does the job, before and after each release.",
  },
  framework: {
    name: "Agent frameworks",
    why: "LangGraph, CrewAI, the OpenAI Agents SDK, Google ADK, Pydantic AI, Microsoft Agent Framework.",
  },
  mcp: {
    name: "MCP",
    why: "Connecting agents to tools and data through the Model Context Protocol.",
  },
  build_vs_buy: {
    name: "Build vs buy",
    why: "Choosing a platform or framework, and what it costs to switch later.",
  },
};

const topics: TopicSignal[] = (snapshot.topics as SnapshotTopic[]).map((t) => ({
  id: t.id,
  name: topicText[t.id]?.name ?? t.id,
  why: topicText[t.id]?.why ?? "",
  youtubePosts: t.youtubePosts,
  xPosts: t.xPosts,
  ...(t.github ? { github: t.github } : {}),
}));

function startHereText(): string {
  const matched = topics
    .filter((t) => t.id === "governance_security" || t.id === "reliability")
    .reduce((sum, t) => sum + t.youtubePosts, 0);
  const pct = snapshot.youtubeTotal > 0 ? Math.round((matched / snapshot.youtubeTotal) * 100) : 0;
  const topX = topics.reduce((best, t) => (t.xPosts > best.xPosts ? t : best), topics[0]);
  // Lowercase for the sentence, but keep acronyms such as MCP intact.
  const topXName = topX.name === "MCP" ? topX.name : topX.name.toLowerCase();
  return `In the last 30 days, ${matched} of ${snapshot.youtubeTotal} YouTube videos (${pct}%) matched governance and security or reliability. On X, ${topXName} led with ${topX.xPosts} of ${snapshot.xTotal} posts.`;
}

function snapshotDateText(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export const topicSignals = {
  asOf: snapshot.asOf,
  youtubeTotal: snapshot.youtubeTotal,
  xTotal: snapshot.xTotal,
  topics,
  channels: [
    { name: "YouTube", state: "Collecting", detail: "Keyword and channel discovery, several runs a day." },
    { name: "X", state: "Collecting", detail: "Capped recent search and curated handles." },
    { name: "GitHub", state: "Collecting", detail: "Daily snapshots and releases for 7 watched repos. An adoption signal, not posts." },
    { name: "Instagram", state: "Not collected", detail: "Out of scope for this pilot: access is gated." },
  ],
  startHere: startHereText(),
  next: [
    "Have a person review a labelled sample so topic quality is measured against human labels.",
    "Have a named reviewer approve the first recommendation.",
    "Add technology-mention and content-type counts here once they are validated.",
  ],
  caveat: `Snapshot from ${snapshotDateText(snapshot.asOf)}. Topics come from keyword rules that reached about 55% primary accuracy on a sealed test set, and no topic has passed the quality gate, so these counts are a prompt to check, not a ranking. No post text, author or score is shown.`,
};
