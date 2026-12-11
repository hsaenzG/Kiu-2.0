"""Domain models for tool invocation results."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ToolStatus(StrEnum):
    OK = "ok"
    VALIDATION_ERROR = "validation_error"
    AUTHORIZATION_ERROR = "authorization_error"
    PROVIDER_ERROR = "provider_error"
    TIMEOUT = "timeout"
    NOT_FOUND = "not_found"


class SourceRef(BaseModel):
    """A traceable reference to the origin of a piece of knowledge."""

    provider: str = Field(description="e.g. 'aws-docs', 'google-cloud', 'microsoft-learn'")
    url: str
    title: str
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ToolResult(BaseModel):
    """Uniform response envelope for every Kiu MCP tool."""

    status: ToolStatus
    data: Any | None = None
    sources: list[SourceRef] = Field(default_factory=list)
    correlation_id: str
    latency_ms: float | None = None
    error_message: str | None = None

    @classmethod
    def ok(
        cls,
        data: Any,
        correlation_id: str,
        sources: list[SourceRef] | None = None,
        latency_ms: float | None = None,
    ) -> ToolResult:
        return cls(
            status=ToolStatus.OK,
            data=data,
            sources=sources or [],
            correlation_id=correlation_id,
            latency_ms=latency_ms,
        )

    @classmethod
    def error(
        cls,
        status: ToolStatus,
        message: str,
        correlation_id: str,
    ) -> ToolResult:
        return cls(
            status=status,
            error_message=message,
            correlation_id=correlation_id,
        )
