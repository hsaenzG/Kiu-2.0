"""Unit tests for tool authorization policy (ADR-005)."""

import pytest

from kiu.domain.policies.tool_policy import PolicyViolation, assert_tool_allowed


@pytest.mark.parametrize(
    "tool_name",
    [
        "kiu_search_knowledge",
        "kiu_get_architecture",
        "kiu_explain_service",
        "kiu_validate_plan",
        "kiu_list_sources",
        "kiu_web_search",
    ],
)
def test_read_tools_are_allowed(tool_name: str):
    # Should not raise
    assert_tool_allowed(tool_name)


def test_unknown_tool_raises():
    with pytest.raises(PolicyViolation, match="Unknown tool"):
        assert_tool_allowed("kiu_delete_everything")


def test_policy_violation_message_contains_tool_name():
    with pytest.raises(PolicyViolation) as exc_info:
        assert_tool_allowed("not_a_real_tool")
    assert "not_a_real_tool" in str(exc_info.value)
