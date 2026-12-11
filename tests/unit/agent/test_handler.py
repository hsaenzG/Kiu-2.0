"""Unit tests para el Lambda handler y sus helpers."""

from __future__ import annotations

import json
import os
import unittest.mock as mock

import pytest

os.environ.setdefault("KIU_SESSIONS_TABLE", "kiu-sessions")
os.environ.setdefault("KIU_MODEL_ID", "amazon.nova-lite-v1:0")
os.environ.setdefault("POWERTOOLS_SERVICE_NAME", "kiu-agent")
os.environ.setdefault("POWERTOOLS_TRACE_DISABLED", "true")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

from kiu.agent.handler import _extract_message, _extract_user_id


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


# ---------------------------------------------------------------------------
# _extract_user_id
# ---------------------------------------------------------------------------

class TestExtractUserId:
    def test_jwt_sub_from_api_gateway(self):
        event = {
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {"sub": "cognito-abc-123"}}
                }
            }
        }
        assert _extract_user_id(event) == "cognito-abc-123"

    def test_cognito_username_fallback(self):
        event = {
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {"cognito:username": "hazel"}}
                }
            }
        }
        assert _extract_user_id(event) == "hazel"

    def test_direct_invocation_user_id(self):
        event = {"user_id": "dev-user", "message": "hola"}
        assert _extract_user_id(event) == "dev-user"

    def test_anonymous_fallback(self):
        assert _extract_user_id({}) == "anonymous"

    def test_malformed_jwt_context_falls_back(self):
        event = {"requestContext": {"authorizer": {}}}
        assert _extract_user_id(event) == "anonymous"

    def test_jwt_takes_priority_over_body_user_id(self):
        """El JWT tiene prioridad sobre user_id del body."""
        event = {
            "user_id": "attacker-id",
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {"sub": "real-cognito-id"}}
                }
            },
        }
        assert _extract_user_id(event) == "real-cognito-id"


# ---------------------------------------------------------------------------
# _extract_message
# ---------------------------------------------------------------------------

class TestExtractMessage:
    def test_body_as_json_string(self):
        event = {"body": json.dumps({"message": "  Hola mundo  "})}
        assert _extract_message(event) == "Hola mundo"

    def test_direct_message_field(self):
        event = {"message": "Hola directo"}
        assert _extract_message(event) == "Hola directo"

    def test_empty_body_string(self):
        event = {"body": json.dumps({"message": ""})}
        assert _extract_message(event) == ""

    def test_invalid_json_body_returns_empty(self):
        event = {"body": "not json"}
        assert _extract_message(event) == ""

    def test_missing_message_in_body(self):
        event = {"body": json.dumps({"other_field": "value"})}
        assert _extract_message(event) == ""

    def test_empty_event_returns_empty(self):
        assert _extract_message({}) == ""


# ---------------------------------------------------------------------------
# handler (con mocks de session_repository y agente)
# ---------------------------------------------------------------------------

class TestHandler:
    @pytest.fixture(autouse=True)
    def _patch_dependencies(self):
        """Parchea DynamoDB y el agente para tests unitarios del handler."""
        from kiu.domain.models.session import Plan, Session

        fake_session = Session(
            session_id="test-sid",
            user_id="test-uid",
            plan=Plan.FREE,
            queries_used=0,
        )

        with (
            mock.patch(
                "kiu.agent.handler.session_repository.load_or_create",
                return_value=fake_session,
            ) as self.mock_load,
            mock.patch(
                "kiu.agent.handler.session_repository.increment_and_persist",
                return_value=fake_session.increment_usage(),
            ) as self.mock_increment,
            mock.patch(
                "kiu.agent.handler.get_agent"
            ) as self.mock_get_agent,
        ):
            self.fake_session = fake_session
            self.mock_agent = mock.MagicMock()
            self.mock_get_agent.return_value = self.mock_agent
            yield

    def test_successful_invocation_returns_200(self):
        from kiu.agent.handler import handler

        self.mock_agent.return_value = "Respuesta del agente"
        event = {"user_id": "uid", "message": "¿Qué es DynamoDB?"}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert "response" in body
        assert "correlation_id" in body

    def test_missing_message_returns_400(self):
        from kiu.agent.handler import handler

        event = {"user_id": "uid", "message": ""}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 400
        assert "message" in json.loads(result["body"])["error"].lower()

    def test_quota_exceeded_returns_429(self):
        from kiu.agent.handler import handler
        from kiu.domain.models.session import Plan, Session

        exhausted_session = Session(
            session_id="s", user_id="u", plan=Plan.FREE, queries_used=50
        )
        self.mock_load.return_value = exhausted_session

        event = {"user_id": "u", "message": "pregunta"}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 429
        self.mock_increment.assert_not_called()  # no incrementar si no paso la cuota

    def test_agent_exception_returns_500(self):
        from kiu.agent.handler import handler

        self.mock_agent.side_effect = RuntimeError("Bedrock timeout")
        event = {"user_id": "uid", "message": "pregunta"}
        result = handler(event, _make_lambda_context())

        assert result["statusCode"] == 500
        assert "RuntimeError" in json.loads(result["body"])["error"]

    def test_increment_called_on_success(self):
        from kiu.agent.handler import handler

        self.mock_agent.return_value = "ok"
        event = {"user_id": "uid", "message": "hola"}
        handler(event, _make_lambda_context())

        self.mock_increment.assert_called_once_with(self.fake_session)

    def test_increment_not_called_on_agent_error(self):
        from kiu.agent.handler import handler

        self.mock_agent.side_effect = ValueError("error")
        event = {"user_id": "uid", "message": "hola"}
        handler(event, _make_lambda_context())

        self.mock_increment.assert_not_called()

    def test_jwt_user_id_used_for_session(self):
        from kiu.agent.handler import handler

        self.mock_agent.return_value = "ok"
        event = {
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {"sub": "jwt-sub-999"}}
                }
            },
            "message": "hola",
        }
        handler(event, _make_lambda_context())

        call_kwargs = self.mock_load.call_args
        assert call_kwargs.kwargs["user_id"] == "jwt-sub-999"
