"""Tool: kiu_validate_plan

Reviews an infrastructure or architecture plan against security and cost constraints.
"""

from __future__ import annotations

import logging
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints
from strands import tool  # type: ignore[import-untyped]

from kiu.domain.models.tool_result import ToolResult, ToolStatus
from kiu.mcp_server.tools._base import new_correlation_id

logger = logging.getLogger(__name__)

NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=4096, strip_whitespace=True)]


class ValidatePlanInput(BaseModel):
    plan_description: NonEmptyStr = Field(
        description="Free-text description of the infrastructure or architecture plan to validate."
    )


# Simple rule engine — each rule returns (finding, severity) or None.
_RULES: list[tuple[str, str, str]] = [
    # (keyword_to_detect, finding_text, severity)
    (
        "public",
        "Plan mentions 'public' resources. Confirm that public endpoints are intentional "
        "and protected by authentication.",
        "warning",
    ),
    (
        "password",
        "Plain-text password detected in plan description. Store secrets in AWS Secrets Manager "
        "or SSM Parameter Store — never in code or configuration text.",
        "critical",
    ),
    (
        "secret",
        "The word 'secret' appears in the plan. Ensure it references a managed secret store, "
        "not a hardcoded value.",
        "warning",
    ),
    (
        "admin",
        "Admin-level access mentioned. Apply least-privilege IAM policies instead of "
        "broad administrative permissions.",
        "warning",
    ),
    (
        "us-east-1",
        "Using us-east-1. Verify this is your intended primary region and that "
        "latency for LATAM users is acceptable.",
        "info",
    ),
    (
        "0.0.0.0/0",
        "CIDR 0.0.0.0/0 detected. This allows traffic from any IP. "
        "Restrict to known address ranges unless serving a public API.",
        "critical",
    ),
    (
        "delete",
        "Destructive operation detected. Ensure the plan has rollback, idempotency, "
        "and an explicit approval step before execution.",
        "warning",
    ),
]


@tool
def kiu_validate_plan(plan_description: str) -> str:
    """Validate an infrastructure or architecture plan against security and cost rules.

    This tool is read-only and advisory. It does not execute any changes.

    Args:
        plan_description: Text describing the infrastructure plan to review (max 4096 chars).

    Returns:
        JSON-serialisable ToolResult with a list of findings per rule.
    """
    cid = new_correlation_id()
    try:
        validated = ValidatePlanInput(plan_description=plan_description)
    except Exception as exc:
        return ToolResult.error(ToolStatus.VALIDATION_ERROR, str(exc), cid).model_dump_json()

    logger.info("kiu_validate_plan: plan_len=%d cid=%s", len(validated.plan_description), cid)

    lower_plan = validated.plan_description.lower()
    findings = []
    for keyword, message, severity in _RULES:
        if keyword in lower_plan:
            findings.append({"severity": severity, "finding": message, "triggered_by": keyword})

    summary = (
        "No issues found. Plan looks clean against the registered rules."
        if not findings
        else f"{len(findings)} finding(s) detected. Review before deploying."
    )

    result = ToolResult.ok(
        data={
            "summary": summary,
            "findings": findings,
            "rules_evaluated": len(_RULES),
            "note": (
                "This tool applies heuristic rules only. "
                "It is not a substitute for a security review or cdk diff."
            ),
        },
        correlation_id=cid,
    )
    return result.model_dump_json()
