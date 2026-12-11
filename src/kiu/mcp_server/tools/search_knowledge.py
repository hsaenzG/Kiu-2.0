"""Tool: kiu_search_knowledge

Searches approved knowledge notes and returns fragments with their source.
"""

from __future__ import annotations

import logging
import re
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints
from strands import tool

from kiu.domain.models.tool_result import SourceRef, ToolResult, ToolStatus
from kiu.mcp_server.tools._base import new_correlation_id, sanitize

logger = logging.getLogger(__name__)

# Max results the tool will ever return — prevents flooding the model context.
MAX_RESULTS = 5

NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=512, strip_whitespace=True)]


class SearchInput(BaseModel):
    query: NonEmptyStr = Field(description="Natural-language question or keyword to look up.")
    max_results: int = Field(default=3, ge=1, le=MAX_RESULTS)
    provider: str | None = Field(
        default=None,
        description="Filter by provider: 'aws', 'google-cloud', 'microsoft-learn', or None for all.",
    )


@tool
def kiu_search_knowledge(query: str, max_results: int = 3, provider: str | None = None) -> str:
    """Search approved cloud-knowledge notes and return fragments with traceable sources.

    Args:
        query: Natural-language question or keyword to look up.
        max_results: How many results to return (1-5).
        provider: Optional filter — 'aws', 'google-cloud', or 'microsoft-learn'.

    Returns:
        JSON-serialisable ToolResult with data fragments and source references.
    """
    cid = new_correlation_id()
    try:
        validated = SearchInput(query=query, max_results=max_results, provider=provider)
    except Exception as exc:
        result = ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid)
        return result.model_dump_json()

    logger.info(
        "kiu_search_knowledge: query=%r provider=%s max_results=%d cid=%s",
        validated.query,
        validated.provider,
        validated.max_results,
        cid,
    )

    # --- knowledge retrieval ---------------------------------------------------
    # Phase 1: static knowledge base loaded from approved notes.
    # Phase 3 (Kiu MCP Fase 3): replace with live MCP connector calls.
    fragments = _query_knowledge_base(validated.query, validated.max_results, validated.provider)

    if not fragments:
        result = ToolResult.error(
            ToolStatus.NOT_FOUND,
            f"No results found for '{validated.query}' in the Kiu catalog. "
            "Use kiu_docs_search (provider aws, gcp or azure) to search the official documentation.",
            cid,
        )
        return result.model_dump_json()

    result = ToolResult.ok(
        data=[{"text": sanitize(f["text"]), "relevance": f["relevance"]} for f in fragments],
        correlation_id=cid,
        sources=[
            SourceRef(
                provider=f["provider"],
                url=f["url"],
                title=f["title"],
            )
            for f in fragments
        ],
    )
    return result.model_dump_json()


# ---------------------------------------------------------------------------
# Internal knowledge-base stub
# In Fase 3 this is replaced by MCP connector calls to AWS Docs, GCP, MS Learn.
# ---------------------------------------------------------------------------

_KNOWLEDGE: list[dict[str, Any]] = [
    {
        "text": (
            "Amazon DynamoDB is a fully managed NoSQL database service that provides fast and "
            "predictable performance with seamless scalability. It supports key-value and document "
            "data structures."
        ),
        "provider": "aws",
        "url": "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html",
        "title": "What is Amazon DynamoDB?",
        "relevance": 0.95,
        "keywords": ["dynamodb", "nosql", "database", "tabla", "key-value"],
    },
    {
        "text": (
            "AWS Lambda lets you run code without provisioning or managing servers. You pay only "
            "for the compute time you consume. Lambda scales automatically."
        ),
        "provider": "aws",
        "url": "https://docs.aws.amazon.com/lambda/latest/dg/welcome.html",
        "title": "What is AWS Lambda?",
        "relevance": 0.93,
        "keywords": ["lambda", "serverless", "function", "función"],
    },
    {
        "text": (
            "Amazon Bedrock is a fully managed service that offers a choice of high-performing "
            "foundation models from leading AI companies via a single API, with security, privacy, "
            "and responsible AI capabilities."
        ),
        "provider": "aws",
        "url": "https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html",
        "title": "What is Amazon Bedrock?",
        "relevance": 0.98,
        "keywords": ["bedrock", "foundation model", "llm", "ia", "ai", "agente"],
    },
    {
        "text": (
            "Amazon S3 is an object storage service that offers industry-leading scalability, "
            "data availability, security, and performance."
        ),
        "provider": "aws",
        "url": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html",
        "title": "What is Amazon S3?",
        "relevance": 0.90,
        "keywords": ["s3", "storage", "objeto", "bucket"],
    },
    {
        "text": (
            "Google Cloud Run is a managed compute platform that lets you run containers directly "
            "on top of Google's scalable infrastructure."
        ),
        "provider": "google-cloud",
        "url": "https://cloud.google.com/run/docs/overview/what-is-cloud-run",
        "title": "What is Cloud Run?",
        "relevance": 0.88,
        "keywords": ["cloud run", "container", "serverless", "google"],
    },
    {
        "text": (
            "Azure Functions is a serverless solution that allows you to write less code, maintain "
            "less infrastructure, and save on costs."
        ),
        "provider": "microsoft-learn",
        "url": "https://learn.microsoft.com/en-us/azure/azure-functions/functions-overview",
        "title": "Introduction to Azure Functions",
        "relevance": 0.87,
        "keywords": ["azure functions", "serverless", "microsoft", "function"],
    },
]


# Palabras demasiado comunes para decidir por si solas: "Aurora PostgreSQL Serverless" no es Lambda.
_GENERIC_KEYWORDS = frozenset(
    {"serverless", "function", "función", "container", "google", "microsoft", "database", "storage", "ai", "ia"}
)
def _mentions(query: str, keyword: str) -> bool:
    """`keyword` aparece como palabra completa (evita que "ia" coincida dentro de "media")."""
    return re.search(rf"(?<![\w-]){re.escape(keyword)}(?![\w-])", query) is not None
def _query_knowledge_base(
    query: str,
    max_results: int,
    provider: str | None,
) -> list[dict[str, Any]]:
    """Simple keyword-match against the static knowledge base."""
    q = query.lower()
    matches = [
        item
        for item in _KNOWLEDGE
        if any(_mentions(q, kw) for kw in item["keywords"] if kw not in _GENERIC_KEYWORDS)
        and (provider is None or item["provider"] == provider)
    ]
    return sorted(matches, key=lambda x: x["relevance"], reverse=True)[:max_results]
