// Draws one 1200x630 share image per weekly brief into public/og/brief/<week>.png.
// Runs before every build (see package.json), from the same data the pages use, so the
// images always match the pages. The output is not committed.
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createElement as h } from "react";
import { ImageResponse } from "next/dist/compiled/@vercel/og/index.node.js";
import { runnerImport } from "vite";

const root = new URL("../", import.meta.url);
const outDir = new URL("public/og/brief/", root);
const { module: data } = await runnerImport(fileURLToPath(new URL("app/data/briefs.ts", root)), {
  configFile: false,
  logLevel: "error",
});

// DESIGN.md tokens.
const color = {
  text: "#14181F",
  muted: "#5A6370",
  border: "#E2E5EA",
  track: "#F6F7F9",
  accent: "#1D4ED8",
  quiet: "#C9CED6",
};
const font = (weight) =>
  readFile(
    new URL(`node_modules/@fontsource/ibm-plex-sans/files/ibm-plex-sans-latin-${weight}-normal.woff`, root),
  );
const fonts = [
  { name: "IBM Plex Sans", data: await font(400), weight: 400, style: "normal" },
  { name: "IBM Plex Sans", data: await font(600), weight: 600, style: "normal" },
];

const box = (style, ...children) => h("div", { style: { display: "flex", ...style } }, ...children);

function logo() {
  const bar = (height) => box({ width: 9, height, backgroundColor: color.text });
  return box({ alignItems: "flex-end", gap: 4 }, bar(14), bar(22), bar(30));
}

function card(brief) {
  const { channel, unit, rows } = data.briefCard(brief);
  const max = Math.max(...rows.map((row) => row.share), 1);
  return box(
    {
      width: "100%",
      height: "100%",
      flexDirection: "column",
      justifyContent: "space-between",
      backgroundColor: "#FFFFFF",
      color: color.text,
      fontFamily: "IBM Plex Sans",
      padding: "52px 64px 44px",
    },
    box(
      { flexDirection: "column" },
      box(
        { fontSize: 28, color: color.muted },
        `Weekly brief: ${data.formatWeekRange(brief.weekStart, brief.weekEnd)}`,
      ),
      box({ marginTop: 14, fontSize: 54, fontWeight: 600, lineHeight: 1.15 }, brief.headline),
    ),
    box(
      { flexDirection: "column", gap: 16 },
      ...rows.map((row) =>
        box(
          { alignItems: "center", fontSize: 28 },
          box({ width: 350, fontWeight: row.highlight ? 600 : 400 }, row.name),
          box(
            { flex: 1, height: 26, backgroundColor: color.track },
            box({
              width: `${(row.share / max) * 100}%`,
              height: 26,
              backgroundColor: row.highlight ? color.accent : color.quiet,
            }),
          ),
          box({ width: 120, justifyContent: "flex-end", fontWeight: 600 }, `${row.share.toFixed(1)}%`),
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

await rm(outDir, { recursive: true, force: true });
await mkdir(outDir, { recursive: true });
for (const brief of data.briefs) {
  const image = new ImageResponse(card(brief), { width: 1200, height: 630, fonts });
  await writeFile(new URL(`${brief.week}.png`, outDir), Buffer.from(await image.arrayBuffer()));
}
console.log(`brief share cards: ${data.briefs.length} written`);
