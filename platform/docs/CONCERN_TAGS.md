# Concern tags (layer 2): design draft

**Status: design only.** Nothing here is built, deployed or measured. No labels, rules
or gold sets change with this document. It follows the redesign recommended in
`PILOT_TOPICS.md` after the second labelling round (keyword rules ~55%, embedding
classifier 45% on a sealed test).

## Why

Layer 1 (technology entities) answers "which tools are people talking about". Layer 3
(content type) answers "what kind of post is it". Neither answers "what problem is the
post about": security, measurement, tool integration, cost, production failure, design.
Keyword rules plateau near 55% on that question, and many posts honestly touch two
concerns. So layer 2 is a **multi-label concern tag with a confidence**, made by a model
and checked by people, not a single rule-matched primary topic.

## Principle

Label by the concern, not the vehicle (from the accepted rubric v2): the framework,
vendor or protocol a post uses to show a problem does not decide the label. The exact
tag list and tie-breaks come from rubric v2 once the owner's human review is done and v2
is recorded in `PILOT_TOPICS.md`. This document does not fix them.

## Output (one row per post and tag)

| Column | Meaning |
|---|---|
| `tenant_id`, `platform`, `post_id` | Same key as `silver_post_topics`. |
| `concern` | A tag from the rubric's list; never free text. |
| `confidence` | `high`, `medium` or `low`, from the model's own rating. Not a probability. |
| `is_primary` | At most one `true` per post. |
| `tagger_id`, `tagger_version`, `rubric_version` | Which model and rubric made the row. |
| `label_source` | Always `model`. Same rule as `reviewed_pilot_topic`: never defaulted. |

A post with no concern gets one row with `concern = 'other'`. Tags never store titles,
authors or URLs; they use post ids only.

## Tagging method

- **Input:** the first 300 normalized characters of `content_text`, as layers 1 and 3
  use, plus the entity and content-type labels already assigned. Nothing else about the
  author or account.
- **Output format:** strict JSON, validated against the tag list. A row that fails
  validation is dropped and counted, never repaired.
- **Panel:** at least two different model families at temperature 0. The earlier
  experiment used an Opus-class model plus local llama3 and qwen3. A model does not
  validate its own labels.
- **Run size:** offline batch, outside the twice-weekly ingestion job. The pilot is small (about
  1,100 posts), so one pass costs little. Spend is capped per run and recorded.
- **Idempotent:** rerunning with the same `tagger_version` and `rubric_version` replaces
  rows for that pair, and never edits earlier versions.

## Disagreement is triage, not noise

When the panel disagrees on the primary tag, or any tag is `low`, the post goes to a
human review queue. From the 60-post review: three-way splits are the hardest group and
the most useful to review; posts where all models agree are the candidates to accept
without review, if the owner's human labels agree with them at about 90% or more (13
unanimous posts is a small sample, so that would be an indication, not proof).

## Validation (before anything is displayed)

1. **Human anchor:** the owner's blind review of 60 posts (labels under v1). Score each
   model and the panel majority against it, by agreement group.
2. **Fresh audit:** after v2 is applied, a new random sample of 100+ posts, labelled by a
   person before seeing model output.
3. **Gate:** reuse the pilot rule. A concern is shown or ranked only with at least 40
   human-labelled examples and a Wilson lower bound on precision of at least 0.70.
   Until then it is reported as "model-tagged, not validated".
4. **Selection bias:** our own search queries shape what lands (for example "LangGraph
   production" in the YouTube query). Counts describe the collected sample, not the
   market. Any chart must say so.

## What it does not do

- No ranking, score or recommendation uses concern tags until the gate is met.
- No claim that a concern explains adoption; `gold_entity_adoption` already carries no
  correlation column and this keeps it that way.
- No new personal data and no identity resolution.

## Proposed slices (each its own PR)

1. Record rubric v2 in `PILOT_TOPICS.md` (after the owner's review).
2. `concern_tags.py` reference implementation: tag list, JSON validation, one-primary
   rule, tests with a fake model client.
3. `control_concern_tags` seed and `silver_post_concerns` table, loaded from a reviewed
   file rather than called from the notebook (notebooks cannot import the package).
4. Offline tagger CLI with a spend cap and a panel runner; output is a file for review.
5. Human review queue from disagreements, then a gold table of human-reviewed concerns.
6. Gold counts per concern and week, gated as above.

## Open questions for the owner

- The final tag list (rubric v2 widens `mcp` to "MCP and tools" and defers `cost`).
- Which models form the panel, and the per-run spend cap.
- Whether tags may be shown on the landing page as "model-tagged" before the gate is
  met, or stay internal until it is.

## Not verified

No tagger has been run for this design. The 90% acceptance idea has no data behind it
yet, because the owner's human review has not come back.
