import { briefPath, briefs, siteOrigin } from "../data/briefs";
import { hotTopicsPath, hotTopicsWeekEnd } from "../data/hot-topics";

const staticPaths = ["/", "/how-it-works", "/pilot", "/privacy", "/terms", "/data-deletion", "/brief"];

export function GET() {
  const urls = [
    ...staticPaths.map((path) => `  <url><loc>${siteOrigin}${path}</loc></url>`),
    `  <url><loc>${siteOrigin}${hotTopicsPath}</loc><lastmod>${hotTopicsWeekEnd}</lastmod></url>`,
    ...briefs.map(
      (brief) => `  <url><loc>${siteOrigin}${briefPath(brief.week)}</loc><lastmod>${brief.weekEnd}</lastmod></url>`,
    ),
  ];
  const xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...urls,
    "</urlset>",
    "",
  ].join("\n");
  return new Response(xml, { headers: { "Content-Type": "application/xml; charset=utf-8" } });
}
