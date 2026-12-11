"""Tool: kiu_list_sources

Lists registered knowledge providers with version and last-sync metadata.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from strands import tool

from kiu.domain.models.tool_result import ToolResult
from kiu.mcp_server.tools._base import new_correlation_id

logger = logging.getLogger(__name__)

# Source registry — updated manually in Phase 1; automated sync in Phase 3.
_SOURCES: list[dict[str, Any]] = [
    {
        "provider": "aws",
        "name": "AWS Documentation",
        "base_url": "https://docs.aws.amazon.com",
        "version": "static-phase1",
        "last_synced": str(date(2025, 6, 1)),
        "status": "active",
        "note": "Phase 1 static snapshot. Live MCP connector scheduled for Phase 3.",
    },
    {
        "provider": "google-cloud",
        "name": "Google Cloud Documentation",
        "base_url": "https://cloud.google.com",
        "version": "static-phase1",
        "last_synced": str(date(2025, 6, 1)),
        "status": "active",
        "note": "Phase 1 static snapshot. Live MCP connector scheduled for Phase 3.",
    },
    {
        "provider": "microsoft-learn",
        "name": "Microsoft Learn",
        "base_url": "https://learn.microsoft.com",
        "version": "static-phase1",
        "last_synced": str(date(2025, 6, 1)),
        "status": "active",
        "note": "Phase 1 static snapshot. Live MCP connector scheduled for Phase 3.",
    },
    {
        "provider": "kiu-docs",
        "name": "Kiu Internal Architecture Docs",
        "base_url": "https://github.com/hsaenzG/hazel-developer-insight-engine",
        "version": "0.1.0",
        "last_synced": str(date(2025, 6, 1)),
        "status": "active",
        "note": "Canonical architecture notes from the Obsidian vault.",
    },
]


@tool
def kiu_list_sources() -> str:
    """List all registered knowledge providers with their version and sync date.

    Use this tool to understand what sources back a Kiu response before trusting it,
    or to verify whether a source might be stale.

    Returns:
        JSON-serialisable ToolResult with the list of active providers.
    """
    cid = new_correlation_id()
    logger.info("kiu_list_sources: cid=%s", cid)

    result = ToolResult.ok(
        data={"sources": _SOURCES, "total": len(_SOURCES)},
        correlation_id=cid,
    )
    return result.model_dump_json()
