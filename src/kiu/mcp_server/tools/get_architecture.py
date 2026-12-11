"""Tool: kiu_get_architecture

Returns the documented architecture of a permitted project.
"""

from __future__ import annotations

import logging
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints
from strands import tool  # type: ignore[import-untyped]

from kiu.domain.models.tool_result import SourceRef, ToolResult, ToolStatus
from kiu.mcp_server.tools._base import new_correlation_id, sanitize

logger = logging.getLogger(__name__)

NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=128, strip_whitespace=True)]

# Allowlist of projects that can be queried (principle of least privilege).
ALLOWED_PROJECTS = {"kiu-2.0", "kiu"}


class GetArchitectureInput(BaseModel):
    project: NonEmptyStr = Field(description="Project identifier, e.g. 'kiu-2.0'.")


@tool
def kiu_get_architecture(project: str) -> str:
    """Return the documented architecture of a registered Kiu project.

    Args:
        project: Project identifier. Currently only 'kiu-2.0' is available.

    Returns:
        JSON-serialisable ToolResult with the architecture description and source.
    """
    cid = new_correlation_id()
    try:
        validated = GetArchitectureInput(project=project)
    except Exception as exc:
        return ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid).model_dump_json()

    normalized = validated.project.lower()
    if normalized not in ALLOWED_PROJECTS:
        return ToolResult.error(
            ToolStatus.NOT_FOUND,
            f"Project '{validated.project}' is not registered. Available: {sorted(ALLOWED_PROJECTS)}",
            cid,
        ).model_dump_json()

    logger.info("kiu_get_architecture: project=%s cid=%s", normalized, cid)

    architecture = _ARCHITECTURES[normalized]
    result = ToolResult.ok(
        data={"project": normalized, "description": sanitize(architecture["description"])},
        correlation_id=cid,
        sources=[
            SourceRef(
                provider="kiu-docs",
                url=architecture["url"],
                title=architecture["title"],
            )
        ],
    )
    return result.model_dump_json()


_ARCHITECTURES: dict[str, dict] = {
    "kiu-2.0": {
        "title": "Kiu 2.0 Architecture",
        "url": "https://github.com/hsaenzG/hazel-developer-insight-engine",
        "description": (
            "Kiu 2.0 uses a single-agent architecture built on Strands Agents Harness. "
            "Entry point: AgentCore Gateway (auth, policies, interceptors). "
            "Execution: AgentCore Runtime hosting the Strands agent in Python. "
            "Tools: Kiu MCP with read-only connectors to AWS Docs, Google Cloud, "
            "and Microsoft Learn. "
            "Data: DynamoDB for session state, S3 for artefacts. "
            "Events: EventBridge for async flows. "
            "Observability: CloudWatch Logs + X-Ray traces + audit trail. "
            "IaC: 100% AWS CDK v2 Python — no manual changes."
        ),
    },
    "kiu": {
        "title": "Kiu 2.0 Architecture",
        "url": "https://github.com/hsaenzG/hazel-developer-insight-engine",
        "description": "Alias for kiu-2.0.",
    },
}
