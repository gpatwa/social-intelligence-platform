import ast
import re
import unittest
from pathlib import Path

from social_intelligence import content_types, tech_entities
from social_intelligence.content_types import CONTENT_TYPE_SEED, OTHER, content_type
from social_intelligence.tech_entities import CATEGORIES, ENTITY_SEED, match_entities
from social_intelligence.topic_rules import validate_pattern

NOTEBOOKS = Path(__file__).resolve().parents[1] / "notebooks"
INIT = NOTEBOOKS / "00_initialize_platform.py"
ANALYTICS = NOTEBOOKS / "02_build_analytics.py"

WATCHED_REPOS = {
    "langchain-ai/langgraph", "crewAIInc/crewAI", "pydantic/pydantic-ai", "openai/openai-agents-python",
    "google/adk-python", "microsoft/agent-framework", "modelcontextprotocol/servers",
}

ENTITY_POSITIVES = {
    "langgraph": "Building a stateful agent with LangGraph",
    "langchain": "LangChain chains explained",
    "crewai": "CrewAI multi agent crew",
    "pydantic_ai": "Pydantic AI is neat",
    "openai_agents_sdk": "The OpenAI Agents SDK handoffs",
    "google_adk": "Google ADK sample agent",
    "microsoft_agent_framework": "Microsoft Agent Framework preview",
    "autogen": "AutoGen group chat",
    "semantic_kernel": "Semantic Kernel plugins",
    "llamaindex": "LlamaIndex workflows",
    "smolagents": "smolagents code agents",
    "dspy": "Optimizing prompts with DSPy",
    "mastra": "Mastra TypeScript agents",
    "agno": "Agno agents in production",
    "claude_agent_sdk": "Claude Agent SDK hooks",
    "mcp": "Writing an MCP server",
    "a2a": "A2A protocol overview",
    "langsmith": "Tracing in LangSmith",
    "langfuse": "Langfuse dashboards",
    "arize_phoenix": "Arize Phoenix traces",
    "braintrust": "Braintrust evals",
    "mlflow": "MLflow tracing for agents",
    "bedrock_agentcore": "Amazon Bedrock Agents and AgentCore",
    "vertex_agent_engine": "Deploy to Vertex AI Agent Engine",
    "azure_ai_foundry": "Azure AI Foundry agents",
    "n8n": "Automating with n8n",
}

TYPE_POSITIVES = {
    "event_talk": "Keynote from the summit",
    "release_news": "Version 2 is now available",
    "tutorial": "Step-by-step walkthrough",
    "comparison": "Framework A vs framework B",
    "demo_showcase": "Quick demo of the agent",
    "opinion_analysis": "Lessons learned the hard way",
}


class DefinitionTests(unittest.TestCase):
    def test_every_seeded_pattern_is_portable(self):
        for entity in ENTITY_SEED:
            validate_pattern(entity.pattern)
        for rule in CONTENT_TYPE_SEED:
            validate_pattern(rule.pattern)
            if rule.exclude_pattern:
                validate_pattern(rule.exclude_pattern)

    def test_ids_categories_and_priorities(self):
        ids = [e.entity_id for e in ENTITY_SEED]
        self.assertEqual(len(ids), len(set(ids)))
        for entity in ENTITY_SEED:
            self.assertRegex(entity.entity_id, r"[a-z][a-z0-9_]*")
            self.assertIn(entity.category, CATEGORIES)
        self.assertEqual(CATEGORIES, {"framework", "protocol", "observability_evals", "platform"})
        rule_ids = [r.rule_id for r in CONTENT_TYPE_SEED]
        priorities = [r.priority for r in CONTENT_TYPE_SEED]
        self.assertEqual(len(rule_ids), len(set(rule_ids)))
        self.assertEqual(len(priorities), len(set(priorities)))
        self.assertEqual(priorities, sorted(priorities))

    def test_invalid_definitions_are_refused(self):
        with self.assertRaises(ValueError):
            tech_entities.TechEntity("Bad-Id", "x", "framework", r"\bx\b", "")
        with self.assertRaises(ValueError):
            tech_entities.TechEntity("x", "x", "other", r"\bx\b", "")
        with self.assertRaises(ValueError):
            tech_entities.TechEntity("x", "x", "framework", r"(?=x)", "")

    def test_github_repo_only_for_the_watched_repos(self):
        self.assertEqual({e.github_repo for e in ENTITY_SEED if e.github_repo}, WATCHED_REPOS)
        self.assertEqual(sum(1 for e in ENTITY_SEED if e.github_repo), 7)

    def test_versions(self):
        self.assertEqual(tech_entities.DICTIONARY_VERSION, "tech-entities-v1")
        self.assertEqual(content_types.FACET_VERSION, "content-types-v1")


