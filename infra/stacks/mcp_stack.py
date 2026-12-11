"""McpStack — servidor MCP de Kiu en Amazon Bedrock AgentCore Runtime (ADR-017).

Expone las 5 herramientas de solo lectura de Kiu como servidor MCP remoto
(Streamable HTTP, `/mcp` en el puerto 8000). Los clientes MCP lo invocan con:

    POST https://bedrock-agentcore.<region>.amazonaws.com/runtimes/<arn codificado>/invocations?qualifier=DEFAULT
    Authorization: Bearer <access token de Cognito>

Autenticacion: JWT de Cognito, el mismo User Pool y app client que el sitio web,
asi que el token que obtiene un usuario al ingresar tambien sirve para MCP.

Las herramientas no llaman a Bedrock ni a otros servicios, por eso el rol del
Runtime no recibe permisos adicionales a los que agrega el constructo L2
(logs, X-Ray y lectura del asset de codigo).
"""

from __future__ import annotations

import os
import pathlib

import aws_cdk as cdk
import aws_cdk.aws_bedrockagentcore as agentcore
import aws_cdk.aws_cognito as cognito
from constructs import Construct

_REPO_ROOT = pathlib.Path(__file__).parent.parent.parent.resolve()

# Sesion MCP: se cierra a los 15 min sin uso y como maximo a la hora.
_SESSION_IDLE_TIMEOUT = cdk.Duration.minutes(15)
_SESSION_MAX_LIFETIME = cdk.Duration.hours(1)


def _runtime_package_dir() -> str:
    """Mismo paquete que el agente (`make build-runtime`); cambia solo el entrypoint."""
    path = pathlib.Path(os.environ.get("BUILD_RUNTIME_PKG") or _REPO_ROOT / "build/runtime_package")
    if not (path / "kiu").is_dir() or not (path / "mcp_main.py").is_file():
        raise FileNotFoundError(f"{path} no existe o esta incompleto. Ejecuta `make build-runtime`.")
    return str(path)


class McpStack(cdk.Stack):
    """AgentCore Runtime con protocolo MCP y autenticacion JWT de Cognito."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        user_pool: cognito.IUserPool,
        user_pool_client: cognito.IUserPoolClient,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.runtime = agentcore.Runtime(
            self,
            "McpRuntime",
            runtime_name="kiu_mcp",
            description="Servidor MCP de Kiu (5 herramientas de solo lectura).",
            agent_runtime_artifact=agentcore.AgentRuntimeArtifact.from_code_asset(
                path=_runtime_package_dir(),
                runtime=agentcore.AgentCoreRuntime.PYTHON_3_12,
                entrypoint=["mcp_main.py"],
                exclude=["**/__pycache__", "**/*.pyc"],
            ),
            protocol_configuration=agentcore.ProtocolType.MCP,
            # Solo tokens de Cognito emitidos al app client del sitio (kiu-web).
            authorizer_configuration=agentcore.RuntimeAuthorizerConfiguration.using_cognito(
                user_pool,
                [user_pool_client],
            ),
            lifecycle_configuration=agentcore.LifecycleConfiguration(
                idle_runtime_session_timeout=_SESSION_IDLE_TIMEOUT,
                max_lifetime=_SESSION_MAX_LIFETIME,
            ),
            environment_variables={"LOG_LEVEL": "INFO"},
        )

        # URL de invocacion: el ARN va codificado como un solo segmento de ruta
        # (arn:<partition>:bedrock-agentcore:<region>:<account>:runtime/<id>).
        encoded_arn = (
            f"arn%3A{self.partition}%3Abedrock-agentcore%3A{self.region}%3A{self.account}"
            f"%3Aruntime%2F{self.runtime.agent_runtime_id}"
        )
        self.mcp_url = (
            f"https://bedrock-agentcore.{self.region}.amazonaws.com/runtimes/"
            f"{encoded_arn}/invocations?qualifier=DEFAULT"
        )

        cdk.CfnOutput(self, "McpRuntimeArn", value=self.runtime.agent_runtime_arn)
        cdk.CfnOutput(
            self,
            "McpUrl",
            value=self.mcp_url,
            description="URL del servidor MCP. Enviar Authorization: Bearer <token de Cognito>.",
        )

