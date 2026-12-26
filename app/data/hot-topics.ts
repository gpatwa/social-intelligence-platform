// The published hot topics list, one week at a time. Counts come from
// `platform/src/social_intelligence/hot_topics.py`, scored with the topics file in
// `platform/config/hot_topics/weeks/`. Only topics a person marked hot are listed.
// Source labels are our own words for a title; post titles and authors are not stored here.
// Merging a change to `hot-topics.json` publishes it at the next scheduled deploy.

import data from "./hot-topics.json";
import { formatWeekRange } from "./briefs";

export type HotTopic = {
  id: string;
  name: string;
  summary: string;
  label: string;
  hnStories: number[]; // this week, the week before
  newRepos: number[]; // this week, the week before; spam removed
  creators: number[]; // of the 14 channels: this week, the week before
  idea?: string;
  sources: { label: string; url: string }[];
};

export const hotTopicsPath = "/hot-topics";
export const hotTopics: HotTopic[] = data.topics;
export const hotTopicsWeek = formatWeekRange(data.weekStart, data.weekEnd);
export const hotTopicsWeekEnd = data.weekEnd;
