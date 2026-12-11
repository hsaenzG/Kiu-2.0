"""Unit tests para la Lambda proxy hacia AgentCore Runtime."""

from __future__ import annotations

import json
import os
import unittest.mock as mock

import pytest

os.environ.setdefault("KIU_SESSIONS_TABLE", "kiu-sessions")
os.environ.setdefault("KIU_AGENT_RUNTIME_ARN", "arn:aws:bedrock-agentcore:us-east-1:123456789012:runtime/kiu")
os.environ.setdefault("POWERTOOLS_SERVICE_NAME", "kiu-agent")
os.environ.setdefault("POWERTOOLS_TRACE_DISABLED", "true")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

from kiu.agent.handler import _extract_conversation_id, _extract_message, _extract_user_id

CONVERSATION = "11111111-2222-3333-4444-555555555555"


def _make_lambda_context() -> mock.MagicMock:
    """Crea un mock de LambdaContext compatible con Lambda Powertools."""
    ctx = mock.MagicMock()
    ctx.function_name = "kiu-agent"
    ctx.function_version = "$LATEST"
    ctx.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:kiu-agent"
    ctx.memory_limit_in_mb = "512"
    ctx.aws_request_id = "test-request-id"
    ctx.log_group_name = "/kiu/agent"
    ctx.log_stream_name = "test-stream"
    ctx.get_remaining_time_in_millis = mock.MagicMock(return_value=60_000)
    return ctx


def _jwt_event(sub: str, body: dict) -> dict:
    return {
        "requestContext": {"authorizer": {"jwt": {"claims": {"sub": sub}}}},
        "body": json.dumps(body),
    }


# ---------------------------------------------------------------------------
# _extract_user_id
# ---------------------------------------------------------------------------


class TestExtractUserId:
    def test_jwt_sub_from_api_gateway(self):
        event = {"requestContext": {"authorizer": {"jwt": {"claims": {"sub": "cognito-abc-123"}}}}}
        assert _extract_user_id(event) == "cognito-abc-123"

    def test_cognito_username_fallback(self):
        event = {"requestContext": {"authorizer": {"jwt": {"claims": {"cognito:username": "hazel"}}}}}
        assert _extract_user_id(event) == "hazel"

    def test_direct_invocation_user_id(self):
        assert _extract_user_id({"user_id": "dev-user", "message": "hola"}) == "dev-user"

    def test_anonymous_fallback(self):
        assert _extract_user_id({}) == "anonymous"

    def test_malformed_jwt_context_falls_back(self):
        assert _extract_user_id({"requestContext": {"authorizer": {}}}) == "anonymous"

    def test_jwt_takes_priority_over_user_id_in_event(self):
        event = {
            "user_id": "attacker-id",
            "requestContext": {"authorizer": {"jwt": {"claims": {"sub": "real-cognito-id"}}}},
        }
        assert _extract_user_id(event) == "real-cognito-id"

    def test_user_id_inside_api_gateway_body_is_ignored(self):
        event = _jwt_event("real-id", {"user_id": "attacker-id", "message": "hola"})
        assert _extract_user_id(event) == "real-id"


# ---------------------------------------------------------------------------
# _extract_message / _extract_conversation_id
# ---------------------------------------------------------------------------


class TestExtractMessage:
    def test_body_as_json_string(self):
        assert _extract_message({"body": json.dumps({"message": "  Hola mundo  "})}) == "Hola mundo"

    def test_direct_message_field(self):
        assert _extract_message({"message": "Hola directo"}) == "Hola directo"

    def test_empty_body_string(self):
        assert _extract_message({"body": json.dumps({"message": ""})}) == ""

    def test_invalid_json_body_returns_empty(self):
        assert _extract_message({"body": "not json"}) == ""

    def test_missing_message_in_body(self):
        assert _extract_message({"body": json.dumps({"other_field": "value"})}) == ""

    def test_json_body_that_is_not_an_object(self):
        assert _extract_message({"body": json.dumps(["x"])}) == ""

    def test_empty_event_returns_empty(self):
        assert _extract_message({}) == ""


class TestExtractConversationId:
    def test_from_api_gateway_body(self):
        assert _extract_conversation_id({"body": json.dumps({"session_id": CONVERSATION})}) == CONVERSATION

    def test_from_direct_event(self):
        assert _extract_conversation_id({"session_id": CONVERSATION}) == CONVERSATION

    def test_missing_returns_none(self):
        assert _extract_conversation_id({"body": json.dumps({"message": "x"})}) is None


# ---------------------------------------------------------------------------
# handler (con mocks de session_repository y runtime_client)
# ---------------------------------------------------------------------------


