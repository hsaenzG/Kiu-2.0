"""Tool: kiu_explain_service

Compares cloud concepts using registered sources.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints, field_validator
from strands import tool

from kiu.domain.models.tool_result import SourceRef, ToolResult, ToolStatus
from kiu.mcp_server.tools._base import new_correlation_id, sanitize

logger = logging.getLogger(__name__)

NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=256, strip_whitespace=True)]

SUPPORTED_PROVIDERS = {"aws", "google-cloud", "microsoft-learn"}


class ExplainServiceInput(BaseModel):
    service_name: NonEmptyStr = Field(description="Cloud service to explain, e.g. 'DynamoDB'.")
    providers: list[str] = Field(
        default_factory=lambda: ["aws"],
        description="Providers to compare across.",
    )

    @field_validator("providers")
    @classmethod
    def validate_providers(cls, v: list[str]) -> list[str]:
        unknown = set(v) - SUPPORTED_PROVIDERS
        if unknown:
            raise ValueError(f"Unknown providers: {unknown}. Supported: {SUPPORTED_PROVIDERS}")
        if len(v) == 0:
            raise ValueError("At least one provider is required.")
        return v


@tool
def kiu_explain_service(service_name: str, providers: list[str] | None = None) -> str:
    """Explain and compare a cloud service across one or more providers.

    Args:
        service_name: The service to explain, e.g. 'Lambda', 'Cloud Functions', 'Azure Functions'.
        providers: List of providers to compare. Defaults to ['aws'].
                   Options: 'aws', 'google-cloud', 'microsoft-learn'.

    Returns:
        JSON-serialisable ToolResult with explanation and source references.
    """
    cid = new_correlation_id()
    if providers is None:
        providers = ["aws"]

    try:
        validated = ExplainServiceInput(service_name=service_name, providers=providers)
    except Exception as exc:
        return ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid).model_dump_json()

    logger.info(
        "kiu_explain_service: service=%s providers=%s cid=%s",
        validated.service_name,
        validated.providers,
        cid,
    )

    explanations = []
    sources = []
    svc_key = validated.service_name.lower()

    for provider in validated.providers:
        entry = _SERVICE_CATALOG.get(provider, {}).get(svc_key)
        if entry:
            explanations.append(
                {
                    "provider": provider,
                    "service": entry["canonical_name"],
                    "summary": sanitize(entry["summary"]),
                }
            )
            sources.append(
                SourceRef(provider=provider, url=entry["url"], title=entry["canonical_name"])
            )

    if not explanations:
        return ToolResult.error(
            ToolStatus.NOT_FOUND,
            f"No documentation found for '{validated.service_name}' in {validated.providers}. "
            "El catalogo de Kiu es pequeno. Usa kiu_docs_search con provider aws, gcp o azure para "
            "buscar en la documentacion oficial, o kiu_list_sources para ver los temas del catalogo.",
            cid,
        ).model_dump_json()

    result = ToolResult.ok(
        data={"service_query": validated.service_name, "explanations": explanations},
        correlation_id=cid,
        sources=sources,
    )
    return result.model_dump_json()


# ---------------------------------------------------------------------------
# Static catalog — Phase 3 replaces this with live MCP connector calls.
# ---------------------------------------------------------------------------
_SERVICE_CATALOG: dict[str, dict[str, dict[str, Any]]] = {
    "aws": {
        "lambda": {
            "canonical_name": "AWS Lambda",
            "summary": (
                "AWS Lambda is a serverless compute service that runs your code in response to "
                "events and automatically manages the underlying compute resources. Billing is "
                "per request and per 1ms of compute duration."
            ),
            "url": "https://docs.aws.amazon.com/lambda/latest/dg/welcome.html",
        },
        "dynamodb": {
            "canonical_name": "Amazon DynamoDB",
            "summary": (
                "Amazon DynamoDB is a fully managed, serverless, key-value NoSQL database "
                "designed to run high-performance applications at any scale. It offers built-in "
                "security, continuous backups, and multi-region replication."
            ),
            "url": "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html",
        },
        "s3": {
            "canonical_name": "Amazon S3",
            "summary": (
                "Amazon S3 is object storage built to store and retrieve any amount of data from "
                "anywhere. It provides 99.999999999% (11 nines) durability."
            ),
            "url": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html",
        },
        "bedrock": {
            "canonical_name": "Amazon Bedrock",
            "summary": (
                "Amazon Bedrock is a fully managed service providing access to foundation models "
                "from Amazon and third-party providers via a single API, with built-in "
                "guardrails and responsible AI controls."
            ),
            "url": "https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html",
        },
    },
    "google-cloud": {
        "lambda": {
            "canonical_name": "Google Cloud Functions",
            "summary": (
                "Cloud Functions is Google Cloud's event-driven serverless compute platform. "
                "It automatically scales and you pay only for execution time."
            ),
            "url": "https://cloud.google.com/functions/docs/concepts/overview",
        },
        "cloud functions": {
            "canonical_name": "Google Cloud Functions",
            "summary": (
                "Cloud Functions is Google Cloud's event-driven serverless compute platform. "
                "It automatically scales and you pay only for execution time."
            ),
            "url": "https://cloud.google.com/functions/docs/concepts/overview",
        },
        "dynamodb": {
            "canonical_name": "Google Cloud Firestore / Bigtable",
            "summary": (
                "Google Cloud Firestore is a NoSQL document database for mobile, web, and server "
                "development. Cloud Bigtable is a wide-column store for large analytical and "
                "operational workloads — broadly comparable to DynamoDB depending on the use case."
            ),
            "url": "https://cloud.google.com/firestore/docs/overview",
        },
    },
    "microsoft-learn": {
        "lambda": {
            "canonical_name": "Azure Functions",
            "summary": (
                "Azure Functions is Microsoft's serverless compute service. It supports multiple "
                "languages and integrates with Azure services and external services via triggers "
                "and bindings."
            ),
            "url": "https://learn.microsoft.com/en-us/azure/azure-functions/functions-overview",
        },
        "azure functions": {
            "canonical_name": "Azure Functions",
            "summary": (
                "Azure Functions is Microsoft's serverless compute service. It supports multiple "
                "languages and integrates with Azure services and external services via triggers "
                "and bindings."
            ),
            "url": "https://learn.microsoft.com/en-us/azure/azure-functions/functions-overview",
        },
        "dynamodb": {
            "canonical_name": "Azure Cosmos DB",
            "summary": (
                "Azure Cosmos DB is Microsoft's globally distributed, multi-model database service "
                "with single-digit millisecond latencies, comparable to DynamoDB for NoSQL workloads."
            ),
            "url": "https://learn.microsoft.com/en-us/azure/cosmos-db/introduction",
        },
    },
}
