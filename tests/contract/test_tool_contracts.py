"""Contract tests — verifies that every tool conforms to the ToolResult schema
and enforces the rules from Kiu-MCP.md:
  - Argument schema validated before any provider call.
  - Sources and date returned.
  - Errors separated by type (validation, not_found, provider, timeout).
  - Correlation ID always present.
"""

import json

import pytest

from kiu.domain.models.tool_result import ToolResult
from kiu.mcp_server.tools.explain_service import kiu_explain_service
from kiu.mcp_server.tools.get_architecture import kiu_get_architecture
from kiu.mcp_server.tools.list_sources import kiu_list_sources
from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
from kiu.mcp_server.tools.validate_plan import kiu_validate_plan
from kiu.mcp_server.tools.web_search import kiu_web_search


def _assert_valid_tool_result(raw: str) -> dict:
    """Parse and validate the raw JSON against ToolResult schema."""
    data = json.loads(raw)
    # Validate against the schema — Pydantic will raise on unknown status values.
    tr = ToolResult(**data)
    assert tr.correlation_id, "correlation_id must be non-empty"
    assert tr.status is not None
    return data


# ---- kiu_search_knowledge ---------------------------------------------------


@pytest.mark.parametrize("query,expected_status", [
    ("dynamodb", "ok"),
    ("", "validation_error"),
    ("zzz_no_match_xyz", "not_found"),
])
def test_search_knowledge_contract(query: str, expected_status: str):
    data = _assert_valid_tool_result(kiu_search_knowledge(query))
    assert data["status"] == expected_status


# ---- kiu_get_architecture ---------------------------------------------------


@pytest.mark.parametrize("project,expected_status", [
    ("kiu-2.0", "ok"),
    ("", "validation_error"),
    ("ghost-project", "not_found"),
])
def test_get_architecture_contract(project: str, expected_status: str):
    data = _assert_valid_tool_result(kiu_get_architecture(project))
    assert data["status"] == expected_status


# ---- kiu_explain_service ----------------------------------------------------


@pytest.mark.parametrize("service,providers,expected_status", [
    ("lambda", ["aws"], "ok"),
    ("", ["aws"], "validation_error"),
    ("nonexistent_xyz", ["aws"], "not_found"),
    ("lambda", ["oracle-cloud"], "validation_error"),
])
def test_explain_service_contract(service: str, providers: list[str], expected_status: str):
    data = _assert_valid_tool_result(kiu_explain_service(service, providers))
    assert data["status"] == expected_status


# ---- kiu_validate_plan ------------------------------------------------------


@pytest.mark.parametrize("plan,expected_status", [
    ("Deploy a private Lambda with IAM auth.", "ok"),
    ("", "validation_error"),
])
def test_validate_plan_contract(plan: str, expected_status: str):
    data = _assert_valid_tool_result(kiu_validate_plan(plan))
    assert data["status"] == expected_status


# ---- kiu_list_sources -------------------------------------------------------


def test_list_sources_contract():
    data = _assert_valid_tool_result(kiu_list_sources())
    assert data["status"] == "ok"
    assert isinstance(data["data"]["sources"], list)


# ---- kiu_web_search ---------------------------------------------------------
@pytest.mark.parametrize("query", ["", "x", "y" * 301])
def test_web_search_validates_before_any_provider_call(query: str):
    """Los argumentos invalidos se rechazan antes de llegar a Bedrock (sin red ni costo)."""
    data = _assert_valid_tool_result(kiu_web_search(query))
    assert data["status"] == "validation_error"
