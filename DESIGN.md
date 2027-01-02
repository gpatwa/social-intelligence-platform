# DESIGN.md: Social Intelligence (signals.koraiq.dev)

How the public site should look and read. Coding agents and people building UI here
follow this file. Format follows the DESIGN.md convention (overview, tokens, rules,
components, don'ts); the content is our own and does not copy any company's design.

## Overview

The site is a data product's front page for marketers at AI and developer-tool companies
(the MVP audience; the long-term audience is marketing teams in any industry). It should feel like opening a well-made analytics tool, not reading a
marketing page: numbers first, every number dated and sourced, plain copy. It should also look
like an established software company made it: black, white and gray with color kept for data, large confident headings,
generous space and a complete footer. The brand shows in the hero and the footer; the data stays plain.

Three tests for every section:
1. **Number first.** Can a reader get the main fact in five seconds from a number, chart
   or table, before any paragraph?
2. **Sourced.** Does every figure say when it was measured and where it came from?
3. **Nothing to decode.** Is there any ornament, slogan or label that carries no data? Remove it.
   The one exception is the liquid background (see Components).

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

White and ink over a light peach and lilac background, plus a separate chart palette. No blue. Light theme only for now.

### Surface and text
| Token | Hex | Use |
|---|---|---|
| `--page` | `#FFFFFF` | Page background |
| `--ink` | `#121212` | Footer and primary buttons |
| `--bg` | `#FFFFFF` | Header, cards and charts. Charts always sit on white |
| `--bg-subtle` | `#F7F5F3` | Tinted section, table header, code, hover rows |
| `--border` | `#E5E5E3` | All dividers, card and table borders |
| `--border-strong` | `#C9C9C6` | Input borders, secondary buttons |
| `--text` | `#121212` | Headings and body |
| `--text-muted` | `#5C5C59` | Secondary text, captions, axis labels |
| `--text-faint` | `#7D7D79` | Only for large text or disabled controls (3.9:1) |

### Accent
| Token | Hex | Use |
|---|---|---|
| `--accent` | `#121212` | Links (underlined), focus ring, selected tab |
| `--accent-hover` | `#3D3D3A` | Hover and pressed |
| `--accent-subtle` | `#F2F2F0` | Selected row, idea box, status chip |

Strong color belongs only to a source or a status. Controls, links and the footer are white, gray or ink, so the
charts stand out from the pale background. The owner rejected a blue hero; do not bring one back.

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
idea box is the source color at 4 to 5%. Ink stays for controls, links and "All".

## Typography

### Families
- **Sans:** Schibsted Grotesk (400 to 700). All UI and prose. Share images use it too.
- **Mono:** IBM Plex Mono (400). Only for code, IDs, SQL, file names and timestamps in
  tables. Never for headings, labels or decoration.
- No serif, no italic display type.

### Scale (rem at 16px root)
| Role | Size / line-height | Weight |
|---|---|---|
| Display (hero only, one per page) | 2.25 to 4, fluid / 1.04 | 600 |
| H2 section | 1.625 to 2.25, fluid / 1.12 | 600 |
| H3 card/table title | 1.0625 / 1.35 | 600 |
| Body | 1.0 / 1.6 | 400 |
| Small (captions, sources, table cells) | 0.875 / 1.5 | 400 |
| KPI number | 2.25 / 1.1 | 600, tabular |
| Minimum anywhere | 0.8125 (13px) | |

### Principles
- Numbers in tables use `font-variant-numeric: tabular-nums` and are right-aligned. Figures with a thousands
  comma do not: this face gives the comma a full digit width, which splits "3,031".
- Letter-spacing stays at 0 except display (−0.035em) and H2 (−0.025em). No all-caps labels with wide tracking.
- Line length for prose: 68ch max.

## Layout

- Container: 1200px max, 24px side padding (16px under 640px).
- Grid: 12 columns, 24px gutter. KPI strips use 4 equal columns (2 on tablet, 1 on mobile).
- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48, 64, 96. Sections have 88px above and below (56px mobile).
- Sections are separated by a 1px `--border` rule. Full-width color is kept for three places: the liquid background,
  one tinted section on the home page, and the ink footer.
- On `/how-it-works` and for the method on `/hot-topics`, the heading sits on the left and the content beside it
  (`.ds-section-split`), stacked below 1000px.
- Order on the home page: hero with a tab for each source, the top three topics as a chart and the picked
  topic beside them; then three content ideas, then how a topic makes the list. `/hot-topics` has the bigger picture: every topic against
  every source, then the whole GitHub list. Old briefs are an archive at `/brief`. Method, pipeline status,
  architecture and roadmap live on `/how-it-works`; weekly numbers live on the brief pages.

## Elevation and shape

- Depth comes from 1px borders. Shadows only on menus and on the one panel that hangs over the
  liquid background (`--lift`).
- Radius: 14px for the hero panel; 8px for buttons; 6px for cards and inputs; 4px for chips; 0 for tables inside a card.
- No gradients, glows, blurs, noise textures, glass effects or background illustrations, other than the liquid
  background and the sticky header, which is translucent over it.

## Components

### Liquid background (`public/liquid.webp`)
Soft, flowing folds in cream, peach and lilac behind the top of every page (1100px on `/` and `/hot-topics`, 620px elsewhere), fading to white, and behind the
one tinted home page section. It shows no data. It drifts slowly and stays still for people who ask for reduced motion.
Keep it pale: muted text on its darkest point must stay at 4.5:1 or better. Do not add a second pattern or put it
behind a chart; charts sit on white.

### Hero (`.ds-hero-band`)
Headline and one line on the left, straight on the liquid background. The main chart sits below in a raised white panel.

### Footer
Ink, full width: brand and one sentence, then Topics, About and Legal links, then the source link.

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
- **Top three:** tabs by source, one bar per topic with its value at the end. "All" uses three
  upright bars, one per source like the logo, each measured against its own source's largest count.
- **Topic map:** a row per topic, a column per source. The count comes first, then the change from the week
  before (+27, −3), then a bar compared within its column. Rows are `<details>`, so they open without scripts.
- Every value is printed, never only on hover. Color names the source, together with its label.

### Data table
Bordered card, `--bg-subtle` header row, 44px rows, 1px row dividers, numbers right-aligned
and tabular, first column left-aligned and linked when there is a source. Horizontal scroll
on small screens, first column sticky. Caption above the table says what and when.

### Source line
Every figure group ends with: source, date and, off the home page, the table or method. Small, muted, one line.

### Buttons and links
- Primary: `--ink` fill, white text, 44px tall, 8px radius.
- Secondary: white fill, `--border-strong` border, `--text` label.
- At most one primary button per section. Links are `--accent` with a light underline that darkens on hover.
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
- Respect `prefers-reduced-motion`; the liquid background is the only decorative motion.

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
- Fonts load with `next/font/google` (`Schibsted_Grotesk`, `IBM_Plex_Mono`).
- Component libraries, if used: shadcn/ui (MIT) for primitives and Tremor (Apache-2.0)
  for charts, copied into the repo and restyled to these tokens.
