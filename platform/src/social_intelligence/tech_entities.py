"""Technology entity dictionary: which named agent technologies a post mentions.

Entities are names, so matching is a near-deterministic dictionary lookup. A post
can mention several entities (multi-label). The rows live in
``control_tech_entities`` and are matched in Spark SQL by ``02_build_analytics.py``,
which cannot import this package; this module is the reference implementation and
the test oracle. It reuses the pattern subset and text normalization of
``topic_rules`` so both facets read posts the same way.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from social_intelligence.topic_rules import match_text, validate_pattern

DICTIONARY_VERSION = "tech-entities-v1"
CATEGORIES = frozenset({"framework", "protocol", "observability_evals", "platform"})
_ID = re.compile(r"[a-z][a-z0-9_]*")


@dataclass(frozen=True)
class TechEntity:
    entity_id: str
    display_name: str
    category: str
    pattern: str
    # Set only for repos the GitHub collector watches, so adoption can be read
    # side by side with mentions; empty otherwise.
    github_repo: str
    enabled: bool = True
    note: str = ""

    def __post_init__(self) -> None:
        if not _ID.fullmatch(self.entity_id):
            raise ValueError(f"invalid entity_id: {self.entity_id!r}")
        if self.category not in CATEGORIES:
            raise ValueError(f"invalid category: {self.category!r}")
        validate_pattern(self.pattern)


def _e(entity_id: str, display_name: str, category: str, pattern: str, github_repo: str = "") -> TechEntity:
    return TechEntity(entity_id, display_name, category, pattern, github_repo)


ENTITY_SEED: tuple[TechEntity, ...] = (
    # no boundary on langgraph and smolagents: distinctive, and must work next to CJK text
    _e("langgraph", "LangGraph", "framework", r"langgraph", "langchain-ai/langgraph"),
    _e("langchain", "LangChain", "framework", r"\blangchain\b"),
    _e("crewai", "CrewAI", "framework", r"\bcrew ?ai\b", "crewAIInc/crewAI"),
    _e("pydantic_ai", "Pydantic AI", "framework", r"\bpydantic[ -]?ai\b", "pydantic/pydantic-ai"),
    _e("openai_agents_sdk", "OpenAI Agents SDK", "framework", r"\b(openai agents? sdk|openai-agents|agents sdk)\b", "openai/openai-agents-python"),
    _e("google_adk", "Google ADK", "framework", r"\b(google adk|adk-python|agent development kit|adk)\b", "google/adk-python"),
    _e("microsoft_agent_framework", "Microsoft Agent Framework", "framework", r"\b(microsoft agent framework|agent-framework)\b", "microsoft/agent-framework"),
    _e("autogen", "AutoGen", "framework", r"\bautogen\b"),
    _e("semantic_kernel", "Semantic Kernel", "framework", r"\bsemantic kernel\b"),
    _e("llamaindex", "LlamaIndex", "framework", r"\bllama ?index\b"),
    _e("smolagents", "smolagents", "framework", r"smolagents"),
    _e("dspy", "DSPy", "framework", r"\bdspy\b"),
    _e("mastra", "Mastra", "framework", r"\bmastra\b"),
    _e("agno", "Agno", "framework", r"\bagno\b"),
    _e("claude_agent_sdk", "Claude Agent SDK", "framework", r"\b(claude agent sdk|claude code sdk)\b"),
    _e("mcp", "Model Context Protocol", "protocol", r"\b(mcp|model context protocol)\b", "modelcontextprotocol/servers"),
    _e("a2a", "Agent2Agent (A2A)", "protocol", r"\b(a2a|agent2agent|agent-to-agent protocol)\b"),
    _e("langsmith", "LangSmith", "observability_evals", r"\blangsmith\b"),
    _e("langfuse", "Langfuse", "observability_evals", r"\blangfuse\b"),
    _e("arize_phoenix", "Arize Phoenix", "observability_evals", r"\b(arize|phoenix)\b"),
    _e("braintrust", "Braintrust", "observability_evals", r"\bbraintrust\b"),
    _e("mlflow", "MLflow", "observability_evals", r"\bmlflow\b"),
    _e("bedrock_agentcore", "Amazon Bedrock Agents / AgentCore", "platform", r"\b(bedrock agents?|agentcore)\b"),
    _e("vertex_agent_engine", "Vertex AI Agent Engine", "platform", r"\b(vertex ai agents?|agent engine|agentspace)\b"),
    _e("azure_ai_foundry", "Azure AI Foundry", "platform", r"\b(ai foundry|azure ai agents?)\b"),
    _e("n8n", "n8n", "platform", r"\bn8n\b"),
)

_ids = [entity.entity_id for entity in ENTITY_SEED]
if len(set(_ids)) != len(_ids):
    raise ValueError("duplicate entity_id in ENTITY_SEED")


def match_entities(content_text: str | None, entities: Iterable[TechEntity] = ENTITY_SEED) -> list[str]:
    """Enabled entity ids whose pattern matches, in seed order, without duplicates."""
    text = match_text(content_text)
    found: list[str] = []
    for entity in entities:
        if entity.enabled and entity.entity_id not in found and re.search(entity.pattern, text):
            found.append(entity.entity_id)
    return found


def seed_tuples() -> list[tuple]:
    """Rows for ``control_tech_entities`` without the tenant, in column order.

    ``00_initialize_platform.py`` carries the same literal; a unit test keeps them equal.
    """
    return [
        (DICTIONARY_VERSION, e.entity_id, e.display_name, e.category, e.pattern, e.github_repo, e.enabled, e.note)
        for e in ENTITY_SEED
    ]
