"""Quota enforcement policy based on user plan."""

from __future__ import annotations

from kiu.domain.models.session import Session
from kiu.domain.policies.tool_policy import PolicyViolation


def assert_quota_available(session: Session) -> None:
    """Raise PolicyViolation if the session has exhausted its plan quota."""
    if not session.has_quota():
        raise PolicyViolation(
            f"Query limit reached for plan '{session.plan.value}'. "
            "Upgrade to Pro for higher limits."
        )
