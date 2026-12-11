"""Unit tests for kiu_list_sources tool."""

import json

from kiu.mcp_server.tools.list_sources import kiu_list_sources


def _parse(result: str) -> dict:
    return json.loads(result)


def test_returns_ok():
    data = _parse(kiu_list_sources())
    assert data["status"] == "ok"


def test_returns_at_least_three_sources():
    data = _parse(kiu_list_sources())
    assert data["data"]["total"] >= 3


def test_all_sources_have_required_fields():
    data = _parse(kiu_list_sources())
    for source in data["data"]["sources"]:
        assert "provider" in source
        assert "last_synced" in source
        assert "status" in source


def test_has_correlation_id():
    data = _parse(kiu_list_sources())
    assert "correlation_id" in data
