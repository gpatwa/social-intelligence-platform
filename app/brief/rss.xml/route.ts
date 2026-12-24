import { briefPath, briefTitle, briefs, siteOrigin, weekLabel } from "../../data/briefs";

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

/** The Monday after the week's Sunday, 00:00 UTC. */
function publishedAt(weekEnd: string): string {
  return new Date(Date.parse(`${weekEnd}T00:00:00Z`) + 86_400_000).toUTCString();
}

export function GET() {
  const items = briefs.map((brief) => {
    const link = escapeXml(`${siteOrigin}${briefPath(brief.week)}`);
    return [
      "    <item>",
      `      <title>${escapeXml(`${weekLabel(brief.week)}: ${briefTitle(brief)}`)}</title>`,
      `      <link>${link}</link>`,
      `      <guid>${link}</guid>`,
      `      <pubDate>${publishedAt(brief.weekEnd)}</pubDate>`,
      `      <description>${escapeXml(briefTitle(brief))}</description>`,
      "    </item>",
    ].join("\n");
  });
  const xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<rss version="2.0">',
    "  <channel>",
    "    <title>Social Intelligence weekly brief</title>",
    `    <link>${siteOrigin}/brief</link>`,
    "    <description>Weekly topics, tool mentions and GitHub releases for marketers at AI and developer-tool companies.</description>",
    "    <language>en</language>",
    ...items,
    "  </channel>",
    "</rss>",
    "",
  ].join("\n");
  return new Response(xml, {
    headers: { "Content-Type": "application/rss+xml; charset=utf-8" },
  });
}
