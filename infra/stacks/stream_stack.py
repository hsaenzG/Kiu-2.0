"""StreamStack: API Gateway REST + Lambda Node con response streaming (ADR-020).

Navegador (SSE via fetch) -> API REST (autorizador Cognito, ID token) -> Lambda Node
(streaming) -> AgentCore Runtime. La Lambda aplica la cuota por usuario y re-emite solo
los eventos permitidos del contrato SSE (delta, tool, done, error).

El API HTTP anterior (KiuAuth + Lambda Python) no soporta streaming y queda como
legado hasta que el sitio migre por completo.
"""
from __future__ import annotations

import os
from pathlib import Path

import aws_cdk as cdk
import aws_cdk.aws_apigateway as apigw
import aws_cdk.aws_cognito as cognito
import aws_cdk.aws_dynamodb as dynamodb
import aws_cdk.aws_iam as iam
import aws_cdk.aws_lambda as lambda_
import aws_cdk.aws_logs as logs
from constructs import Construct

from kiu.domain.models.session import Session

_DEV_ORIGINS = ["http://localhost:5173", "http://localhost:3000"]
_REPO_ROOT = Path(__file__).resolve().parents[2]
_STREAM_TIMEOUT = cdk.Duration.seconds(120)


class StreamStack(cdk.Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        user_pool: cognito.IUserPool,
        sessions_table: dynamodb.ITable,
        runtime,  # agentcore.Runtime del agente
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        extra = self.node.try_get_context("web_origins") or []
        origins = [*_DEV_ORIGINS, *extra]

        dist = os.environ.get("BUILD_STREAM_PKG") or str(_REPO_ROOT / "services/chat-stream/dist")
        if not (Path(dist) / "index.mjs").exists():
            raise RuntimeError(f"Falta {dist}/index.mjs. Ejecuta `make build-stream` antes de synth/deploy.")

        log_group = logs.LogGroup(
            self,
            "ChatStreamLogs",
            log_group_name="/kiu/chat-stream",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )

        self.fn = lambda_.Function(
            self,
            "ChatStreamFn",
            function_name="kiu-chat-stream",
            runtime=lambda_.Runtime.NODEJS_22_X,
            architecture=lambda_.Architecture.ARM_64,
            handler="index.handler",
            code=lambda_.Code.from_asset(dist),
            memory_size=256,
            timeout=_STREAM_TIMEOUT,
            log_group=log_group,
            environment={
                "KIU_SESSIONS_TABLE": sessions_table.table_name,
                "KIU_AGENT_RUNTIME_ARN": runtime.agent_runtime_arn,
                # Una sola fuente del limite: el modelo de dominio Python.
                "KIU_FREE_QUERY_LIMIT": str(Session.model_fields["QUERY_LIMIT_FREE"].default),
                "KIU_ALLOWED_ORIGINS": ",".join(origins),
            },
        )
        # Minimo privilegio: solo UpdateItem (reserva/reembolso) sobre la tabla de sesiones.
        self.fn.add_to_role_policy(
            iam.PolicyStatement(
                sid="QuotaCounter",
                actions=["dynamodb:UpdateItem"],
                resources=[sessions_table.table_arn],
            )
        )
        runtime.grant_invoke_runtime(self.fn)

        # -------------------------------------------------------------------
        # API REST con streaming
        # -------------------------------------------------------------------
        access_logs = logs.LogGroup(
            self,
            "StreamApiAccessLogs",
            log_group_name="/kiu/stream-api-access",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )
        self.api = apigw.RestApi(
            self,
            "KiuStreamApi",
            rest_api_name="kiu-stream-api",
            description="API REST de Kiu con respuestas en streaming (SSE).",
            endpoint_types=[apigw.EndpointType.REGIONAL],
            deploy_options=apigw.StageOptions(
                stage_name="v1",
                throttling_rate_limit=20,
                throttling_burst_limit=40,
                access_log_destination=apigw.LogGroupLogDestination(access_logs),
                access_log_format=apigw.AccessLogFormat.json_with_standard_fields(
                    caller=False, http_method=True, ip=True, protocol=True,
                    request_time=True, resource_path=True, response_length=True,
                    status=True, user=False,
                ),
            ),
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=origins,
                allow_methods=["POST", "OPTIONS"],
                allow_headers=["Content-Type", "Authorization"],
                max_age=cdk.Duration.hours(1),
            ),
        )
        # El autorizador de Cognito valida el ID token (sin scopes).
        authorizer = apigw.CognitoUserPoolsAuthorizer(
            self,
            "KiuStreamAuthorizer",
            cognito_user_pools=[user_pool],
            identity_source="method.request.header.Authorization",
        )
        chat = self.api.root.add_resource("chat")
        chat.add_method(
            "POST",
            apigw.LambdaIntegration(
                self.fn,
                response_transfer_mode=apigw.ResponseTransferMode.STREAM,
                timeout=_STREAM_TIMEOUT,
            ),
            authorizer=authorizer,
            authorization_type=apigw.AuthorizationType.COGNITO,
        )
        # Errores generados por API Gateway (401/403/429/5xx) tambien necesitan CORS,
        # o el navegador los ve como fallos de red.
        cors_params = {
            "gatewayresponse.header.Access-Control-Allow-Origin": "method.request.header.origin",
            "gatewayresponse.header.Vary": "'Origin'",
            "gatewayresponse.header.Access-Control-Allow-Headers": "'Content-Type,Authorization'",
        }
        self.api.add_gateway_response(
            "Default4xx", type=apigw.ResponseType.DEFAULT_4_XX, response_headers=_headers(cors_params)
        )
        self.api.add_gateway_response(
            "Default5xx", type=apigw.ResponseType.DEFAULT_5_XX, response_headers=_headers(cors_params)
        )

        cdk.CfnOutput(self, "StreamApiUrl", value=self.api.url, description="POST <url>chat con ID token")


def _headers(params: dict[str, str]) -> dict[str, str]:
    return {k.removeprefix("gatewayresponse.header."): v for k, v in params.items()}
