"""Unit tests for kiu_explain_service tool."""

import json

from kiu.mcp_server.tools.explain_service import kiu_explain_service


def _parse(result: str) -> dict:
    return json.loads(result)


def test_lambda_on_aws_returns_ok():
    data = _parse(kiu_explain_service("lambda", ["aws"]))
    assert data["status"] == "ok"
    assert data["data"]["explanations"][0]["provider"] == "aws"


def test_multicloud_comparison():
    data = _parse(kiu_explain_service("lambda", ["aws", "google-cloud", "microsoft-learn"]))
    assert data["status"] == "ok"
    providers = {e["provider"] for e in data["data"]["explanations"]}
    assert "aws" in providers


def test_unknown_service_returns_not_found():
    data = _parse(kiu_explain_service("nonexistent_service_xyz", ["aws"]))
    assert data["status"] == "not_found"


def test_unknown_provider_returns_validation_error():
    data = _parse(kiu_explain_service("lambda", ["oracle-cloud"]))
    assert data["status"] == "validation_error"


def test_empty_service_returns_validation_error():
    data = _parse(kiu_explain_service("", ["aws"]))
    assert data["status"] == "validation_error"


def test_sources_match_providers():
    data = _parse(kiu_explain_service("dynamodb", ["aws"]))
    if data["status"] == "ok":
        for src in data["sources"]:
            assert src["provider"] == "aws"
