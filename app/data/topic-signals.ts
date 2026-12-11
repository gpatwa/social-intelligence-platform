// A static, dated early read of which topics the collected conversation is about,
// by channel. It is NOT a ranking and NOT live. Every number below comes from one
// of two places, named next to it on the page:
//   - Databricks dev `silver_social_posts`, topics assigned by the pilot-topics-v1
//     keyword rules (not reviewed by a person), non-demo rows only: YouTube videos
//     published in the last 30 days, and X posts from one collection day (10 Dec);
//   - GitHub releases from `silver_repo_activity`, last 30 days.
// Post text, authors and titles are deliberately not stored here.
// Slice 3 of platform/docs/LANDING_REDESIGN_PLAN.md replaces this file with a
// CI-exported snapshot.

export type TopicSignal = {
  id: string;
  name: string;
  why: string;
  youtubePosts: number;
  xPosts: number;
  github?: string;
};

export const topicSignals = {
  asOf: "2026-12-11",
  youtubeTotal: 264,
  xTotal: 111,
  topics: [
    {
      id: "governance_security",
      name: "Governance and security",
      why: "Approvals, access control and audit for agents that act on company systems.",
      youtubePosts: 95,
      xPosts: 28,
    },
    {
      id: "reliability",
      name: "Reliability in production",
      why: "Keeping agents correct once live: state, retries, failure handling, observability.",
      youtubePosts: 52,
      xPosts: 3,
    },
    {
      id: "evals",
      name: "Evals",
      why: "Measuring whether an agent does the job, before and after each release.",
      youtubePosts: 20,
      xPosts: 9,
    },
    {
      id: "framework",
      name: "Agent frameworks",
      why: "LangGraph, CrewAI, the OpenAI Agents SDK, Google ADK, Pydantic AI, Microsoft Agent Framework.",
      youtubePosts: 12,
      xPosts: 17,
      github: "39 releases across 6 framework repos in 30 days",
    },
    {
      id: "mcp",
      name: "MCP",
      why: "Connecting agents to tools and data through the Model Context Protocol.",
      youtubePosts: 8,
      xPosts: 15,
      github: "4 releases in the reference servers repo in 30 days",
    },
    {
      id: "build_vs_buy",
      name: "Build vs buy",
      why: "Choosing a platform or framework, and what it costs to switch later.",
      youtubePosts: 1,
      xPosts: 1,
    },
  ] satisfies TopicSignal[],
  channels: [
    { name: "YouTube", state: "Collecting", detail: "Keyword and channel discovery, several runs a day." },
    { name: "X", state: "Collecting", detail: "Capped recent search and curated handles." },
    { name: "GitHub", state: "Collecting", detail: "Daily snapshots and releases for 7 watched repos. An adoption signal, not posts." },
    { name: "Instagram", state: "Not collected", detail: "Out of scope for this pilot: access is gated." },
  ],
  startHere:
    "In the last 30 days, 147 of 264 YouTube videos (56%) matched governance and security or reliability. On X, governance and security led with 28 of 111 posts.",
  next: [
    "Have a person review a labelled sample so topic quality is measured against human labels.",
    "Have a named reviewer approve the first recommendation.",
    "Add technology-mention and content-type counts here once they are validated.",
  ],
  caveat:
    "Snapshot from 11 Dec 2026. Topics come from keyword rules that reached about 55% primary accuracy on a sealed test set, and no topic has passed the quality gate, so these counts are a prompt to check, not a ranking. X covers one collection day (10 Dec) because X collection was paused for most of the period. No post text, author or score is shown.",
};
