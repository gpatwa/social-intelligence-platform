// Hot topics among new GitHub repositories, ranked on GitHub signals only. Scores come from
// `score-github` in `platform/src/social_intelligence/hot_topics.py` with the topics file
// `platform/config/hot_topics/weeks/<date>-github.json`. A person approves the list, and
// "about" lines are our own words. Merging a change here publishes it at the next deploy.

import data from "./github-topics.json";
import { formatWeekRange } from "./briefs";

export type GithubTopic = {
  id: string;
  name: string;
  summary: string;
  label: string;
  newRepos: number[]; // this week, the week before; spam removed
  weekStars: number; // estimated from each repository's age
  idea?: string;
  repos: { name: string; about: string; stars: number; url: string }[];
};

export const githubTopics: GithubTopic[] = data.topics;
export const githubTopicsWeek = formatWeekRange(data.weekStart, data.weekEnd);
export const githubStarsAsOf = data.starsAsOf;

/** "15,200": estimates are rounded to the nearest hundred. */
export const roundStars = (n: number) => (Math.round(n / 100) * 100).toLocaleString("en-US");
