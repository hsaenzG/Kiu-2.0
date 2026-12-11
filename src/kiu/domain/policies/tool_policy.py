"""Tool authorization and risk policy (ADR-005: read-first; mutations blocked in MVP)."""

from __future__ import annotations

from enum import StrEnum


class ToolRisk(StrEnum):
    READ = "read"
    WRITE = "write"
    ADMIN = "admin"


# Registry of every tool name → its declared risk level.
# Extending this dict is the only way to add a new tool's risk profile.
TOOL_RISK_REGISTRY: dict[str, ToolRisk] = {
    "kiu_search_knowledge": ToolRisk.READ,
    "kiu_get_architecture": ToolRisk.READ,
    "kiu_explain_service": ToolRisk.READ,
    "kiu_validate_plan": ToolRisk.READ,
    "kiu_list_sources": ToolRisk.READ,
    "kiu_web_search": ToolRisk.READ,
    "kiu_docs_search": ToolRisk.READ,
    "kiu_docs_read": ToolRisk.READ,
}


class PolicyViolation(Exception):
    """Raised when a tool call is denied by policy."""


def assert_tool_allowed(tool_name: str) -> None:
    """Raise PolicyViolation if the tool is unknown or requires mutation.

    In the MVP all WRITE/ADMIN tools are blocked (ADR-005).
    """
    risk = TOOL_RISK_REGISTRY.get(tool_name)
    if risk is None:
        raise PolicyViolation(f"Unknown tool '{tool_name}' — not registered.")
    if risk in (ToolRisk.WRITE, ToolRisk.ADMIN):
        raise PolicyViolation(
            f"Tool '{tool_name}' is classified as {risk.value} and requires explicit "
            "human approval, which is not available in this release."
        )
