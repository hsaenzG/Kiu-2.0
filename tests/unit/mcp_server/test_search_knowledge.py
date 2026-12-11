"""Unit tests for kiu_search_knowledge tool."""

import json

from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge


def _parse(result: str) -> dict:
    return json.loads(result)


def test_dynamodb_query_returns_results():
    raw = kiu_search_knowledge("dynamodb")
    data = _parse(raw)
    assert data["status"] == "ok"
    assert len(data["data"]) >= 1
    assert any("DynamoDB" in item["text"] for item in data["data"])


def test_lambda_query_returns_results():
    raw = kiu_search_knowledge("lambda")
    data = _parse(raw)
    assert data["status"] == "ok"


def test_unknown_query_returns_not_found():
    raw = kiu_search_knowledge("zxcvbnm_does_not_exist_12345")
    data = _parse(raw)
    assert data["status"] == "not_found"


def test_provider_filter_limits_results():
    raw = kiu_search_knowledge("serverless", provider="google-cloud")
    data = _parse(raw)
    if data["status"] == "ok":
        for src in data["sources"]:
            assert src["provider"] == "google-cloud"


def test_max_results_respected():
    raw = kiu_search_knowledge("lambda", max_results=1)
    data = _parse(raw)
    if data["status"] == "ok":
        assert len(data["data"]) <= 1


def test_empty_query_returns_validation_error():
    raw = kiu_search_knowledge("")
    data = _parse(raw)
    assert data["status"] == "validation_error"


def test_too_long_query_returns_validation_error():
    raw = kiu_search_knowledge("x" * 1000)
    data = _parse(raw)
    assert data["status"] == "validation_error"


def test_result_has_correlation_id():
    raw = kiu_search_knowledge("bedrock")
    data = _parse(raw)
    assert "correlation_id" in data
    assert len(data["correlation_id"]) == 36  # UUID format


def test_sources_have_required_fields():
    raw = kiu_search_knowledge("bedrock")
    data = _parse(raw)
    for src in data.get("sources", []):
        assert "provider" in src
        assert "url" in src
        assert "title" in src


def test_unknown_service_with_generic_words_returns_no_results():
    """Regresion: "serverless" no debe traer Lambda ni Cloud Functions para Aurora."""
    import json

    from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
    out = json.loads(kiu_search_knowledge(query="Aurora PostgreSQL Serverless"))
    assert out["status"] == "not_found"
    assert "kiu_docs_search" in out["error_message"]
def test_specific_keywords_still_match_as_whole_words():
    import json

    from kiu.mcp_server.tools.search_knowledge import kiu_search_knowledge
    assert json.loads(kiu_search_knowledge(query="Que es Lambda serverless?"))["status"] == "ok"
    assert json.loads(kiu_search_knowledge(query="bucket de S3"))["status"] == "ok"
    # "s3" no debe coincidir dentro de otra palabra
    assert json.loads(kiu_search_knowledge(query="cs3000 modelo"))["status"] == "not_found"
