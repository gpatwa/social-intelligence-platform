import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import test from "node:test";

async function listDirectoryIfPresent(url) {
  try {
    return await readdir(url);
  } catch (error) {
    if (error && typeof error === "object" && error.code === "ENOENT") {
      return [];
    }
    throw error;
  }
}

async function render(path = "/") {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request(`https://social-intelligence.example${path}`, {
      headers: {
        accept: "text/html",
        host: "social-intelligence.example",
        "x-forwarded-host": "social-intelligence.example",
        "x-forwarded-proto": "https",
      },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );
}

async function loadWorker() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}-api`);
  return (await import(workerUrl.href)).default;
}

test("server-renders the Social Intelligence landing page", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(
    html,
    /<title>Social Intelligence: what AI builders are talking about<\/title>/i,
  );
  assert.match(html, /Know what AI builders are talking about before you write/);
  // First screen: a tab for each source, the top three topics, and a way into the full list.
  const hot = JSON.parse(await readFile(new URL("../app/data/hot-topics.json", import.meta.url), "utf8")).topics;
  const first = html.match(/<section class="ds-hero[^"]*"[\s\S]*?<\/section>/)?.[0] ?? "";
  for (const topic of hot.slice(0, 3)) assert.ok(textOf(first).includes(topic.name), topic.id);
  assert.match(textOf(first), new RegExp(`See all ${hot.length} hot topics`));
  assert.match(first, /href="\/hot-topics#method"/);
  assert.match(first, /accuracy not measured/);
  assert.ok(!textOf(first).includes(hot[3].name));
  assert.deepEqual(
    [...first.matchAll(/role="tab"[^>]*>(?:<i class="tc-dot"><\/i>)?([^<]+)</g)].map((m) => m[1]),
    ["All", "Hacker News", "GitHub", "YouTube"],
  );
  assert.ok(html.includes('<meta property="og:image" content="https://signals.koraiq.dev/og/hot-topics.png"'));
  // GitHub's whole list is on the hot topics page, with dates, sources and limits.
  const map = await (await render("/hot-topics")).text();
  const github = JSON.parse(await readFile(new URL("../app/data/github-topics.json", import.meta.url), "utf8"));
  const code = textOf(map.match(/<section class="ds-section" id="github"[\s\S]*?<\/section>/)?.[0] ?? "");
  for (const topic of github.topics) {
    assert.ok(code.includes(topic.name), topic.id);
    for (const repo of topic.repos) {
      assert.match(repo.url, /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+$/);
      assert.ok(code.includes(`href="${repo.url}"`), repo.url);
    }
  }
  assert.match(code, /18–24 Dec 2026/);
  assert.match(code, /We have not checked the code/);
  // The fixed topics and the weekly brief are gone from the home page.
  assert.doesNotMatch(
    html.match(/<main[\s\S]*<\/main>/)[0],
    /Governance and security|Reliability in production|Build vs buy|right about 55%|Latest videos|latest brief/i,
  );
  // Internal workings live on /how-it-works, not here.
  assert.doesNotMatch(html, /Databricks|silver_|gold_|quality gate|Pipeline status/);
  assert.match(html, /href="\/how-it-works"/);
  assert.match(html, /href="\/pilot"/);
});

test("server-renders the hot topics a person marked hot, with dates, sources and limits", async () => {
  const { topics } = JSON.parse(await readFile(new URL("../app/data/hot-topics.json", import.meta.url), "utf8"));
  const response = await render("/hot-topics");
  assert.equal(response.status, 200);
  const html = await response.text();
  const text = textOf(html);
  assert.match(text, /18–24 Dec 2026/);
  // Each topic is a row that opens without scripts, with its counts readable as text.
  for (const topic of topics) assert.ok(html.includes(`<details id="${topic.id}"`), topic.id);
  assert.match(text, /Hacker News<!-- --> stories|Hacker News stories, 3 the week before/);
  for (const topic of topics) {
    assert.ok(text.includes(topic.name), topic.id);
    for (const source of topic.sources) assert.ok(html.includes(`href="${source.url}"`), source.url);
  }
  assert.match(text, /accuracy not measured/);
  assert.match(text, /made by Anthropic/);
  const home = await (await render("/")).text();
  assert.match(home.match(/<section class="ds-hero[^"]*"[\s\S]*?<\/section>/)[0], /href="\/hot-topics"/);
});

test("server-renders the how-it-works page", async () => {
  const response = await render("/how-it-works");
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>How it works — Social Intelligence<\/title>/);
  // Method, limits and pipeline status.
  assert.match(html, /id="data"/);
  assert.match(html, /about 55% primary accuracy on a sealed test set of 120 posts/);
  assert.match(html, /Snapshot from \d{1,2} \w{3} \d{4}/);
  assert.match(html, /not a ranking/i);
  assert.match(html, /Not collected/);
  assert.match(html, /Staging pilot/);
  assert.match(html, /none approved yet/);
  assert.match(html, /first review pending/);
  assert.match(html, /<h2 id="status-title">Pipeline status<\/h2>/);
  assert.match(html, /Only the YouTube collector reports here today\./);
  assert.match(html, /Databricks · gold_connector_operations/);
  // Before any telemetry arrives the status strip claims no success.
  assert.match(html, /Last successful run: none reported/);
  assert.doesNotMatch(html, />Healthy</);
  assert.match(html, /Google quota/);
  assert.match(html, /Control plane/);
  assert.match(html, /Data plane/);
  assert.match(html, /Experience plane/);
  assert.match(html, /Decision steps/);
  assert.match(html, /Opportunity/);
  assert.match(html, /Recommendation/);
  assert.match(html, /Experiment/);
  assert.match(html, /Campaign intelligence/);
  assert.match(html, /Analyst serving in Snowflake/);
  assert.match(html, /Open BA query pack/);
  assert.match(html, /Human approval before activation/);
  assert.match(html, /No automatic ad spend/);
  assert.match(html, /Needs authorization/);
  assert.match(html, /Approval pending/);
  assert.match(html, /id="pilot"/);
});

test("server-renders the pilot tools page", async () => {
  const response = await render("/pilot");
  assert.equal(response.status, 200);
  const html = await response.text();
  assert.match(html, /<title>Pilot tools — Social Intelligence<\/title>/);
  assert.match(html, /Agent Stack Advisor/);
  assert.match(html, /Deterministic document workflow/);
  assert.match(html, /No provisioning\. No credentials\. No automatic spend\./);
  assert.match(html, /Internal Pilot Workspace/);
  assert.match(html, /Open source/);
  assert.match(html, /no sample post is fabricated/);
  // Sample workspace items carry no scores.
  assert.match(html, /Illustrative examples from the pilot brief, not scored\./);
  assert.doesNotMatch(html, /<span>(91|86|82|84)<\/span>/);
  assert.match(html, /Human approval before external action/);
});

test("makes no typed claim about live state, fixed metrics or the internal workspace", async () => {
  const pages = await Promise.all(
    ["/", "/how-it-works", "/pilot"].map(async (path) => (await render(path)).text()),
  );
  const html = pages.join("\n");
  // Status words come from the computed status panel, never from page copy.
  for (const claim of [
    /Operational/,
    /Discovery and serving are live/,
    /collection are live/,
    /Live YouTube/,
    /<b>22<\/b>/,
    /<b>111<\/b>/,
    /<b>100%<\/b>/,
    /Latest verified delivery/,
    /View the successful run/,
    /Open the analytics workspace/,
    /Open governed metrics/,
  ]) {
    assert.doesNotMatch(html, claim, String(claim));
  }
  assert.doesNotMatch(html, /Pilot-ready<\/div>/); // the hero eyebrow says "Staging pilot"
  // No internal Databricks workspace host, dashboard id or old CI run link on a public page.
  assert.doesNotMatch(html, /cloud\.databricks\.com/);
  assert.doesNotMatch(html, /dashboardsv3/);
  assert.doesNotMatch(html, /actions\/runs\/\d+/);
  // The status panel is not one big live region; only its summary is announced.
  assert.doesNotMatch(html, /<section[^>]*id="status"[^>]*aria-live/);
  assert.match(html, /role="status"/);
});

test("removes the disposable starter preview", async () => {
  const [page, layout, packageJson] = await Promise.all([
    readFile(new URL("../app/page.tsx", import.meta.url), "utf8"),
    readFile(new URL("../app/layout.tsx", import.meta.url), "utf8"),
    readFile(new URL("../package.json", import.meta.url), "utf8"),
  ]);

  assert.doesNotMatch(page, /SkeletonPreview|codex-preview/);
  assert.doesNotMatch(layout, /Starter Project|codex-preview|_sites-preview/);
  assert.doesNotMatch(packageJson, /react-loading-skeleton/);
  assert.deepEqual(
    await listDirectoryIfPresent(
      new URL("../app/_sites-preview", import.meta.url),
    ),
    [],
  );
});

test("fails closed when the public metrics store is unavailable", async () => {
  const worker = await loadWorker();
  const response = await worker.fetch(
    new Request("https://social-intelligence.example/api/pipeline-status"),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );

  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), {
    available: false,
    source: "Databricks · gold_connector_operations",
    status: "PENDING",
    operationalStatus: "AWAITING_TELEMETRY",
    message: "Metrics store is not configured",
  });
});

test("fails closed when the metrics table is not initialized", async () => {
  const worker = await loadWorker();
  const response = await worker.fetch(
    new Request("https://social-intelligence.example/api/pipeline-status"),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
      DB: {
        prepare() {
          return {
            async first() {
              throw new Error("no such table: pipeline_status");
            },
          };
        },
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );

  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), {
    available: false,
    source: "Databricks · gold_connector_operations",
    status: "PENDING",
    operationalStatus: "AWAITING_TELEMETRY",
    message: "Metrics store schema is not initialized",
  });
});

test("primary navigation is shared, follows page order and has a menu button", async () => {
  for (const path of ["/", "/hot-topics", "/how-it-works", "/pilot", "/brief"]) {
    const html = await (await render(path)).text();
    const nav = html.match(/<nav[^>]*id="site-nav-links"[\s\S]*?<\/nav>/)?.[0] ?? "";
    const hrefs = [...nav.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
    assert.deepEqual(hrefs, ["/hot-topics#github", "/#ideas", "/brief", "/how-it-works", "/pilot"], path);
    assert.match(html, /<button[^>]*class="nav-toggle"[^>]*aria-expanded="false"[^>]*aria-controls="site-nav-links"/);
    assert.match(html, /href="#main"[^>]*>Skip to main content/);
    assert.match(html, /<main[^>]*id="main"/);
    assert.match(html, /<a[^>]*nav-cta[^>]*>Hot topics</);
    assert.match(html, /View the source/);
    if (path === "/") {
      // Every section target exists on the home page, in the same order.
      let last = -1;
      for (const href of hrefs.filter((h) => h.startsWith("/#"))) {
        const at = html.search(new RegExp(`id="${href.slice(2)}"`));
        assert.ok(at > last, `${href} missing or out of order`);
        last = at;
      }
    } else {
      // /hot-topics is marked on the header button, other pages on their nav link.
      const scope = path === "/hot-topics" ? html : nav;
      assert.match(scope, new RegExp(`<a(?=[^>]*href="${path}")(?=[^>]*aria-current="page")`));
    }
  }
});

test("gives each route its own canonical link and description", async () => {
  const descriptions = new Set();
  const paths = ["/", "/hot-topics", "/how-it-works", "/pilot", "/privacy", "/terms", "/data-deletion"];
  for (const path of paths) {
    const html = await (await render(path)).text();
    const canonicals = [...html.matchAll(/<link rel="canonical" href="([^"]+)"/g)].map((m) => m[1]);
    assert.deepEqual(canonicals, [`https://signals.koraiq.dev${path}`], path);
    assert.match(html, /<meta name="robots" content="noindex, nofollow"\/>/, path);
    descriptions.add(html.match(/<meta name="description" content="([^"]+)"/)?.[1]);
  }
  assert.equal(descriptions.size, paths.length);
});