class EntityMatchingTests(unittest.TestCase):
    def test_each_entity_has_a_positive_fixture(self):
        self.assertEqual(set(ENTITY_POSITIVES), {e.entity_id for e in ENTITY_SEED})
        for entity_id, text in ENTITY_POSITIVES.items():
            self.assertIn(entity_id, match_entities(text), text)

    def test_word_boundaries(self):
        self.assertNotIn("google_adk", match_entities("Adkins wrote a book"))
        self.assertNotIn("crewai", match_entities("crewmate ai chatter"))
        self.assertNotIn("mcp", match_entities("mcpherson"))
        self.assertEqual(match_entities("a plain post about cooking"), [])

    def test_langgraph_matches_next_to_cjk(self):
        self.assertIn("langgraph", match_entities("使用langgraph构建"))

    def test_html_escaped_text_matches_after_normalization(self):
        self.assertIn("langchain", match_entities("Why I left &amp;amp; LangChain&#39;s chains"))

    def test_multi_label_in_seed_order_without_duplicates(self):
        self.assertEqual(match_entities("MCP servers with LangGraph, MCP again"), ["langgraph", "mcp"])

    def test_disabled_entities_never_match(self):
        disabled = tech_entities.TechEntity("dspy", "DSPy", "framework", r"\bdspy\b", "", enabled=False)
        self.assertEqual(match_entities("dspy", (disabled,)), [])

    def test_text_beyond_the_match_limit_is_ignored(self):
        self.assertEqual(match_entities("x" * 300 + " langchain"), [])


class ContentTypeTests(unittest.TestCase):
    def test_each_type_has_a_positive_fixture(self):
        self.assertEqual(set(TYPE_POSITIVES), {r.content_type for r in CONTENT_TYPE_SEED})
        for expected, text in TYPE_POSITIVES.items():
            self.assertEqual(content_type(text)[0], expected, text)

    def test_priority_beats_later_rules(self):
        self.assertEqual(content_type("Podcast episode: a tutorial on agents"), ("event_talk", "event_talk_terms"))

    def test_no_match_is_other(self):
        self.assertEqual(content_type("agents agents agents"), (OTHER, ""))
        self.assertEqual(content_type(None), (OTHER, ""))

    def test_exclude_pattern_blocks_a_rule(self):
        rule = content_types.ContentTypeRule("tutorial", "t", 1, r"\bguide\b", exclude_pattern=r"\bbuyer\b")
        self.assertEqual(content_type("buyer guide", (rule,)), (OTHER, ""))
        self.assertEqual(content_type("a guide", (rule,)), ("tutorial", "t"))


def _literal(source, name):
    tree = ast.parse(source)
    return next(
        ast.literal_eval(node.value) for node in tree.body
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets)
    )


