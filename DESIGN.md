# DESIGN.md: Social Intelligence (signals.koraiq.dev)

How the public site should look and read. Coding agents and people building UI here
follow this file. Format follows the DESIGN.md convention (overview, tokens, rules,
components, don'ts); the content is our own and does not copy any company's design.

## Overview

The site is a data product's front page for marketers at AI and developer-tool companies
(the MVP audience; the long-term audience is marketing teams in any industry). It should feel like opening a well-made analytics tool, not reading a
marketing page: numbers first, every number dated and sourced, plain type, quiet color,
and nothing decorative that a reader has to look past.

Three tests for every section:
1. **Number first.** Can a reader get the main fact in five seconds from a number, chart
   or table, before any paragraph?
2. **Sourced.** Does every figure say when it was measured and where it came from?
3. **Nothing to decode.** Is there any ornament, slogan or label that carries no data? Remove it.

## Voice and copy

- Headings are plain statements in sentence case that say what the section shows:
  "Topics in the last 30 days", not "Which topics to listen to first."
- No taglines, no two-part slogans ("Find the signal. Shape what's next."), no rhetorical
  questions, no em-dash flourishes.
- Section intro: at most two sentences. If it needs more, it belongs on a docs page.
- Round shares to whole percent. Say "up" or "down" only when the exporter calls it (larger than
  chance); otherwise "no clear change". Lead a brief with the approved hook when it has one.
- Link text says what opens: "Argues for approving everything first ↗", not "Example 1".
- Name things concretely: "264 YouTube videos", not "hundreds of signals".
- State the accuracy limit once per page, next to the first figures, in plain words, and link to
  "Where the numbers come from" on `/how-it-works`. Do not repeat it in every section.
- No internal names (tables, pipelines, quality gates) on the home page. They belong on `/how-it-works`.
- No emojis. No exclamation marks. No "AI-powered", "unlock", "supercharge", "seamless".

## Colors

One neutral scale, one accent, a separate chart palette. Light theme only for now.

### Surface and text
| Token | Hex | Use |
|---|---|---|
| `--page` | `#EAEFF8` | Page background |
| `--band` | `#101D42` | Full-width band behind the main chart on `/` and `/hot-topics`; text on it is white or `#C9D4EE` |
| `--bg` | `#FFFFFF` | Header, cards and charts. Charts always sit on white |
| `--bg-subtle` | `#F6F7F9` | Table header, code, hover rows, KPI strip |
| `--border` | `#E2E5EA` | All dividers, card and table borders |
| `--border-strong` | `#C9CED6` | Input borders, focused-row rule |
| `--text` | `#14181F` | Headings and body |
| `--text-muted` | `#5A6370` | Secondary text, captions, axis labels (6.1:1 on white) |
| `--text-faint` | `#7A828E` | Only for large text or disabled controls (3.9:1) |

### Accent
| Token | Hex | Use |
|---|---|---|
| `--accent` | `#1D4ED8` | Links, primary button, focus ring, the one highlighted series |
| `--accent-hover` | `#1E40AF` | Hover and pressed |
| `--accent-subtle` | `#EEF2FF` | Selected tab, highlighted table row |

The accent marks things you can act on or the one series a chart is about. It is never
used for decoration, section backgrounds or large headline text.

### Semantic (status only)
| Token | Hex | Use |
|---|---|---|
| `--ok` | `#15803D` | Healthy, passed |
| `--warn` | `#B45309` | Stale, partial |
| `--bad` | `#B91C1C` | Failed |

Status always pairs color with a word ("Healthy", "Stale"); color is never the only signal.

### Chart palette
**One color per source, everywhere on the site**, so a reader learns it once:

| Source | Token | Hex |
|---|---|---|
| Hacker News | `--chart-hn` | `#EA7A0C` orange |
| GitHub | `--chart-github` | `#7C3AED` violet |
| YouTube | `--chart-youtube` | `#DC2626` red |
| X (not shown yet) | `--chart-x` | `#0891B2` cyan |

The four stay apart for color-blind readers. Orange is under 3:1 on white, so it always has a printed value
beside it, and none of the four is used for text. The week before is the same color at 35%. A picked row or
idea box is the source color at 7%. Blue stays for controls, links and "All".

## Typography

### Families
- **Sans:** IBM Plex Sans (400, 500, 600). All UI and prose.
- **Mono:** IBM Plex Mono (400). Only for code, IDs, SQL, file names and timestamps in
  tables. Never for headings, labels or decoration.
- No serif, no italic display type.

### Scale (rem at 16px root)
| Role | Size / line-height | Weight |
|---|---|---|
| Display (hero only, one per page) | 2.5 / 1.15 (2rem on mobile) | 600 |
| H2 section | 1.5 / 1.25 | 600 |
| H3 card/table title | 1.0625 / 1.35 | 600 |
| Body | 1.0 / 1.6 | 400 |
| Small (captions, sources, table cells) | 0.875 / 1.5 | 400 |
| KPI number | 2.25 / 1.1 | 600, tabular |
| Minimum anywhere | 0.8125 (13px) | |

### Principles
- All numbers use `font-variant-numeric: tabular-nums` and are right-aligned in tables.
- Letter-spacing stays at 0 except display (−0.01em). No all-caps labels with wide tracking.
- Line length for prose: 68ch max.

## Layout

- Container: 1160px max, 24px side padding (16px under 640px).
- Grid: 12 columns, 24px gutter. KPI strips use 4 equal columns (2 on tablet, 1 on mobile).
- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48, 64, 96. Sections are 64px apart (48px mobile).
- Sections are separated by a 1px `--border` rule, not by alternating background bands. The one exception is the navy band behind the main chart.
- Order on the home page: hero with a tab for each source, the top three topics as a chart and the picked
  topic beside them; then three content ideas. `/hot-topics` has the bigger picture: every topic against
  every source, then the whole GitHub list. Old briefs are an archive at `/brief`. Method, pipeline status,
  architecture and roadmap live on `/how-it-works`; weekly numbers live on the brief pages.

## Elevation and shape

- Depth comes from 1px borders. Shadows only on floating layers (menus, popovers):
  `0 4px 16px rgba(20,24,31,0.08)`.
- Radius: 6px for cards, inputs, buttons; 4px for chips; 0 for tables inside a card.
- No gradients, glows, blurs, noise textures, glass effects or background illustrations.

## Components

### KPI tile
Number (KPI size), one-line label under it, then a small muted source line with date
("Databricks, 30 days to 11 Dec 2026"). Optional delta in `--ok`/`--bad` with a sign and
the comparison period. No icons. Tiles sit in a single bordered strip divided by 1px rules.

### Bar list (topics, mentions)
Horizontal bars, label left, value right (tabular), bar fills 0 to max of the visible set.
Two channels shown as two thin bars per row (red YouTube, cyan X) with a legend once
above the list. Sorted by value; the sort is stated in the caption.

### Topic charts (`app/topic-charts.tsx`)
Show, then tell: a chart first, one sentence and one idea after a tap. At most three rows on the home page.
- **Top three:** tabs by source, one bar per topic with its value at the end. "All" uses circles,
  because counts from different sources must not share one bar scale.
- **Topic map:** a row per topic, a column per source. Circle area is the count, compared within a column.
  An arrow beside the count says more or fewer than the week before. Rows are `<details>`, so they open without scripts.
- Every value is printed, never only on hover. Color names the source, together with its label.

### Data table
Bordered card, `--bg-subtle` header row, 44px rows, 1px row dividers, numbers right-aligned
and tabular, first column left-aligned and linked when there is a source. Horizontal scroll
on small screens, first column sticky. Caption above the table says what and when.

### Source line
Every figure group ends with: source, date and, off the home page, the table or method. Small, muted, one line.

### Buttons and links
- Primary: `--accent` fill, white text, 40px tall (44px touch target with padding), 6px radius.
- Secondary: white fill, `--border-strong` border, `--text` label.
- At most one primary button per section. Links are `--accent`, underline on hover.
- External links end with "↗" only when they leave the site.

### Status strip
One row: overall state word with semantic color dot, last successful run time, then each
collector as "YouTube · 2 h ago". Details expand below; they are not shown by default.

### Navigation
Sticky top bar, white with a bottom border, logo left, 4 to 6 section links, one primary
action right. Mobile: menu button with 44px target.

## Accessibility

- Text contrast 4.5:1 minimum (3:1 for text 24px and up). Check every new color pair.
- Focus ring: 2px `--accent` outline with 2px offset on every interactive element.
- Touch targets 44px minimum. Skip link to main content.
- Charts have a text equivalent (a caption with the top values, or the table beside them).
- Respect `prefers-reduced-motion`; there is no decorative motion anyway.

## Don'ts (the patterns that make a page look generated)

- Serif or italic accent words inside headlines.
- Small uppercase monospace "eyebrow" labels above headings.
- Cream or beige page backgrounds with a coral, orange or purple brand accent.
- Gradient text, glowing borders, blurred blobs, grid or dot backgrounds, animated counters.
- Three-card feature rows with an icon, a bold phrase and a vague sentence.
- "Trusted by" logo rows, testimonials or numbers that are not from our own data.
- Big rounded cards with large drop shadows.
- Paragraphs that restate the heading.
- Any figure without a date and a source.

## Implementation notes

- Stack: React (Next.js API via vinext), Tailwind CSS v4 is installed. Tokens above live
  as CSS custom properties in `app/globals.css` (`:root`) and can be exposed to Tailwind
  via `@theme`.
- Fonts load with `next/font/google` (`IBM_Plex_Sans`, `IBM_Plex_Mono`).
- Component libraries, if used: shadcn/ui (MIT) for primitives and Tremor (Apache-2.0)
  for charts, copied into the repo and restyled to these tokens.