test("is discoverable on the canonical host and hidden on any other host", async () => {
  const html = await (await render()).text();
  // The test host is not the canonical one, so it must not be indexed.
  assert.match(html, /<meta name="robots" content="noindex, nofollow"\/>/);
  assert.match(html, /<link rel="canonical" href="https:\/\/signals\.koraiq\.dev\/"\/>/);
  const ld = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)?.[1];
  assert.ok(ld, "JSON-LD present");
  const data = JSON.parse(ld.replaceAll("&quot;", '"'));
  assert.equal(data["@type"], "WebSite");
  assert.equal(data.url, "https://signals.koraiq.dev/");
});

test("public discovery files point at the canonical host", async () => {
  const { readFile } = await import("node:fs/promises");
  const read = (name) => readFile(new URL(`../public/${name}`, import.meta.url), "utf8");
  const robots = await read("robots.txt");
  assert.match(robots, /Sitemap: https:\/\/signals\.koraiq\.dev\/sitemap\.xml/);
  assert.match(robots, /Disallow: \/api\//);
  const sitemap = await (await render("/sitemap.xml")).text();
  for (const path of ["", "hot-topics", "how-it-works", "pilot", "privacy", "terms", "data-deletion"]) {
    assert.ok(sitemap.includes(`<loc>https://signals.koraiq.dev/${path}</loc>`), path);
  }
  const llms = await read("llms.txt");
  assert.match(llms, /^# Social Intelligence/);
  assert.match(llms, /about 55% primary accuracy/);
});

test("the advisor score is labelled illustrative and llms.txt lists every page", async () => {
  const { readFile } = await import("node:fs/promises");
  const advisor = await readFile(new URL("../app/agent-stack-advisor.tsx", import.meta.url), "utf8");
  assert.match(advisor, /illustrative fit score, fixed rule/);
  const llms = await readFile(new URL("../public/llms.txt", import.meta.url), "utf8");
  for (const path of ["hot-topics", "how-it-works", "pilot"]) {
    assert.ok(llms.includes(`https://signals.koraiq.dev/${path}`), path);
  }
});

test("the deploy smoke test looks for text the home page really renders", async () => {
  const { readFile } = await import("node:fs/promises");
  const workflow = await readFile(
    new URL("../.github/workflows/site-deploy-cloudflare.yml", import.meta.url),
    "utf8",
  );
  const marker = workflow.match(/expected="([^"$]+)"/)?.[1];
  assert.ok(marker, "smoke test marker found");
  const html = await (await render()).text();
  assert.ok(html.includes(marker), marker);
});

test("the home page headline names the week the topics cover", async () => {
  const { weekStart, weekEnd } = JSON.parse(
    await readFile(new URL("../app/data/hot-topics.json", import.meta.url), "utf8"),
  );
  const html = await (await render()).text();
  const week = html.match(/<p class="ds-lede">What is hot in AI, <strong>week of ([^<]+)<\/strong>/)?.[1];
  assert.ok(week, "week shown by the headline");
  // Day numbers and the year come from the data, so a new week needs no edit here.
  const day = (date) => Number(date.slice(8));
  assert.match(week, new RegExp(`^${day(weekStart)}\\D.*\\b${day(weekEnd)} \\w+ ${weekEnd.slice(0, 4)}$`));
});

test("content ideas say how they were made", async () => {
  const html = await (await render()).text();
  assert.match(html, /Drafted with AI from this week’s topics, and not tested/);
  assert.doesNotMatch(html, /by hand;/);
});

test("a brief shows its content idea only after a person approved it", async () => {
  const ideas = JSON.parse(await readFile(new URL("../app/data/brief-ideas.json", import.meta.url), "utf8"));
  for (const brief of await readBriefs()) {
    const html = await (await render(`/brief/${brief.week}`)).text();
    const idea = ideas[brief.week];
    if (idea?.approvedOn) {
      assert.match(idea.approvedOn, /^\d{4}-\d{2}-\d{2}$/);
      assert.ok(html.includes(idea.idea), brief.week);
      assert.match(html, /Drafted with AI from that week/);
      for (const { label, url } of idea.sources) {
        assert.ok(textOf(html).includes(label), label);
        assert.match(url, /^https:\/\/www\.youtube\.com\/watch\?v=[\w-]{11}$/);
      }
    } else {
      assert.doesNotMatch(html, /brief-idea-title/, brief.week);
      if (idea) assert.ok(!html.includes(idea.idea), brief.week);
    }
  }
});

// Weekly briefs. Expectations come from the snapshot, so they survive each export.
async function readBriefs() {
  const url = new URL("../app/data/site-snapshot.json", import.meta.url);
  // Briefs ended with the week of 14 December 2026; later weeks in the data are not published.
  const { briefs = [] } = JSON.parse(await readFile(url, "utf8"));
  return briefs.filter((brief) => brief.weekStart <= "2026-12-14");
}

// The approved idea's hook leads a brief when it has one, else the counted headline.
async function briefLead(brief) {
  const ideas = JSON.parse(await readFile(new URL("../app/data/brief-ideas.json", import.meta.url), "utf8"));
  const idea = ideas[brief.week];
  return (idea?.approvedOn && idea.hook) || brief.headline;
}

// React separates adjacent text nodes with comments and escapes some characters.
const textOf = (html) =>
  html.replaceAll("<!-- -->", "").replaceAll("&#x27;", "'").replaceAll("&amp;", "&");

test("the brief index links to every brief and the feed", async () => {
  const briefs = await readBriefs();
  const response = await render("/brief");
  assert.equal(response.status, 200);
  const html = textOf(await response.text());
  assert.match(html, /<h1>Past briefs<\/h1>/);
  assert.match(html, /href="\/brief\/rss\.xml"/);
  assert.match(html, /<link rel="canonical" href="https:\/\/signals\.koraiq\.dev\/brief"/);
  assert.match(html, /<link(?=[^>]*rel="alternate")(?=[^>]*type="application\/rss\+xml")/);
  for (const brief of briefs) {
    assert.ok(html.includes(`href="/brief/${brief.week}"`), brief.week);
    assert.ok(html.includes(await briefLead(brief)), brief.week);
  }
  assert.match(html, /We stopped them after 20 December 2026/);
  assert.ok(briefs.every((brief) => brief.weekStart <= "2026-12-14"));
});

test("each brief page has its headline, topics table and neighbour links", async () => {
  const briefs = await readBriefs();
  for (const [index, brief] of briefs.entries()) {
    const response = await render(`/brief/${brief.week}`);
    assert.equal(response.status, 200, brief.week);
    const html = textOf(await response.text());
    assert.ok(html.includes(brief.headline), brief.week);
    assert.ok(html.includes(`href="https://signals.koraiq.dev/brief/${brief.week}"`), brief.week);
    assert.match(html, /<title>Weekly brief, Week \d+, \d{4} \| Social Intelligence<\/title>/);
    assert.match(html, /<h2 id="brief-topics-title">Topics<\/h2>/);
    assert.ok(html.includes(`<h1>${await briefLead(brief)}</h1>`), brief.week);
    assert.doesNotMatch(html, /Databricks|silver_|n\/a<|<td>not comparable/, brief.week);
    // Columns without data are left out, and the reason is given in the notes.
    for (const [key, name] of [["youtube", "YouTube"], ["x", "X"]]) {
      const channel = brief.channels[key];
      const hasShare = brief.topics.some((topic) => topic[key].share !== null);
      assert.equal(html.includes(`>${name} share</th>`), hasShare, `${brief.week} ${name}`);
      assert.equal(html.includes(`>${name} vs previous week</th>`), hasShare && channel.comparable, `${brief.week} ${name}`);
      if (channel.reason) assert.ok(html.includes(channel.reason), channel.reason);
    }
    const linked = (rel) =>
      html.match(new RegExp(`<a(?=[^>]*rel="${rel}")[^>]*href="([^"]+)"`))?.[1];
    assert.equal(linked("prev"), briefs[index + 1] && `/brief/${briefs[index + 1].week}`, brief.week);
    assert.equal(linked("next"), briefs[index - 1] && `/brief/${briefs[index - 1].week}`, brief.week);
    assert.doesNotMatch(html, /trending|momentum/i);
  }
});

test("unknown and malformed weeks are not found", async () => {
  for (const week of ["1999-w01", "2026-51", "latest", "2026-W51"]) {
    assert.equal((await render(`/brief/${week}`)).status, 404, week);
  }
});

test("the RSS feed has one item per brief", async () => {
  const briefs = await readBriefs();
  const response = await render("/brief/rss.xml");
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("content-type"), "application/rss+xml; charset=utf-8");
  const xml = await response.text();
  assert.match(xml, /^<\?xml version="1\.0" encoding="UTF-8"\?>\n<rss version="2\.0">/);
  assert.match(xml, /<\/channel>\n<\/rss>\n$/);
  assert.equal([...xml.matchAll(/<item>/g)].length, briefs.length);
  for (const brief of briefs) {
    assert.ok(xml.includes(`<guid>https://signals.koraiq.dev/brief/${brief.week}</guid>`), brief.week);
  }
  assert.doesNotMatch(xml, /&(?!amp;|lt;|gt;|quot;|apos;)/);
});

