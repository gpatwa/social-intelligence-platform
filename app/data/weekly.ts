// Week over week: posts in the last 7 days against the 7 days before, per platform.
// All rules (windows, minimum days and posts, the 3-point and 5-post thresholds) live in
// `platform/scripts/export_site_snapshot.py` and are tested there. This file only reads
// the optional `weekly` key of `site-snapshot.json` and formats it. The committed JSON
// may not have the key yet.

import snapshot from "./site-snapshot.json";

export type WeeklyCall = "up" | "down" | "about the same" | "too few to call";

export type WeeklyTopicPlatform = {
  current: number;
  previous: number;
  currentShare: number | null;
  previousShare: number | null;
  changePoints: number | null;
  call: WeeklyCall | null;
};

export type WeeklyWindow = { total: number; activeDays: number };

export type WeeklyPlatform = {
  comparable: boolean;
  reason: string | null;
  current: WeeklyWindow;
  previous: WeeklyWindow;
};

export type WeeklySnapshot = {
  currentFrom: string;
  currentTo: string;
  previousFrom: string;
  previousTo: string;
  platforms: { youtube: WeeklyPlatform; x: WeeklyPlatform };
  topics: { id: string; youtube: WeeklyTopicPlatform; x: WeeklyTopicPlatform }[];
};

export const weekly: WeeklySnapshot | undefined = (
  snapshot as unknown as { weekly?: WeeklySnapshot }
).weekly;

export function formatWeeklyChange(item: WeeklyTopicPlatform): string {
  if (item.call === null || item.changePoints === null) return "not compared";
  if (item.call === "up") return `up ${Math.abs(item.changePoints).toFixed(1)} points`;
  if (item.call === "down") return `down ${Math.abs(item.changePoints).toFixed(1)} points`;
  return item.call;
}

export function formatWeeklyCell(count: number, share: number | null): string {
  return share === null ? String(count) : `${count} · ${share.toFixed(1)}%`;
}
