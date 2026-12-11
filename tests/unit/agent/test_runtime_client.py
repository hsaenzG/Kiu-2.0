"""Unit tests para el cliente de AgentCore Runtime y el entrypoint del Runtime."""

from __future__ import annotations

import io
import json
import unittest.mock as mock

import pytest

from kiu.agent import runtime_client

ARN = "arn:aws:bedrock-agentcore:us-east-1:123456789012:runtime/kiu_agent-abc"


class TestDeriveRuntimeSessionId:
    def test_meets_minimum_length(self):
        # AgentCore exige al menos 33 caracteres.
        assert len(runtime_client.derive_runtime_session_id("u", "c" * 8)) >= 33

    def test_is_deterministic(self):
        a = runtime_client.derive_runtime_session_id("user-1", "conv-0001")
        b = runtime_client.derive_runtime_session_id("user-1", "conv-0001")
        assert a == b

    def test_same_conversation_id_for_two_users_gives_different_sessions(self):
        """Aislamiento: un usuario no puede apuntar al microVM de otro."""
        a = runtime_client.derive_runtime_session_id("user-1", "conv-0001")
        b = runtime_client.derive_runtime_session_id("user-2", "conv-0001")
        assert a != b

    def test_different_conversations_give_different_sessions(self):
        a = runtime_client.derive_runtime_session_id("user-1", "conv-0001")
        b = runtime_client.derive_runtime_session_id("user-1", "conv-0002")
        assert a != b

    def test_separator_prevents_boundary_collisions(self):
        a = runtime_client.derive_runtime_session_id("ab", "c-123456")
        b = runtime_client.derive_runtime_session_id("a", "bc-123456")
        assert a != b


class TestIsValidConversationId:
    @pytest.mark.parametrize("value", ["11111111-2222-3333-4444-555555555555", "abcdefgh", "A1-b2-C3-d4"])
    def test_valid(self, value):
        assert runtime_client.is_valid_conversation_id(value)

    @pytest.mark.parametrize(
        "value", ["", "short", "../../etc/passwd", "a b c d e f g h", "x" * 65, "id;drop table", None, 123]
    )
    def test_invalid(self, value):
        assert not runtime_client.is_valid_conversation_id(value)


class TestInvokeAgent:
    @pytest.fixture(autouse=True)
    def _env(self, monkeypatch):
        monkeypatch.setenv("KIU_AGENT_RUNTIME_ARN", ARN)
        monkeypatch.setattr(runtime_client, "_client", None)

    def _client_returning(self, payload: bytes):
        client = mock.MagicMock()
        client.invoke_agent_runtime.return_value = {"response": io.BytesIO(payload)}
        return client

    def test_returns_response_text_and_sends_derived_session(self):
        client = self._client_returning(json.dumps({"response": "hola"}).encode())
        with mock.patch.object(runtime_client, "_runtime_client", return_value=client):
            text = runtime_client.invoke_agent("user-1", "conv-0001", "¿Qué es S3?")

        assert text == "hola"
        kwargs = client.invoke_agent_runtime.call_args.kwargs
        assert kwargs["agentRuntimeArn"] == ARN
        assert kwargs["runtimeSessionId"] == runtime_client.derive_runtime_session_id("user-1", "conv-0001")
        assert json.loads(kwargs["payload"]) == {"message": "¿Qué es S3?"}

    def test_error_payload_raises(self):
        client = self._client_returning(json.dumps({"error": "boom"}).encode())
        with (
            mock.patch.object(runtime_client, "_runtime_client", return_value=client),
            pytest.raises(runtime_client.AgentRuntimeError),
        ):
            runtime_client.invoke_agent("u", "conv-0001", "hola")

    def test_non_json_payload_raises(self):
        client = self._client_returning(b"<html>")
        with (
            mock.patch.object(runtime_client, "_runtime_client", return_value=client),
            pytest.raises(runtime_client.AgentRuntimeError),
        ):
            runtime_client.invoke_agent("u", "conv-0001", "hola")

    def test_client_is_built_once_with_timeouts(self):
        with mock.patch.object(runtime_client.boto3, "client") as factory:
            first = runtime_client._runtime_client()
            second = runtime_client._runtime_client()

        assert first is second
        factory.assert_called_once()
        assert factory.call_args.args[0] == "bedrock-agentcore"


class TestRuntimeApp:
    def test_entrypoint_returns_agent_answer(self):
        from kiu.agent import runtime_app

        agent = mock.MagicMock(return_value="respuesta")
        with mock.patch.object(runtime_app, "get_agent", return_value=agent):
            out = runtime_app.invoke({"message": "  hola  "})

        agent.assert_called_once_with("hola")
        assert out == {"response": "respuesta"}

    def test_entrypoint_rejects_empty_message(self):
        from kiu.agent import runtime_app

        with mock.patch.object(runtime_app, "get_agent") as get_agent:
            out = runtime_app.invoke({"message": "   "})

        assert "error" in out
        get_agent.assert_not_called()
