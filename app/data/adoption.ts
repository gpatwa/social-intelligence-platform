// GitHub adoption next to conversation volume for the watched agent repositories.
// The numbers live in `site-snapshot.json`, written by
// `platform/scripts/export_site_snapshot.py` from the Databricks gold tables
// `gold_entity_adoption` and `gold_repo_adoption`. Stars and forks show attention,
// not production use. A star count that falls is a reset on GitHub, not real loss,
// so the exporter nulls the growth and sets `starsReset`.

import snapshot from "./site-snapshot.json";

export type AdoptionRow = {
  entityId: string;
  name: string;
  repo: string;
  repoUrl: string;
  stars: number | null;
  forks: number | null;
  starsGrowth30d: number | null;
  starsReset: boolean;
  releases30d: number;
  lastRelease: string | null;
  mentions30d: number;
};

export const adoptionRows: AdoptionRow[] = (snapshot.adoption ?? []) as AdoptionRow[];
export const adoptionAsOf: string | null = (snapshot.adoptionAsOf ?? null) as string | null;

export function formatCount(n: number | null | undefined): string {
  if (n === null || n === undefined) return "n/a";
  if (Math.abs(n) < 1000) return String(n);
  const k = Math.round(Math.abs(n) / 100) / 10;
  if (k >= 1000) return `${(Math.round(Math.abs(n) / 100000) / 10).toString()}M`;
  return `${n < 0 ? "-" : ""}${k}k`;
}

export function formatGrowth(n: number | null): string {
  if (n === null) return "n/a";
  return `${n > 0 ? "+" : ""}${n.toLocaleString("en-US")}`;
}

export const adoptionCopy = {
  heading: "GitHub activity for agent tools",
  intro:
    "Seven open-source projects we watch, and how often each is mentioned on YouTube and X. Ordered by stars.",
  resetLabel: "Reset on GitHub",
  resetFootnote: "Star count was reset on GitHub, so 30-day growth is not shown.",
};
