// A dated sample of real evidence. The data lives in `site-snapshot.json`, which is
// generated twice a week (Mon, Thu) by `platform/scripts/export_site_snapshot.py` via the site deploy
// workflow (the copy in git is only the last committed fallback). Evidence is the
// newest YouTube videos matched by both a topic rule and a named technology (X posts
// are counted but not used as evidence). It is picked automatically, so an item can
// occasionally be off-topic.
//
// What is shown on purpose: platform, pilot topic, publication date and a link to
// the source. What is not: post text, author, and any ranking score. The ranked-
// evidence scores are still computed under the legacy `topic:lifestyle` decision
// key, so showing them here would over-claim.

import snapshot from "./site-snapshot.json";

export type EvidenceItem = {
  platform: "X" | "YouTube";
  topic: string;
  published: string; // ISO date
  url: string;
};

export const evidenceSnapshot = {
  asOf: snapshot.asOf,
  source: "Databricks silver_social_posts, pilot-topics-v1 rules; items picked automatically",
  items: snapshot.evidence as EvidenceItem[],
  measurement:
    "Topics come from keyword rules that scored about 55% primary accuracy on a sealed test set of 120 posts (2026-11-10); no topic passed the quality gate. Items are picked automatically (newest YouTube videos matched by both a topic rule and a named technology), not checked by hand.",
};

export function formatSnapshotDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