class NotebookParityTests(unittest.TestCase):
    def setUp(self):
        self.init = INIT.read_text(encoding="utf-8")
        self.analytics = ANALYTICS.read_text(encoding="utf-8")

    def test_seeds_equal_the_reference_modules(self):
        self.assertEqual([tuple(r) for r in _literal(self.init, "TECH_ENTITY_SEED")], tech_entities.seed_tuples())
        self.assertEqual([tuple(r) for r in _literal(self.init, "CONTENT_TYPE_SEED")], content_types.seed_tuples())

    def test_merges_are_tenant_scoped_on_the_full_key(self):
        for table, keys in (
            ("control_tech_entities", ("dictionary_version", "entity_id")),
            ("control_content_type_rules", ("facet_version", "rule_id")),
        ):
            merge = self.init[self.init.index(f"MERGE INTO {{ns}}.`{table}`"):]
            merge = merge[: merge.index('"""')]
            self.assertIn("target.tenant_id = incoming.tenant_id", merge)
            for key in keys:
                self.assertIn(f"target.{key} = incoming.{key}", merge)
            self.assertIn("NOT MATCHED BY SOURCE AND target.tenant_id = '{tenant_id}'", merge)
            self.assertNotIn("DELETE", merge.upper())

    def test_analytics_builds_the_new_tables_in_order(self):
        for table in ("silver_post_entities", "silver_post_content_type", "gold_entity_weekly",
                      "gold_content_type_weekly", "gold_entity_adoption"):
            self.assertIn(f"CREATE OR REPLACE TABLE {{ns}}.`{table}`", self.analytics)
        adoption = self.analytics.index("CREATE OR REPLACE TABLE {ns}.`gold_repo_adoption`")
        self.assertGreater(self.analytics.index("CREATE OR REPLACE TABLE {ns}.`gold_entity_adoption`"), adoption)
        self.assertGreater(self.analytics.index("CREATE OR REPLACE TABLE {ns}.`gold_entity_weekly`"), adoption)
        self.assertGreater(self.analytics.index("CREATE OR REPLACE TABLE {ns}.`gold_content_type_weekly`"), adoption)

    def _facet_section(self):
        start = self.analytics.index("def usable_facet_rules")
        return self.analytics[start: self.analytics.index("# GitHub repository rows are adoption signals")]

    def test_demo_sources_excluded_and_tenant_pinned(self):
        section = self._facet_section()
        self.assertIn('~F.col("source_id").like("demo-%")', section)
        self.assertEqual(section.count('F.col("tenant_id") == '), 2)
        self.assertIn("control_tech_entities", section)
        self.assertIn("dictionary_version", section)
        self.assertIn("facet_version", section)
        self.assertIn("RLIKE :pattern", section)
        self.assertIn("skipping invalid", section)
        self.assertNotIn(" JOIN ", section.upper().replace("LATERAL VIEW", ""))

    def test_grain_guard(self):
        section = self._facet_section()
        self.assertIn('.groupBy("tenant_id", "platform", "post_id")', section)
        self.assertIn("raise RuntimeError", section)
        self.assertIn("!= silver_rows_before", section)

    def test_widgets_default_to_the_module_versions(self):
        self.assertIn(f'dbutils.widgets.text("dictionary_version", "{tech_entities.DICTIONARY_VERSION}")', self.analytics)
        self.assertIn(f'dbutils.widgets.text("facet_version", "{content_types.FACET_VERSION}")', self.analytics)

    def test_new_sql_has_no_score_and_gold_adoption_has_no_correlation(self):
        start = self.analytics.index("def usable_facet_rules")
        end = self.analytics.index("CREATE OR REPLACE TABLE {ns}.`gold_content_performance`")
        new_code = self._facet_section() + self.analytics[self.analytics.index("`gold_content_type_weekly`") - 60: end]
        self.assertIsNone(re.search(r"score", new_code, re.IGNORECASE))
        self.assertIsNone(re.search(r"\bcorr\s*\(", new_code, re.IGNORECASE))
        self.assertIn("unvalidated rule output", new_code)
        init_start = self.init.index("control_tech_entities")
        self.assertIsNone(re.search(r"score", self.init[init_start: self.init.index("control_gold_labellers` (")], re.IGNORECASE))


if __name__ == "__main__":
    unittest.main()
