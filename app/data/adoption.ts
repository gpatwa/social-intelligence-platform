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
  kicker: "GitHub adoption",
  heading: "Adoption next to the conversation.",
  intro:
    "GitHub activity for the 7 watched agent repositories, beside how often each is mentioned in collected YouTube and X posts. Ordered by stars, not ranked.",
  resetLabel: "Reset on GitHub",
  resetFootnote: "Star count was reset on GitHub, so 30-day growth is not shown.",
};

export function adoptionCaveat(rows: AdoptionRow[], asOf: string | null, formatDate: (iso: string) => string): string {
  const resetNames = rows.filter((r) => r.starsReset).map((r) => r.name);
  const parts = [
    `GitHub snapshot from ${asOf ? formatDate(asOf) : "an unknown date"}.`,
    "Stars and forks show attention, not production use.",
    "Mentions come from keyword matching on collected posts and are small samples.",
  ];
  if (resetNames.length > 0) {
    const list =
      resetNames.length === 1
        ? resetNames[0]
        : `${resetNames.slice(0, -1).join(", ")} and ${resetNames[resetNames.length - 1]}`;
    parts.push(
      `${list}${resetNames.length === 1 ? "'s star count was" : " star counts were"} reset on GitHub this month, so ${
        resetNames.length === 1 ? "its growth is" : "their growth is"
      } not shown.`,
    );
  }
  return parts.join(" ");
}
