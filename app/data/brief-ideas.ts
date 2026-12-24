// One content idea per weekly brief. Ideas are drafted with AI from that week's YouTube
// titles, then approved by a person. An idea without an `approvedOn` date is a draft and
// is never shown; the page falls back to the topic's standing idea in `angles.ts`.

import ideas from "./brief-ideas.json";

export type BriefIdea = {
  topic: string;
  hook?: string; // leads the page and share card instead of the counted headline
  idea: string;
  why: string;
  sources: { label: string; url: string }[]; // labels describe the video title, not a viewing
  approvedOn: string | null; // ISO date the owner approved it
};

export function approvedIdea(week: string | undefined): BriefIdea | null {
  const idea = week ? (ideas as Record<string, BriefIdea>)[week] : undefined;
  return idea?.approvedOn ? idea : null;
}
