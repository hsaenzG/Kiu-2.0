"""Unit tests for quota enforcement policy."""

import pytest

from kiu.domain.models.session import Plan, Session
from kiu.domain.policies.quota_policy import assert_quota_available
from kiu.domain.policies.tool_policy import PolicyViolation


def test_free_user_within_quota_passes():
    s = Session(session_id="s1", user_id="u1", plan=Plan.FREE, queries_used=0)
    assert_quota_available(s)  # must not raise


def test_free_user_over_quota_raises():
    s = Session(session_id="s1", user_id="u1", plan=Plan.FREE, queries_used=50)
    with pytest.raises(PolicyViolation, match="Query limit reached"):
        assert_quota_available(s)


def test_pro_user_always_passes():
    s = Session(session_id="s1", user_id="u1", plan=Plan.PRO, queries_used=10_000)
    assert_quota_available(s)  # must not raise