class TestHandler:
    @pytest.fixture(autouse=True)
    def _patch_dependencies(self):
        """Parchea DynamoDB y el Runtime para tests unitarios del handler."""
        from kiu.domain.models.session import Plan, Session

        fake_session = Session(session_id="user#u", user_id="u", plan=Plan.FREE, queries_used=0)

        with (
            mock.patch(
                "kiu.agent.handler.session_repository.load_or_create",
                return_value=fake_session,
            ) as self.mock_load,
            mock.patch(
                "kiu.agent.handler.session_repository.increment_and_persist",
                return_value=fake_session.increment_usage(),
            ) as self.mock_increment,
            mock.patch("kiu.agent.handler.runtime_client.invoke_agent") as self.mock_invoke,
        ):
            self.fake_session = fake_session
            self.mock_invoke.return_value = "ok"
            yield

    def test_successful_invocation_returns_200(self):
        from kiu.agent.handler import handler

        self.mock_invoke.return_value = "Respuesta del agente"
        event = {"user_id": "uid", "message": "¿Qué es DynamoDB?", "session_id": CONVERSATION}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["response"] == "Respuesta del agente"
        assert body["session_id"] == CONVERSATION
        assert "correlation_id" in body

    def test_new_conversation_id_is_generated_and_returned(self):
        from kiu.agent.handler import handler

        result = handler({"user_id": "uid", "message": "hola"}, _make_lambda_context())

        body = json.loads(result["body"])
        assert result["statusCode"] == 200
        assert len(body["session_id"]) == 36
        assert self.mock_invoke.call_args.kwargs["conversation_id"] == body["session_id"]

    def test_invalid_conversation_id_returns_400(self):
        from kiu.agent.handler import handler

        event = {"user_id": "uid", "message": "hola", "session_id": "../../etc/passwd"}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 400
        assert "session_id" in json.loads(result["body"])["error"]
        self.mock_invoke.assert_not_called()

    def test_missing_message_returns_400(self):
        from kiu.agent.handler import handler

        result = handler({"user_id": "uid", "message": ""}, _make_lambda_context())

        assert result["statusCode"] == 400
        assert "message" in json.loads(result["body"])["error"].lower()
        self.mock_invoke.assert_not_called()

    def test_quota_exceeded_returns_429(self):
        from kiu.agent.handler import handler
        from kiu.domain.models.session import Plan, Session

        self.mock_load.return_value = Session(
            session_id="user#u", user_id="u", plan=Plan.FREE, queries_used=50
        )

        result = handler({"user_id": "u", "message": "pregunta"}, _make_lambda_context())

        assert result["statusCode"] == 429
        self.mock_invoke.assert_not_called()
        self.mock_increment.assert_not_called()

    def test_runtime_exception_returns_500(self):
        from kiu.agent.handler import handler

        self.mock_invoke.side_effect = RuntimeError("Runtime timeout")
        result = handler({"user_id": "uid", "message": "pregunta"}, _make_lambda_context())

        assert result["statusCode"] == 500
        assert "RuntimeError" in json.loads(result["body"])["error"]

    def test_increment_called_on_success(self):
        from kiu.agent.handler import handler

        handler({"user_id": "uid", "message": "hola"}, _make_lambda_context())

        self.mock_increment.assert_called_once_with(self.fake_session)

    def test_increment_not_called_on_runtime_error(self):
        from kiu.agent.handler import handler

        self.mock_invoke.side_effect = ValueError("error")
        handler({"user_id": "uid", "message": "hola"}, _make_lambda_context())

        self.mock_increment.assert_not_called()

    def test_quota_is_per_user_not_per_conversation(self):
        from kiu.agent.handler import handler

        for conv in ("aaaaaaaa-1111", "bbbbbbbb-2222"):
            handler(
                _jwt_event("jwt-sub-999", {"message": "hola", "session_id": conv}),
                _make_lambda_context(),
            )

        keys = [c.kwargs["session_id"] for c in self.mock_load.call_args_list]
        assert keys == ["user#jwt-sub-999", "user#jwt-sub-999"]

    def test_jwt_identity_is_used_and_body_user_id_ignored(self):
        from kiu.agent.handler import handler

        event = _jwt_event(
            "jwt-sub-999", {"message": "hola", "session_id": CONVERSATION, "user_id": "attacker"}
        )
        handler(event, _make_lambda_context())

        assert self.mock_load.call_args.kwargs["user_id"] == "jwt-sub-999"
        assert self.mock_invoke.call_args.kwargs == {
            "user_id": "jwt-sub-999",
            "conversation_id": CONVERSATION,
            "message": "hola",
        }
