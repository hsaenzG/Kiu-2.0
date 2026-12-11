"""McpStack — servidor MCP de Kiu en Amazon Bedrock AgentCore Runtime (ADR-017).

Expone las 7 herramientas de solo lectura de Kiu como servidor MCP remoto
(Streamable HTTP, `/mcp` en el puerto 8000). Los clientes MCP lo invocan con:

    POST https://bedrock-agentcore.<region>.amazonaws.com/runtimes/<arn codificado>/invocations?qualifier=DEFAULT
    Authorization: Bearer <access token de Cognito>

Autenticacion: JWT de Cognito, el mismo User Pool y app client que el sitio web,
asi que el token que obtiene un usuario al ingresar tambien sirve para MCP.

Las herramientas no llaman a Bedrock. Las de documentacion (`kiu_docs_*`, ADR-021) salen a
los servidores MCP publicos de AWS, Azure y Google; para Google el rol solo puede leer el
secreto con la API key (y su CMK). Sin ese permiso, Google Cloud responde "no disponible".
"""

from __future__ import annotations

import os
import pathlib

import aws_cdk as cdk
import aws_cdk.aws_bedrockagentcore as agentcore
import aws_cdk.aws_cognito as cognito
import aws_cdk.aws_iam as iam
import aws_cdk.aws_kms as kms
import aws_cdk.aws_secretsmanager as secretsmanager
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
        google_docs_secret: secretsmanager.ISecret,
        google_docs_key: kms.IKey,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.runtime = agentcore.Runtime(
            self,
            "McpRuntime",
            runtime_name="kiu_mcp",
            description="Servidor MCP de Kiu (7 herramientas de solo lectura).",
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
            environment_variables={
                "LOG_LEVEL": "INFO",
                "KIU_GOOGLE_DOCS_SECRET_ARN": google_docs_secret.secret_arn,
            },
        )

        # Solo lectura de ESTE secreto y uso de SU CMK a traves de Secrets Manager. Sin wildcards.
        # No se usa `grant_read`: modificaria la politica de la CMK (en KiuAgent) y crearia una
        # dependencia circular entre stacks. La politica por defecto de la CMK delega en IAM.
        self.runtime.add_to_role_policy(
            iam.PolicyStatement(
                sid="GoogleDocsApiKeyRead",
                effect=iam.Effect.ALLOW,
                actions=["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"],
                resources=[google_docs_secret.secret_arn],
            )
        )
        self.runtime.add_to_role_policy(
            iam.PolicyStatement(
                sid="GoogleDocsApiKeyDecrypt",
                effect=iam.Effect.ALLOW,
                actions=["kms:Decrypt"],
                resources=[google_docs_key.key_arn],
                conditions={"StringEquals": {"kms:ViaService": f"secretsmanager.{self.region}.amazonaws.com"}},
            )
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

