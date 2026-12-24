// Weekly briefs: one per ISO week (Monday to Sunday, UTC), built by `build_briefs` in
// `platform/scripts/export_site_snapshot.py`, where all rules live and are tested.
// This file only reads the `briefs` key of `site-snapshot.json` and formats it.

import snapshot from "./site-snapshot.json";
import { topicSignals } from "./topic-signals";
import type { WeeklyCall } from "./weekly";

export type BriefTopicChannel = {
  count: number;
  share: number | null;
  changePoints: number | null;
  call: WeeklyCall | null;
};

export type BriefChannel = {
  total: number;
  activeDays: number;
  comparable: boolean;
  reason: string | null;
};

export type Brief = {
  week: string; // "2026-w51"
  weekStart: string;
  weekEnd: string;
  channels: { youtube: BriefChannel; x: BriefChannel };
  topics: { id: string; youtube: BriefTopicChannel; x: BriefTopicChannel }[];
  headline: string;
  tools: { entityId: string; name: string; mentions: number }[];
  releases: { repo: string; title: string; url: string; date: string }[];
  evidence: { platform: "X" | "YouTube"; topic: string; published: string; url: string }[];
};

/** Newest first. */
export const briefs: Brief[] = (snapshot as unknown as { briefs?: Brief[] }).briefs ?? [];

export const siteOrigin = "https://signals.koraiq.dev";
export const rssPath = "/brief/rss.xml";

export function briefPath(week: string): string {
  return `/brief/${week}`;
}

function parts(iso: string) {
  const date = new Date(`${iso}T00:00:00Z`);
  return {
    day: date.getUTCDate(),
    month: date.toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" }),
    year: date.getUTCFullYear(),
  };
}

/** "14–20 Dec 2026", "30 Nov – 6 Dec 2026" or "29 Dec 2026 – 4 Jan 2027". */
export function formatWeekRange(start: string, end: string): string {
  const a = parts(start);
  const b = parts(end);
  const last = `${b.day} ${b.month} ${b.year}`;
  if (a.year !== b.year) return `${a.day} ${a.month} ${a.year} – ${last}`;
  if (a.month !== b.month) return `${a.day} ${a.month} – ${last}`;
  return `${a.day}–${last}`;
}

/** "Week 51, 2026" for "2026-w51". */
export function weekLabel(week: string): string {
  const [year, number] = week.split("-w");
  return `Week ${Number(number)}, ${year}`;
}

export function topicName(id: string): string {
  return topicSignals.topics.find((t) => t.id === id)?.name ?? id;
}

export function formatBriefChange(item: BriefTopicChannel): string {
  if (item.call === null || item.changePoints === null) return "not comparable";
  const sign = item.changePoints > 0 ? "+" : item.changePoints < 0 ? "−" : "";
  return `${sign}${Math.abs(item.changePoints).toFixed(1)} pts, ${item.call}`;
}