test("the sitemap lists the pages and every brief", async () => {
  const briefs = await readBriefs();
  const response = await render("/sitemap.xml");
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^application\/xml/);
  const xml = await response.text();
  for (const path of ["", "how-it-works", "pilot", "brief"]) {
    assert.ok(xml.includes(`<loc>https://signals.koraiq.dev/${path}</loc>`), path);
  }
  for (const brief of briefs) {
    const entry = `<loc>https://signals.koraiq.dev/brief/${brief.week}</loc><lastmod>${brief.weekEnd}</lastmod>`;
    assert.ok(xml.includes(entry), brief.week);
  }
});

test("each brief page has its own share image, 1200 by 630, in the build", async () => {
  for (const brief of await readBriefs()) {
    const html = await (await render(`/brief/${brief.week}`)).text();
    const path = `/og/brief/${brief.week}.png`;
    for (const tag of ['property="og:image"', 'name="twitter:image"']) {
      assert.ok(html.includes(`<meta ${tag} content="https://signals.koraiq.dev${path}"`), `${brief.week} ${tag}`);
    }
    const png = await readFile(new URL(`../dist/client${path}`, import.meta.url));
    assert.equal(png.toString("latin1", 1, 4), "PNG", brief.week);
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630], brief.week);
  }
});

test("the privacy page says visits are counted", async () => {
  assert.match(await (await render("/privacy")).text(), /Cloudflare Web Analytics to count visits/);
});
