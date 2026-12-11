# Databricks notebook source
"""Initialize logical control-plane metadata and shared data-plane storage."""

import re


dbutils.widgets.text("catalog", "dev")
dbutils.widgets.text("schema", "social_intelligence_dev")
dbutils.widgets.text("tenant_id", "demo")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
tenant_id = dbutils.widgets.get("tenant_id")

for identifier in (catalog, schema):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
        raise ValueError(f"Unsafe Unity Catalog identifier: {identifier!r}")
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", tenant_id):
    raise ValueError(f"Unsafe tenant identifier: {tenant_id!r}")

ns = f"`{catalog}`.`{schema}`"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {ns}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {ns}.`raw_social`")
for directory in ("events", "checkpoints", "operations"):
    dbutils.fs.mkdirs(
        f"/Volumes/{catalog}/{schema}/raw_social/{directory}"
    )

# These tables are the logical control plane. They describe desired collection
# behavior; connector workers consume them but social payloads never flow here.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_source_registry` (
      tenant_id STRING NOT NULL,
      source_id STRING NOT NULL,
      platform STRING NOT NULL,
      connector_type STRING NOT NULL,
      collection_mode STRING NOT NULL,
      enabled BOOLEAN NOT NULL,
      event_schema_version STRING NOT NULL,
      poll_interval_seconds INT,
      secret_scope STRING,
      secret_key STRING,
      owner STRING NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Desired-state registry for social connectors; contains secret references, never credentials'
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_source_registry` AS target
    USING (
      SELECT * FROM VALUES
        ('{tenant_id}', 'demo-youtube', 'youtube', 'demo_generator', 'batch', true, '1.0', 300, NULL, NULL, 'data-platform', CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'demo-reddit', 'reddit', 'demo_generator', 'batch', true, '1.0', 300, NULL, NULL, 'data-platform', CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'demo-tiktok', 'tiktok', 'demo_generator', 'batch', true, '1.0', 300, NULL, NULL, 'data-platform', CURRENT_TIMESTAMP()),
        -- GitHub watchlist collector (GitHub Actions, daily). Bronze only accepts events from
        -- registered, enabled sources, so without this row every GitHub event was dropped and
        -- silver_repo_activity / gold_repo_adoption stayed empty. Its token is the workflow's
        -- built-in GITHUB_TOKEN, so there is no Databricks secret reference.
        ('{tenant_id}', 'github-rest-api', 'github', 'github_rest_api', 'polling', true, '1.0', 86400, NULL, NULL, 'data-platform', CURRENT_TIMESTAMP())
      AS source(tenant_id, source_id, platform, connector_type, collection_mode, enabled,
                event_schema_version, poll_interval_seconds, secret_scope, secret_key, owner, updated_at)
    ) AS incoming
    ON target.tenant_id = incoming.tenant_id AND target.source_id = incoming.source_id
    WHEN MATCHED THEN UPDATE SET
      platform = incoming.platform,
      connector_type = incoming.connector_type,
      collection_mode = incoming.collection_mode,
      enabled = incoming.enabled,
      event_schema_version = incoming.event_schema_version,
      poll_interval_seconds = incoming.poll_interval_seconds,
      owner = incoming.owner,
      updated_at = incoming.updated_at
    WHEN NOT MATCHED THEN INSERT *
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_collection_rules` (
      tenant_id STRING NOT NULL,
      rule_id STRING NOT NULL,
      source_id STRING NOT NULL,
      rule_type STRING NOT NULL,
      expression STRING NOT NULL,
      enabled BOOLEAN NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Versionable collection intent consumed by streaming and polling connectors'
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_collection_rules` AS target
    USING (
      SELECT * FROM VALUES
        ('{tenant_id}', 'track-product', 'demo-youtube', 'keyword', 'Acme', true, CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'track-challenges', 'demo-tiktok', 'hashtag', '*Challenge', true, CURRENT_TIMESTAMP())
      AS rule(tenant_id, rule_id, source_id, rule_type, expression, enabled, updated_at)
    ) AS incoming
    ON target.tenant_id = incoming.tenant_id AND target.rule_id = incoming.rule_id
    WHEN MATCHED THEN UPDATE SET
      source_id = incoming.source_id,
      rule_type = incoming.rule_type,
      expression = incoming.expression,
      enabled = incoming.enabled,
      updated_at = incoming.updated_at
    WHEN NOT MATCHED THEN INSERT *
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_event_contracts` (
      schema_version STRING NOT NULL,
      event_type STRING NOT NULL,
      compatibility_mode STRING NOT NULL,
      payload_policy STRING NOT NULL,
      active BOOLEAN NOT NULL,
      registered_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Accepted event-envelope contracts and compatibility policy'
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_event_contracts` AS target
    USING (
      SELECT * FROM VALUES
        ('1.0', 'social.post.observed', 'BACKWARD', 'SOURCE_SHAPED_JSON', true, CURRENT_TIMESTAMP()),
        ('1.0', 'social.post.updated', 'BACKWARD', 'SOURCE_SHAPED_JSON', true, CURRENT_TIMESTAMP()),
        ('1.0', 'social.post.deleted', 'BACKWARD', 'SOURCE_SHAPED_JSON', true, CURRENT_TIMESTAMP()),
        ('1.0', 'social.engagement.observed', 'BACKWARD', 'SOURCE_SHAPED_JSON', true, CURRENT_TIMESTAMP()),
        ('1.0', 'social.trend.observed', 'BACKWARD', 'SOURCE_SHAPED_JSON', true, CURRENT_TIMESTAMP())
      AS contract(schema_version, event_type, compatibility_mode, payload_policy, active, registered_at)
    ) AS incoming
    ON target.schema_version = incoming.schema_version AND target.event_type = incoming.event_type
    WHEN MATCHED THEN UPDATE SET
      compatibility_mode = incoming.compatibility_mode,
      payload_policy = incoming.payload_policy,
      active = incoming.active
    WHEN NOT MATCHED THEN INSERT *
    """
)

# Product and decision records form the commercial control plane. Product maps
# can be maintained by an API or catalog sync; lifecycle tables are append-safe
# and are never replaced by the scheduled analytics rebuild.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_product_catalog` (
      tenant_id STRING NOT NULL,
      product_id STRING NOT NULL,
      product_name STRING NOT NULL,
      category STRING,
      gross_margin_rate DOUBLE,
      active BOOLEAN NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Tenant product catalog used to translate social signals into commercial opportunities'
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_product_catalog` AS target
    USING (
      SELECT * FROM VALUES
        ('{tenant_id}', 'acme-core', 'Acme Core', 'consumer-electronics', 0.60, true, CURRENT_TIMESTAMP())
      AS product(tenant_id, product_id, product_name, category, gross_margin_rate, active, updated_at)
    ) AS incoming
    ON target.tenant_id = incoming.tenant_id AND target.product_id = incoming.product_id
    WHEN MATCHED THEN UPDATE SET
      product_name = incoming.product_name,
      category = incoming.category,
      gross_margin_rate = incoming.gross_margin_rate,
      active = incoming.active,
      updated_at = incoming.updated_at
    WHEN NOT MATCHED THEN INSERT *
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_signal_product_map` (
      tenant_id STRING NOT NULL,
      signal_key STRING NOT NULL,
      product_id STRING NOT NULL,
      product_fit DOUBLE NOT NULL,
      commercial_fit DOUBLE NOT NULL,
      target_audience STRING,
      preferred_channel STRING,
      active BOOLEAN NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Explicit governed mapping from discovered signals to products and activation context'
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_signal_product_map` AS target
    USING (
      SELECT * FROM VALUES
        ('{tenant_id}', 'battery_issue', 'acme-core', 1.00, 0.70, 'current customers', 'owned-social', true, CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'product_tips', 'acme-core', 0.90, 0.80, 'consideration-stage shoppers', 'paid-social', true, CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'glow_up_challenge', 'acme-core', 0.70, 0.75, 'creator-led lifestyle audiences', 'paid-social', true, CURRENT_TIMESTAMP()),
        ('{tenant_id}', 'glowupchallenge', 'acme-core', 0.70, 0.75, 'creator-led lifestyle audiences', 'paid-social', true, CURRENT_TIMESTAMP())
      AS mapping(tenant_id, signal_key, product_id, product_fit, commercial_fit,
                 target_audience, preferred_channel, active, updated_at)
    ) AS incoming
    ON target.tenant_id = incoming.tenant_id AND target.signal_key = incoming.signal_key
       AND target.product_id = incoming.product_id
    WHEN MATCHED THEN UPDATE SET
      product_fit = incoming.product_fit,
      commercial_fit = incoming.commercial_fit,
      target_audience = incoming.target_audience,
      preferred_channel = incoming.preferred_channel,
      active = incoming.active,
      updated_at = incoming.updated_at
    WHEN NOT MATCHED THEN INSERT *
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_recommendations` (
      recommendation_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      opportunity_id STRING NOT NULL,
      product_id STRING,
      action_type STRING NOT NULL,
      channel STRING NOT NULL,
      target_audience STRING,
      hypothesis STRING NOT NULL,
      creative_brief STRING NOT NULL,
      primary_metric STRING NOT NULL,
      confidence_score DOUBLE NOT NULL,
      status STRING NOT NULL,
      evidence_ref STRING NOT NULL,
      created_at TIMESTAMP NOT NULL,
      updated_at TIMESTAMP NOT NULL,
      decided_by STRING,
      decision_reason STRING
    )
    USING DELTA
    COMMENT 'Durable governed recommendation lifecycle; scheduled jobs never erase human decisions'
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_experiments` (
      experiment_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      recommendation_id STRING NOT NULL,
      status STRING NOT NULL,
      primary_metric STRING NOT NULL,
      guardrail_metric STRING NOT NULL,
      target_lift_pct DOUBLE,
      control_definition STRING NOT NULL,
      treatment_definition STRING NOT NULL,
      planned_budget DOUBLE NOT NULL,
      actual_spend DOUBLE,
      control_conversions BIGINT,
      treatment_conversions BIGINT,
      control_revenue DOUBLE,
      treatment_revenue DOUBLE,
      start_at TIMESTAMP,
      end_at TIMESTAMP,
      created_at TIMESTAMP NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Controlled commercial experiments created only from approved recommendations'
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_learnings` (
      learning_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      experiment_id STRING NOT NULL,
      recommendation_id STRING NOT NULL,
      outcome STRING NOT NULL,
      measured_lift_pct DOUBLE,
      incremental_revenue DOUBLE,
      contribution_margin DOUBLE,
      confidence_level STRING NOT NULL,
      reusable_insight STRING NOT NULL,
      recorded_at TIMESTAMP NOT NULL,
      recorded_by STRING NOT NULL
    )
    USING DELTA
    COMMENT 'Measured experiment outcomes that calibrate future recommendations'
    """
)

# Human reviews and outcome observations are append-only control-plane facts.
# They accept only validated recommendation-review-v1 artifacts through the
# review ingestion boundary; no provider credential or source payload belongs
# here. The scheduled decision build never overwrites either table.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_recommendation_reviews` (
      review_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      rerank_id STRING NOT NULL,
      context_id STRING NOT NULL,
      decision_id STRING NOT NULL,
      decision STRING NOT NULL,
      status STRING NOT NULL,
      reviewer_id STRING NOT NULL,
      decision_reason STRING NOT NULL,
      reviewer_note STRING,
      selected_candidate_id STRING,
      selected_candidate_rank INT,
      evidence_ids_json STRING NOT NULL,
      edited_brief STRING,
      handoff_state STRING NOT NULL,
      idempotency_key STRING NOT NULL,
      reviewed_at TIMESTAMP NOT NULL,
      received_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Append-only human decisions over cited offline reranks; manual handoff only'
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_recommendation_outcomes` (
      outcome_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      review_id STRING NOT NULL,
      rerank_id STRING NOT NULL,
      context_id STRING NOT NULL,
      decision_id STRING NOT NULL,
      candidate_id STRING NOT NULL,
      metric_name STRING NOT NULL,
      observed_value DOUBLE NOT NULL,
      baseline_value DOUBLE,
      unit STRING NOT NULL,
      measurement_window_days INT NOT NULL,
      measurement_source STRING NOT NULL,
      observed_at TIMESTAMP NOT NULL,
      reported_by STRING NOT NULL,
      idempotency_key STRING NOT NULL,
      confidence STRING NOT NULL,
      attribution STRING NOT NULL,
      received_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Append-only observational outcome measurements for approved recommendation reviews'
    """
)

# Campaign Intelligence v1 is a separate aggregate-only measurement boundary.
# It deliberately stores no customer identifiers, audience members, raw ad
# events, provider tokens, or activation instructions. A future authenticated
# writer validates the JSON contracts before it can append these records.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_campaign_experiments` (
      experiment_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      review_id STRING NOT NULL,
      rerank_id STRING NOT NULL,
      context_id STRING NOT NULL,
      decision_id STRING NOT NULL,
      candidate_id STRING NOT NULL,
      campaign_name STRING NOT NULL,
      channel STRING NOT NULL,
      business_objective STRING NOT NULL,
      primary_metric STRING NOT NULL,
      control_definition STRING NOT NULL,
      treatment_definition STRING NOT NULL,
      comparison_method STRING NOT NULL,
      target_lift_pct DOUBLE NOT NULL,
      planned_start_at TIMESTAMP NOT NULL,
      planned_end_at TIMESTAMP NOT NULL,
      created_by STRING NOT NULL,
      idempotency_key STRING NOT NULL,
      status STRING NOT NULL,
      data_policy STRING NOT NULL,
      received_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Append-only campaign experiment briefs from approved reviews; aggregate metrics only and manual handoff only'
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_campaign_measurements` (
      measurement_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      experiment_id STRING NOT NULL,
      review_id STRING NOT NULL,
      candidate_id STRING NOT NULL,
      comparison_method STRING NOT NULL,
      primary_metric STRING NOT NULL,
      control_impressions BIGINT NOT NULL,
      control_conversions BIGINT NOT NULL,
      control_value DOUBLE NOT NULL,
      control_spend DOUBLE NOT NULL,
      treatment_impressions BIGINT NOT NULL,
      treatment_conversions BIGINT NOT NULL,
      treatment_value DOUBLE NOT NULL,
      treatment_spend DOUBLE NOT NULL,
      observed_conversion_rate_lift_pct DOUBLE,
      result STRING NOT NULL,
      confidence STRING NOT NULL,
      measurement_window_days INT NOT NULL,
      measurement_source STRING NOT NULL,
      reported_by STRING NOT NULL,
      observed_at TIMESTAMP NOT NULL,
      idempotency_key STRING NOT NULL,
      feedback_eligible BOOLEAN NOT NULL,
      attribution STRING NOT NULL,
      data_policy STRING NOT NULL,
      received_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Append-only aggregate treatment/control measurements; no identity resolution or causal attribution'
    """
)

# gold_opportunities is rebuilt on every refresh and opportunities roll off as
# signals age, while recommendations persist. This history keeps every
# opportunity ever published so recommendation lineage stays verifiable.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`decision_opportunity_history` (
      opportunity_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      opportunity_type STRING,
      signal_type STRING,
      signal_key STRING,
      signal_ts TIMESTAMP,
      product_id STRING,
      title STRING,
      evidence_ref STRING,
      opportunity_score DOUBLE,
      last_status STRING,
      first_seen_at TIMESTAMP NOT NULL,
      last_seen_at TIMESTAMP NOT NULL,
      recorded_from STRING NOT NULL
    )
    USING DELTA
    COMMENT 'Every published opportunity, retained after it leaves gold_opportunities, for durable recommendation lineage'
    """
)

# One-time backfill for recommendations created before the history existed.
# Each was generated from an OPEN opportunity in gold_opportunities, so its
# opportunity_id and evidence_ref are recorded as that lineage. The cutoff is
# the first snapshot capture: recommendations created after it are never
# backfilled, so a genuine lineage break still fails validation.
spark.sql(
    f"""
    MERGE INTO {ns}.`decision_opportunity_history` AS target
    USING (
      SELECT
        opportunity_id,
        MIN(tenant_id) AS tenant_id,
        MIN(product_id) AS product_id,
        MIN(evidence_ref) AS evidence_ref,
        MIN(created_at) AS first_seen_at,
        MAX(created_at) AS last_seen_at
      FROM {ns}.`decision_recommendations`
      WHERE created_at < COALESCE(
        (SELECT MIN(first_seen_at) FROM {ns}.`decision_opportunity_history`
         WHERE recorded_from = 'gold_opportunities'),
        TIMESTAMP '9999-12-31'
      )
      GROUP BY opportunity_id
    ) AS legacy
    ON target.opportunity_id = legacy.opportunity_id
    WHEN NOT MATCHED THEN INSERT (
      opportunity_id, tenant_id, product_id, evidence_ref,
      first_seen_at, last_seen_at, recorded_from
    ) VALUES (
      legacy.opportunity_id, legacy.tenant_id, legacy.product_id, legacy.evidence_ref,
      legacy.first_seen_at, legacy.last_seen_at, 'recommendation_backfill'
    )
    """
)

# Human (and, clearly marked, model) labels of pilot posts against the pilot topic
# vocabulary. They are the gold set the topic rules are scored on, so a row says
# who labelled it and whether that was a human. A post can carry one label per
# labeller, which is what lets a second labeller measure agreement. No post text,
# title or author is stored here, only the identifiers needed to join to Silver.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`reviewed_pilot_topic` (
      label_id STRING NOT NULL,
      tenant_id STRING NOT NULL,
      platform STRING NOT NULL,
      post_id STRING NOT NULL,
      labeller_id STRING NOT NULL,
      label_source STRING NOT NULL,
      topic_label STRING NOT NULL,
      on_topic BOOLEAN NOT NULL,
      audience_fit STRING NOT NULL,
      note STRING,
      labelled_at TIMESTAMP NOT NULL,
      received_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Append-only pilot topic labels, one per post and labeller; label_source separates human from model labels'
    """
)

# Pilot topic rules: data, not notebook code. Matching in Silver (a later slice)
# reads the enabled rules of the tenant's active taxonomy version. The seed below
# is the source of truth: a rerun updates rules that changed and disables rules
# that were removed from it. The reference implementation and a parity test live
# in social_intelligence/topic_rules.py (this notebook cannot import the package).
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_topic_rules` (
      tenant_id STRING NOT NULL,
      taxonomy_version STRING NOT NULL,
      topic_id STRING NOT NULL,
      rule_id STRING NOT NULL,
      priority INT NOT NULL,
      pattern STRING NOT NULL,
      exclude_pattern STRING NOT NULL,
      enabled BOOLEAN NOT NULL,
      note STRING,
      created_at TIMESTAMP NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Tenant-scoped, versioned topic rules; lowest priority wins; exclude_pattern is empty when unused'
    """
)

TOPIC_RULE_SEED = [
    ("pilot-topics-v1", "governance_security", "governance_security_terms", 10, r"\b(governance|guardrails?|compliance|prompt injection|access control|permissions?|audit(ing|able)?|policy|policies|sandbox(ed|ing)?|security|secure|safe|safety|approv(e|es|ed|al|als)|human[- ]in[- ]the[- ]loop|trust(ed|worthy)?)\b", "", True, "controls, risk and trust"),
    ("pilot-topics-v1", "evals", "evals_terms", 20, r"\b(evals?|evaluat(e|es|ed|ing|ion|ions)|benchmarks?|graders?|grading|llm[- ]as[- ]a[- ]judge)\b", "", True, "evaluation and measurement of agents"),
    ("pilot-topics-v1", "mcp", "mcp_terms", 30, r"\b(mcp|model context protocol)\b", "", True, "Model Context Protocol"),
    ("pilot-topics-v1", "reliability", "reliability_terms", 40, r"\b(reliab(le|ility)|observability|tracing|monitoring|retr(y|ies)|fallbacks?|failures?|checkpoint(s|ing)?|in production|production[- ](ready|grade)|debugging|latency)\b", "", True, "running agents in production"),
    ("pilot-topics-v1", "build_vs_buy", "build_vs_buy_terms", 50, r"\b(build vs\.? buy|buy vs\.? build|build or buy|buy or build|acquires?|acquired|acquisition|series [a-d]|which (agent )?framework|how to choose|choosing (a|an|the|your)|alternatives? to)\b", "", True, "choosing between platforms, vendors and frameworks; narrow on purpose, bare 'vs' matches framework comparisons"),
    ("pilot-topics-v1", "framework", "framework_terms", 60, r"\b(langgraph|crewai|autogen|langchain|llamaindex|pydantic ?ai|agents? sdk|google adk|semantic kernel|agent framework|multi[- ]agent)\b", r"\b(tutorials?|beginners?|courses?|crash course|from scratch|step by step|for dummies|learn|bootcamp|class)\b", True, "agent frameworks and SDKs; broadest, so lowest precedence; beginner material is excluded"),
]

spark.createDataFrame(
    [(tenant_id, *row) for row in TOPIC_RULE_SEED],
    "tenant_id STRING, taxonomy_version STRING, topic_id STRING, rule_id STRING, priority INT, "
    "pattern STRING, exclude_pattern STRING, enabled BOOLEAN, note STRING",
).createOrReplaceTempView("incoming_topic_rules")

spark.sql(
    f"""
    MERGE INTO {ns}.`control_topic_rules` AS target
    USING incoming_topic_rules AS incoming
    ON target.tenant_id = incoming.tenant_id
       AND target.taxonomy_version = incoming.taxonomy_version
       AND target.rule_id = incoming.rule_id
    WHEN MATCHED THEN UPDATE SET
      topic_id = incoming.topic_id,
      priority = incoming.priority,
      pattern = incoming.pattern,
      exclude_pattern = incoming.exclude_pattern,
      enabled = incoming.enabled,
      note = incoming.note,
      updated_at = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
      tenant_id, taxonomy_version, topic_id, rule_id, priority, pattern,
      exclude_pattern, enabled, note, created_at, updated_at
    ) VALUES (
      incoming.tenant_id, incoming.taxonomy_version, incoming.topic_id, incoming.rule_id,
      incoming.priority, incoming.pattern, incoming.exclude_pattern, incoming.enabled,
      incoming.note, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
    )
    WHEN NOT MATCHED BY SOURCE AND target.tenant_id = '{tenant_id}' THEN UPDATE SET
      enabled = false,
      updated_at = CURRENT_TIMESTAMP()
    """
)

# Technology entities (layer 1, multi-label) and content type (layer 3, one label
# per post): data, not notebook code, built like the topic rules above. The seeds
# below are the source of truth; a rerun updates changed rows and disables rows
# removed from them, for this tenant only. The reference implementations and the
# parity tests live in social_intelligence/tech_entities.py and content_types.py
# (this notebook cannot import the package).
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_tech_entities` (
      tenant_id STRING NOT NULL,
      dictionary_version STRING NOT NULL,
      entity_id STRING NOT NULL,
      display_name STRING NOT NULL,
      category STRING NOT NULL,
      pattern STRING NOT NULL,
      github_repo STRING NOT NULL,
      enabled BOOLEAN NOT NULL,
      note STRING,
      created_at TIMESTAMP NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Tenant-scoped, versioned technology entity dictionary; github_repo is empty unless the GitHub collector watches the repo'
    """
)

spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_content_type_rules` (
      tenant_id STRING NOT NULL,
      facet_version STRING NOT NULL,
      content_type STRING NOT NULL,
      rule_id STRING NOT NULL,
      priority INT NOT NULL,
      pattern STRING NOT NULL,
      exclude_pattern STRING NOT NULL,
      enabled BOOLEAN NOT NULL,
      note STRING,
      created_at TIMESTAMP NOT NULL,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Tenant-scoped, versioned content-type rules; lowest priority wins; exclude_pattern is empty when unused'
    """
)

TECH_ENTITY_SEED = [
    ("tech-entities-v1", "langgraph", "LangGraph", "framework", r"langgraph", "langchain-ai/langgraph", True, ""),
    ("tech-entities-v1", "langchain", "LangChain", "framework", r"\blangchain\b", "", True, ""),
    ("tech-entities-v1", "crewai", "CrewAI", "framework", r"\bcrew ?ai\b", "crewAIInc/crewAI", True, ""),
    ("tech-entities-v1", "pydantic_ai", "Pydantic AI", "framework", r"\bpydantic[ -]?ai\b", "pydantic/pydantic-ai", True, ""),
    ("tech-entities-v1", "openai_agents_sdk", "OpenAI Agents SDK", "framework", r"\b(openai agents? sdk|openai-agents|agents sdk)\b", "openai/openai-agents-python", True, ""),
    ("tech-entities-v1", "google_adk", "Google ADK", "framework", r"\b(google adk|adk-python|agent development kit|adk)\b", "google/adk-python", True, ""),
    ("tech-entities-v1", "microsoft_agent_framework", "Microsoft Agent Framework", "framework", r"\b(microsoft agent framework|agent-framework)\b", "microsoft/agent-framework", True, ""),
    ("tech-entities-v1", "autogen", "AutoGen", "framework", r"\bautogen\b", "", True, ""),
    ("tech-entities-v1", "semantic_kernel", "Semantic Kernel", "framework", r"\bsemantic kernel\b", "", True, ""),
    ("tech-entities-v1", "llamaindex", "LlamaIndex", "framework", r"\bllama ?index\b", "", True, ""),
    ("tech-entities-v1", "smolagents", "smolagents", "framework", r"smolagents", "", True, ""),
    ("tech-entities-v1", "dspy", "DSPy", "framework", r"\bdspy\b", "", True, ""),
    ("tech-entities-v1", "mastra", "Mastra", "framework", r"\bmastra\b", "", True, ""),
    ("tech-entities-v1", "agno", "Agno", "framework", r"\bagno\b", "", True, ""),
    ("tech-entities-v1", "claude_agent_sdk", "Claude Agent SDK", "framework", r"\b(claude agent sdk|claude code sdk)\b", "", True, ""),
    ("tech-entities-v1", "mcp", "Model Context Protocol", "protocol", r"\b(mcp|model context protocol)\b", "modelcontextprotocol/servers", True, ""),
    ("tech-entities-v1", "a2a", "Agent2Agent (A2A)", "protocol", r"\b(a2a|agent2agent|agent-to-agent protocol)\b", "", True, ""),
    ("tech-entities-v1", "langsmith", "LangSmith", "observability_evals", r"\blangsmith\b", "", True, ""),
    ("tech-entities-v1", "langfuse", "Langfuse", "observability_evals", r"\blangfuse\b", "", True, ""),
    ("tech-entities-v1", "arize_phoenix", "Arize Phoenix", "observability_evals", r"\b(arize|phoenix)\b", "", True, ""),
    ("tech-entities-v1", "braintrust", "Braintrust", "observability_evals", r"\bbraintrust\b", "", True, ""),
    ("tech-entities-v1", "mlflow", "MLflow", "observability_evals", r"\bmlflow\b", "", True, ""),
    ("tech-entities-v1", "bedrock_agentcore", "Amazon Bedrock Agents / AgentCore", "platform", r"\b(bedrock agents?|agentcore)\b", "", True, ""),
    ("tech-entities-v1", "vertex_agent_engine", "Vertex AI Agent Engine", "platform", r"\b(vertex ai agents?|agent engine|agentspace)\b", "", True, ""),
    ("tech-entities-v1", "azure_ai_foundry", "Azure AI Foundry", "platform", r"\b(ai foundry|azure ai agents?)\b", "", True, ""),
    ("tech-entities-v1", "n8n", "n8n", "platform", r"\bn8n\b", "", True, ""),
]

CONTENT_TYPE_SEED = [
    ("content-types-v1", "event_talk", "event_talk_terms", 10, r"\b(keynote|conference|summit|meetup|webinar|podcast|episode|interview|fireside chat|panel discussion|livestream|live stream)\b", "", True, ""),
    ("content-types-v1", "release_news", "release_news_terms", 20, r"\b(releas(e|ed|es|ing)|launch(ed|es|ing)?|announc(e|es|ed|ing|ement)|introducing|now available|now in (beta|preview)|general availability|changelog)\b", "", True, ""),
    ("content-types-v1", "tutorial", "tutorial_terms", 30, r"\b(tutorials?|how to|how-to|step[- ]by[- ]step|crash course|courses?|beginners?|from scratch|walkthrough|guide|getting started|hands[- ]on|build (a|an|your))\b", "", True, ""),
    ("content-types-v1", "comparison", "comparison_terms", 40, r"\b(vs\.?|versus|compared?|comparison|alternatives? to|which (one|framework|is better))\b", "", True, ""),
    ("content-types-v1", "demo_showcase", "demo_showcase_terms", 50, r"\b(demo|showcase|i built|we built|built (a|an|my)|open[- ]sourced)\b", "", True, ""),
    ("content-types-v1", "opinion_analysis", "opinion_analysis_terms", 60, r"\b(why|lessons|learned|mistakes|opinion|hot take|thoughts on|the problem with|myths?|truth about|deep dive|analysis)\b", "", True, ""),
]

spark.createDataFrame(
    [(tenant_id, *row) for row in TECH_ENTITY_SEED],
    "tenant_id STRING, dictionary_version STRING, entity_id STRING, display_name STRING, "
    "category STRING, pattern STRING, github_repo STRING, enabled BOOLEAN, note STRING",
).createOrReplaceTempView("incoming_tech_entities")

spark.createDataFrame(
    [(tenant_id, *row) for row in CONTENT_TYPE_SEED],
    "tenant_id STRING, facet_version STRING, content_type STRING, rule_id STRING, priority INT, "
    "pattern STRING, exclude_pattern STRING, enabled BOOLEAN, note STRING",
).createOrReplaceTempView("incoming_content_type_rules")

spark.sql(
    f"""
    MERGE INTO {ns}.`control_tech_entities` AS target
    USING incoming_tech_entities AS incoming
    ON target.tenant_id = incoming.tenant_id
       AND target.dictionary_version = incoming.dictionary_version
       AND target.entity_id = incoming.entity_id
    WHEN MATCHED THEN UPDATE SET
      display_name = incoming.display_name,
      category = incoming.category,
      pattern = incoming.pattern,
      github_repo = incoming.github_repo,
      enabled = incoming.enabled,
      note = incoming.note,
      updated_at = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
      tenant_id, dictionary_version, entity_id, display_name, category, pattern,
      github_repo, enabled, note, created_at, updated_at
    ) VALUES (
      incoming.tenant_id, incoming.dictionary_version, incoming.entity_id, incoming.display_name,
      incoming.category, incoming.pattern, incoming.github_repo, incoming.enabled,
      incoming.note, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
    )
    WHEN NOT MATCHED BY SOURCE AND target.tenant_id = '{tenant_id}' THEN UPDATE SET
      enabled = false,
      updated_at = CURRENT_TIMESTAMP()
    """
)

spark.sql(
    f"""
    MERGE INTO {ns}.`control_content_type_rules` AS target
    USING incoming_content_type_rules AS incoming
    ON target.tenant_id = incoming.tenant_id
       AND target.facet_version = incoming.facet_version
       AND target.rule_id = incoming.rule_id
    WHEN MATCHED THEN UPDATE SET
      content_type = incoming.content_type,
      priority = incoming.priority,
      pattern = incoming.pattern,
      exclude_pattern = incoming.exclude_pattern,
      enabled = incoming.enabled,
      note = incoming.note,
      updated_at = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
      tenant_id, facet_version, content_type, rule_id, priority, pattern,
      exclude_pattern, enabled, note, created_at, updated_at
    ) VALUES (
      incoming.tenant_id, incoming.facet_version, incoming.content_type, incoming.rule_id,
      incoming.priority, incoming.pattern, incoming.exclude_pattern, incoming.enabled,
      incoming.note, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
    )
    WHEN NOT MATCHED BY SOURCE AND target.tenant_id = '{tenant_id}' THEN UPDATE SET
      enabled = false,
      updated_at = CURRENT_TIMESTAMP()
    """
)

# Model labellers the pilot owner accepts as gold for the quality report. Human
# labels are always accepted and need no row here; a model labeller counts only
# while it is listed. The seed is the source of truth: removing a row revokes the
# acceptance on the next run.
spark.sql(
    f"""
    CREATE TABLE IF NOT EXISTS {ns}.`control_gold_labellers` (
      tenant_id STRING NOT NULL,
      labeller_id STRING NOT NULL,
      accepted_on DATE NOT NULL,
      note STRING,
      updated_at TIMESTAMP NOT NULL
    )
    USING DELTA
    COMMENT 'Model labellers accepted as gold by the pilot owner; human labels are always accepted'
    """
)

GOLD_LABELLER_SEED = [
    ("agent_reviewer_01", "2026-11-06", "Model labeller accepted as gold by the pilot owner; not a human label"),
]
spark.createDataFrame(
    [(tenant_id, labeller, accepted_on, note) for labeller, accepted_on, note in GOLD_LABELLER_SEED],
    "tenant_id STRING, labeller_id STRING, accepted_on STRING, note STRING",
).createOrReplaceTempView("incoming_gold_labellers")

spark.sql(
    f"""
    MERGE INTO {ns}.`control_gold_labellers` AS target
    USING (SELECT tenant_id, labeller_id, CAST(accepted_on AS DATE) AS accepted_on, note FROM incoming_gold_labellers) AS incoming
    ON target.tenant_id = incoming.tenant_id AND target.labeller_id = incoming.labeller_id
    WHEN MATCHED THEN UPDATE SET
      accepted_on = incoming.accepted_on, note = incoming.note, updated_at = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (tenant_id, labeller_id, accepted_on, note, updated_at)
      VALUES (incoming.tenant_id, incoming.labeller_id, incoming.accepted_on, incoming.note, CURRENT_TIMESTAMP())
    WHEN NOT MATCHED BY SOURCE AND target.tenant_id = '{tenant_id}' THEN DELETE
    """
)

print(f"Initialized control plane in {catalog}.{schema} for tenant {tenant_id}")
print(f"Raw event landing root: /Volumes/{catalog}/{schema}/raw_social/events")
