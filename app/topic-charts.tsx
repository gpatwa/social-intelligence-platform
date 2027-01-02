"use client";

import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { GithubTopic } from "./data/github-topics";
import type { HotTopic } from "./data/hot-topics";

const SOURCES = [
  { key: "hnStories", name: "Hacker News", unit: "stories" },
  { key: "newRepos", name: "GitHub", unit: "new repositories" },
  { key: "creators", name: "YouTube", unit: "of 14 channels" },
] as const;

type SourceKey = (typeof SOURCES)[number]["key"];
const TOP = 3;
const full = (n: number) => n.toLocaleString("en-US");
const about = (n: number) => full(Math.round(n / 100) * 100);
const width = (value: number, max: number) => ({ width: `${max > 0 ? (100 * value) / max : 0}%` }) as CSSProperties;
/** The largest count in a source, over both weeks, so sizes compare within that source only. */
const largest = (topics: HotTopic[], key: SourceKey) => Math.max(1, ...topics.flatMap((topic) => topic[key]));

/** One upright bar per source. Height is the count against that source's own largest. */
function SignalBars({ topic, all }: { topic: HotTopic; all: HotTopic[] }) {
  return (
    <span className="tc-signal">
      {SOURCES.map(({ key, name }) => (
        <span key={key} data-source={key} title={name}>
          <span className="tc-signal-track" aria-hidden="true">
            <i style={{ height: `${(100 * topic[key][0]) / largest(all, key)}%` }} />
          </span>
          <span className="visually-hidden">{`${name} `}</span>
          {topic[key][0]}
        </span>
      ))}
    </span>
  );
}

/** "+27" or "−3" against the week before; nothing when unchanged. */
const change = ([now, before]: number[]) =>
  now > before ? `+${now - before}` : now < before ? `−${before - now}` : "";

