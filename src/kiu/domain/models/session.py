"""Domain model for an authenticated Kiu session."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Plan(StrEnum):
    FREE = "free"
    PRO = "pro"


class Session(BaseModel):
    """Represents a user session with plan and quota state."""

    session_id: str
    user_id: str
    plan: Plan = Plan.FREE
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Quota counters — reset per billing period
    queries_used: int = 0
    # Free-tier limits (phase 2 will make these configurable per plan)
    QUERY_LIMIT_FREE: int = Field(default=50, exclude=True)

    def has_quota(self) -> bool:
        if self.plan == Plan.PRO:
            return True
        return self.queries_used < self.QUERY_LIMIT_FREE

    def increment_usage(self) -> Session:
        return self.model_copy(update={"queries_used": self.queries_used + 1})
