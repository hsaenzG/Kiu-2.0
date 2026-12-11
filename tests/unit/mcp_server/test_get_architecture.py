"""Unit tests for kiu_get_architecture tool."""

import json

from kiu.mcp_server.tools.get_architecture import kiu_get_architecture


def _parse(result: str) -> dict:
    return json.loads(result)


def test_known_project_returns_ok():
    data = _parse(kiu_get_architecture("kiu-2.0"))
    assert data["status"] == "ok"
    assert data["data"]["project"] == "kiu-2.0"


def test_project_alias_returns_ok():
    data = _parse(kiu_get_architecture("kiu"))
    assert data["status"] == "ok"


def test_unknown_project_returns_not_found():
    data = _parse(kiu_get_architecture("unknown-project-xyz"))
    assert data["status"] == "not_found"


def test_empty_project_returns_validation_error():
    data = _parse(kiu_get_architecture(""))
    assert data["status"] == "validation_error"


def test_result_includes_source():
    data = _parse(kiu_get_architecture("kiu-2.0"))
    assert len(data["sources"]) >= 1
    assert data["sources"][0]["provider"] == "kiu-docs"