function SourceBars({ topic, all }: { topic: HotTopic; all: HotTopic[] }) {
  return (
    <dl className="tc-pairs">
      {SOURCES.map(({ key, name, unit }) => {
        const [now, before] = topic[key];
        const max = largest(all, key);
        return (
          <div key={key} data-source={key} title={`${name}: ${now} ${unit}, ${before} the week before`}>
            <dt>{name}</dt>
            <dd>
              <span className="tc-track">
                <i className="tc-now" style={width(now, max)} />
                <i className="tc-before" style={width(before, max)} />
              </span>
              <span className="tc-value">{now}</span>
              <span className="visually-hidden">{`${unit}, ${before} the week before`}</span>
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function RepoBars({ topic }: { topic: GithubTopic }) {
  const max = Math.max(1, ...topic.repos.map((repo) => repo.stars));
  return (
    <ul className="tc-repos" data-source="newRepos">
      {topic.repos.map((repo) => (
        <li key={repo.url}>
          <a href={repo.url} target="_blank" rel="noopener noreferrer">
            {repo.name} ↗
          </a>
          <small>{repo.about}</small>
          <span className="tc-track">
            <i className="tc-now" style={width(repo.stars, max)} />
          </span>
          <span className="tc-value">
            {full(repo.stars)}
            <span className="visually-hidden"> stars</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function Legend() {
  return (
    <ul className="tc-legend">
      <li>
        <i className="tc-key-now" /> This week
      </li>
      <li>
        <i className="tc-key-before" /> Week before
      </li>
    </ul>
  );
}

const TABS = [
  { id: "all", source: undefined, name: "All", measure: "Top 3 overall. Bar height: coverage in each source" },
  { id: "hnStories", source: "hnStories", name: "Hacker News", measure: "Stories this week" },
  { id: "github", source: "newRepos", name: "GitHub", measure: "Stars gained this week, estimated" },
  { id: "creators", source: "creators", name: "YouTube", measure: "Channels covering it, of the 14 we follow" },
] as const;

type TabId = (typeof TABS)[number]["id"];

/** Home page: the top three for each source, with the picked topic beside them. */
export function TopTopics({ hot, github }: { hot: HotTopic[]; github: GithubTopic[] }) {
  const [tab, setTab] = useState<TabId>("all");
  const [picked, setPicked] = useState(0);
  const detail = useRef<HTMLDivElement>(null);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const select = (id: TabId) => {
    setTab(id);
    setPicked(0);
  };

  // On a phone the details sit below the list, so a tap has to bring them into view.
  const pick = (index: number) => {
    setPicked(index);
    if (window.matchMedia("(max-width: 800px)").matches) {
      requestAnimationFrame(() => detail.current?.scrollIntoView());
    }
  };

  const rows =
    tab === "github"
      ? [...github].sort((a, b) => b.weekStars - a.weekStars).slice(0, TOP)
      : tab === "all"
        ? hot.slice(0, TOP)
        : [...hot].sort((a, b) => b[tab][0] - a[tab][0]).slice(0, TOP);
  const amount = (topic: HotTopic | GithubTopic) =>
    "weekStars" in topic ? topic.weekStars : tab === "all" || tab === "github" ? 0 : topic[tab][0];
  const max = Math.max(1, ...rows.map(amount));
  const topic = rows[picked];
  const isGithub = "weekStars" in topic;

  const source = TABS.find(({ id }) => id === tab)?.source;

  return (
    <div className="tc-top" data-source={source}>
      <div className="tc-tabs" role="tablist" aria-label="Source">
        {TABS.map(({ id, source: tabSource, name }, index) => (
          <button
            key={id}
            data-source={tabSource}
            ref={(el) => {
              tabs.current[index] = el;
            }}
            type="button"
            role="tab"
            id={`tab-${id}`}
            aria-selected={tab === id}
            aria-controls="top-panel"
            tabIndex={tab === id ? 0 : -1}
            onClick={() => select(id)}
            onKeyDown={(event) => {
              const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
              if (step === 0) return;
              event.preventDefault();
              const next = (index + step + TABS.length) % TABS.length;
              select(TABS[next].id);
              tabs.current[next]?.focus();
            }}
          >
            {tabSource ? <i className="tc-dot" /> : null}
            {name}
          </button>
        ))}
      </div>
      <div className="tc-panel" id="top-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        <div>
          <p className="tc-measure">{TABS.find(({ id }) => id === tab)?.measure}</p>
          <ol className="tc-rows">
            {rows.map((row, index) => (
              <li key={row.id}>
                <button
                  type="button"
                  data-compact={tab === "all" ? "" : undefined}
                  aria-pressed={index === picked} onClick={() => pick(index)}
                >
                  <span className="tc-rank" aria-hidden="true">
                    {index + 1}
                  </span>
                  <span className="tc-name">{row.name}</span>
                  {tab === "all" && !("weekStars" in row) ? (
                    <SignalBars topic={row} all={hot} />
                  ) : (
                    <span className="tc-bar">
                      <span className="tc-track">
                        <i className="tc-now" style={width(amount(row), max)} />
                      </span>
                      <span className="tc-value">{isGithub ? about(amount(row)) : amount(row)}</span>
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ol>
          <a className="ds-btn ds-btn-secondary" href={isGithub ? "/hot-topics#github" : "/hot-topics"}>
            {isGithub ? `See all ${github.length} on GitHub` : `See all ${hot.length} hot topics`}
          </a>
        </div>
        <div className="tc-detail" aria-live="polite" ref={detail}>
          <span className="ds-chip">{topic.label}</span>
          <h2>{topic.name}</h2>
          <p>{topic.summary}</p>
          {isGithub ? (
            <>
              <h3>Most-starred new projects</h3>
              <RepoBars topic={topic} />
            </>
          ) : (
            <>
              <SourceBars topic={topic} all={hot} />
              <Legend />
            </>
          )}
          {topic.idea ? (
            <p className="tc-idea">
              <strong>Write this:</strong> {topic.idea}
            </p>
          ) : null}
          {isGithub ? null : (
            <a className="tc-link" href={topic.sources[0].url} target="_blank" rel="noopener noreferrer">
              {topic.sources[0].label} ↗
            </a>
          )}
        </div>
      </div>
    </div>
  );
}

/** A link such as /hot-topics#gemini opens that topic. */
function useOpenFromHash() {
  useEffect(() => {
    const open = () => {
      const target = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
      if (target instanceof HTMLDetailsElement) {
        target.open = true;
        target.scrollIntoView();
      }
    };
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, []);
}

/** Hot topics page: every topic against every source. Rows open without scripts. */
export function TopicMap({ topics }: { topics: HotTopic[] }) {
  const [sort, setSort] = useState<"score" | SourceKey>("score");
  useOpenFromHash();
  const rows = sort === "score" ? topics : [...topics].sort((a, b) => b[sort][0] - a[sort][0]);
  return (
    <div className="tc-map">
      <div className="tc-map-tools">
        <div className="tc-sort" role="group" aria-label="Sort by">
          <span>Sort by</span>
          {[{ key: "score" as const, name: "Score" }, ...SOURCES].map(({ key, name }) => (
            <button
              key={key}
              type="button"
              data-source={key === "score" ? undefined : key}
              aria-pressed={sort === key} onClick={() => setSort(key)}>
              {key === "score" ? null : <i className="tc-dot" />}
              {name}
            </button>
          ))}
        </div>
        <p className="tc-measure">+ or − is the change from the week before</p>
      </div>
      <div className="tc-map-head" aria-hidden="true">
        <span>Topic</span>
        {SOURCES.map(({ key, name }) => (
          <span key={key} data-source={key}>
            {name}
          </span>
        ))}
      </div>
      {rows.map((topic) => (
        <details key={topic.id} id={topic.id} className="tc-row">
          <summary>
            <span className="tc-name">
              {topic.name}
              <small>{topic.label}</small>
            </span>
            {SOURCES.map(({ key, name, unit }) => (
              <span
                key={key}
                data-source={key}
                className="tc-cell"
                title={`${name}: ${topic[key][0]} ${unit}, ${topic[key][1]} the week before`}
              >
                <span className="tc-value">
                  {topic[key][0] || "–"}
                  <small aria-hidden="true">{change(topic[key]) || "\u00a0"}</small>
                </span>
                <span className="tc-meter" aria-hidden="true">
                  <i style={width(topic[key][0], largest(topics, key))} />
                </span>
                <span className="visually-hidden">{` ${name} ${unit}, ${topic[key][1]} the week before`}</span>
              </span>
            ))}
          </summary>
          <div className="tc-open">
            <div>
              <p>{topic.summary}</p>
              {topic.idea ? (
                <p className="tc-idea">
                  <strong>Write this:</strong> {topic.idea}
                </p>
              ) : null}
            </div>
            <ul className="ds-link-list">
              {topic.sources.map((source) => (
                <li key={source.url}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer">
                    {source.label} ↗
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </details>
      ))}
    </div>
  );
}

/** Hot topics page: the whole GitHub list as bars that open to the projects. */
export function GithubBars({ topics }: { topics: GithubTopic[] }) {
  const max = Math.max(1, ...topics.map((topic) => topic.weekStars));
  return (
    <div className="tc-map" data-source="newRepos">
      {topics.map((topic) => (
        <details key={topic.id} id={topic.id} className="tc-row tc-row-bar">
          <summary>
            <span className="tc-name">
              {topic.name}
              <small>{topic.label}</small>
            </span>
            <span className="tc-bar">
              <span className="tc-track">
                <i className="tc-now" style={width(topic.weekStars, max)} />
              </span>
              <span className="tc-value">{about(topic.weekStars)}</span>
            </span>
          </summary>
          <div className="tc-open">
            <div>
              <p>{topic.summary}</p>
              <p>{`New projects: ${topic.newRepos[0]} (${topic.newRepos[1]} the week before)`}</p>
              {topic.idea ? (
                <p className="tc-idea">
                  <strong>Write this:</strong> {topic.idea}
                </p>
              ) : null}
            </div>
            <RepoBars topic={topic} />
          </div>
        </details>
      ))}
    </div>
  );
}
