// Draws 1200x630 share images: one per archived brief in public/og/brief/<week>.png,
// public/og/hot-topics.png for the home and hot topics pages, and public/og/site.png for the rest.
// Runs before every build (see package.json), from the same data the pages use, so the
// images always match the pages. The output is not committed.
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createElement as h } from "react";
import sharp from "sharp";
import { ImageResponse } from "next/dist/compiled/@vercel/og/index.node.js";
import { runnerImport } from "vite";

const root = new URL("../", import.meta.url);
const outDir = new URL("public/og/brief/", root);
const load = async (path) =>
  (await runnerImport(fileURLToPath(new URL(path, root)), { configFile: false, logLevel: "error" })).module;
const data = await load("app/data/briefs.ts");
const hot = await load("app/data/hot-topics.ts");

// DESIGN.md tokens.
const color = {
  text: "#121212",
  muted: "#5C5C59",
  border: "#E5E5E3",
  track: "#F2F2F0",
  accent: "#121212",
  quiet: "#C9C9C6",
};
const font = (weight) =>
  readFile(
    new URL(`node_modules/@fontsource/schibsted-grotesk/files/schibsted-grotesk-latin-${weight}-normal.woff`, root),
  );
const fonts = [
  { name: "Schibsted Grotesk", data: await font(400), weight: 400, style: "normal" },
  { name: "Schibsted Grotesk", data: await font(600), weight: 600, style: "normal" },
];

const box = (style, ...children) => h("div", { style: { display: "flex", ...style } }, ...children);

function logo() {
  const bar = (height) => box({ width: 9, height, backgroundColor: color.text });
  return box({ alignItems: "flex-end", gap: 4 }, bar(14), bar(22), bar(30));
}

function card(brief) {
  const { channel, unit, rows } = data.briefCard(brief);
  return box(
    {
      width: "100%",
      height: "100%",
      flexDirection: "column",
      justifyContent: "space-between",
      backgroundColor: "#FFFFFF",
      color: color.text,
      fontFamily: "Schibsted Grotesk",
      padding: "52px 64px 44px",
    },
    box(
      { flexDirection: "column" },
      box(
        { fontSize: 28, color: color.muted },
        `Weekly brief: ${data.formatWeekRange(brief.weekStart, brief.weekEnd)}`,
      ),
      box({ marginTop: 14, fontSize: 56, fontWeight: 600, lineHeight: 1.1, letterSpacing: -2 }, data.briefTitle(brief)),
    ),
    box(
      { flexDirection: "column", gap: 16 },
      ...rows.map((row) =>
        box(
          { alignItems: "center", fontSize: 28 },
          box({ width: 384, fontWeight: row.highlight ? 600 : 400 }, row.name),
          box(
            { flex: 1, height: 26, backgroundColor: color.track },
            box({
              width: `${row.share}%`,
              height: 26,
              backgroundColor: row.highlight ? color.accent : color.quiet,
            }),
          ),
          box({ width: 120, justifyContent: "flex-end", fontWeight: 600 }, `${Math.round(row.share)}%`),
        ),
      ),
    ),
    box(
      {
        alignItems: "center",
        justifyContent: "space-between",
        borderTop: `2px solid ${color.border}`,
        paddingTop: 22,
        fontSize: 24,
        color: color.muted,
      },
      box(
        { alignItems: "center", gap: 14, color: color.text, fontWeight: 600 },
        logo(),
        "signals.koraiq.dev",
      ),
      `Share of ${brief.channels[channel].total} ${unit}. Keyword rules, about 55% accurate.`,
    ),
  );
}

function hotCard() {
  return box(
    {
      width: "100%",
      height: "100%",
      flexDirection: "column",
      justifyContent: "space-between",
      backgroundColor: "#FFFFFF",
      color: color.text,
      fontFamily: "Schibsted Grotesk",
      padding: "52px 64px 44px",
    },
    box(
      { flexDirection: "column" },
      box({ fontSize: 28, color: color.muted }, hot.hotTopicsWeek),
      box({ marginTop: 10, fontSize: 56, fontWeight: 600, lineHeight: 1.1, letterSpacing: -2 }, "Hot topics in AI"),
    ),
    box(
      { flexDirection: "column", gap: 14 },
      ...hot.hotTopics.slice(0, 5).map((topic, index) =>
        box(
          { fontSize: 32, fontWeight: index === 0 ? 600 : 400 },
          box({ width: 52 }, `${index + 1}`),
          topic.name,
        ),
      ),
    ),
    box(
      {
        alignItems: "center",
        justifyContent: "space-between",
        borderTop: `2px solid ${color.border}`,
        paddingTop: 22,
        fontSize: 24,
        color: color.muted,
      },
      box({ alignItems: "center", gap: 14, color: color.text, fontWeight: 600 }, logo(), "signals.koraiq.dev"),
      "From Hacker News, GitHub and YouTube",
    ),
  );
}

// The card renderer cannot read WebP.
const liquid = await sharp(fileURLToPath(new URL("public/liquid.webp", root)))
  .resize(1200, 630, { fit: "cover", position: "top" })
  .png()
  .toBuffer();

function siteCard() {
  return box(
    {
      width: "100%",
      height: "100%",
      flexDirection: "column",
      justifyContent: "space-between",
      backgroundColor: "#FFFFFF",
      color: color.text,
      fontFamily: "Schibsted Grotesk",
      padding: "60px 64px",
    },
    h("img", {
      src: `data:image/png;base64,${liquid.toString("base64")}`,
      width: 1200,
      height: 630,
      style: { position: "absolute", left: 0, top: 0 },
    }),
    box({ alignItems: "center", gap: 14, fontSize: 30, fontWeight: 600 }, logo(), "Social Intelligence"),
    box(
      { flexDirection: "column", gap: 24 },
      box(
        { width: 860, fontSize: 84, fontWeight: 600, lineHeight: 1.04, letterSpacing: -3.5 },
        "Know what AI builders are talking about before you write",
      ),
      box({ fontSize: 28, color: color.muted }, "signals.koraiq.dev"),
    ),
  );
}

await rm(outDir, { recursive: true, force: true });
await mkdir(outDir, { recursive: true });
for (const brief of data.briefs) {
  const image = new ImageResponse(card(brief), { width: 1200, height: 630, fonts });
  await writeFile(new URL(`${brief.week}.png`, outDir), Buffer.from(await image.arrayBuffer()));
}
const hotImage = new ImageResponse(hotCard(), { width: 1200, height: 630, fonts });
await writeFile(new URL("public/og/hot-topics.png", root), Buffer.from(await hotImage.arrayBuffer()));
const siteImage = new ImageResponse(siteCard(), { width: 1200, height: 630, fonts });
await writeFile(new URL("public/og/site.png", root), Buffer.from(await siteImage.arrayBuffer()));
console.log(`brief share cards: ${data.briefs.length} written`);
