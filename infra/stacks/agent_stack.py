"""AgentStack — Kiu en Amazon Bedrock AgentCore Runtime + Lambda proxy (ADR-016).

Arquitectura:
    API Gateway (JWT) -> Lambda proxy `kiu-agent` -> AgentCore Runtime (agente Strands)

- AgentCore Runtime ejecuta el agente. Cada `runtimeSessionId` obtiene un microVM
  dedicado (CPU, memoria y filesystem aislados), asi que el historial de un usuario
  nunca comparte proceso con el de otro.
- La Lambda proxy valida identidad (JWT), aplica la cuota por usuario en DynamoDB y
  deriva el `runtimeSessionId` en el servidor. No ejecuta el agente ni usa Bedrock.

IAM: minimo privilegio por componente (ADR-008).
  - Rol del Runtime: solo `bedrock:InvokeModel*` sobre 3 modelos (+ lo que agrega el L2).
  - Rol de la Lambda: DynamoDB (tabla de sesiones), invocar ESTE Runtime, logs y X-Ray.
"""

from __future__ import annotations

import os
import pathlib

import aws_cdk as cdk
import aws_cdk.aws_bedrockagentcore as agentcore
import aws_cdk.aws_cloudwatch as cloudwatch
import aws_cdk.aws_cloudwatch_actions as cloudwatch_actions
import aws_cdk.aws_dynamodb as dynamodb
import aws_cdk.aws_iam as iam
import aws_cdk.aws_kms as kms
import aws_cdk.aws_lambda as lambda_
import aws_cdk.aws_logs as logs
import aws_cdk.aws_secretsmanager as secretsmanager
import aws_cdk.aws_sns as sns
import aws_cdk.aws_sns_subscriptions as subs
import aws_cdk.aws_sqs as sqs
from constructs import Construct

_REPO_ROOT = pathlib.Path(__file__).parent.parent.parent.resolve()

# Concurrencia reservada de la Lambda proxy: limita el blast radius ante un spike.
_RESERVED_CONCURRENCY = 50

# API Gateway HTTP API corta a los 30 s: la Lambda debe terminar antes.
_PROXY_TIMEOUT_SECONDS = 29

# Sesion de Runtime: se cierra a los 15 min sin uso y como maximo a las 2 h.
_SESSION_IDLE_TIMEOUT = cdk.Duration.minutes(15)
_SESSION_MAX_LIFETIME = cdk.Duration.hours(2)

# Busqueda web (ADR-018): Nova Web Grounding solo funciona con perfiles de inferencia de EE. UU.
_WEB_SEARCH_MODEL_ID = "us.amazon.nova-2-lite-v1:0"
_WEB_SEARCH_FOUNDATION_MODEL = "amazon.nova-2-lite-v1:0"

# Modelo del agente (ADR-019): Amazon Ergo por perfil de inferencia de EE. UU.
_MODEL_ID = "us.amazon.ergo-1.0"
_FOUNDATION_MODEL = "amazon.ergo-1.0"


def _package_dir(env_var: str, default: str, make_target: str) -> str:
    """Directorio de un paquete construido por `make`. Falla claro si no existe.

    El build NO ocurre durante `cdk synth` para que los assets sean deterministas.
    """
    path = pathlib.Path(os.environ.get(env_var) or _REPO_ROOT / default)
    if not (path / "kiu").is_dir():
        raise FileNotFoundError(f"{path} no existe o esta incompleto. Ejecuta `make {make_target}`.")
    return str(path)


class AgentStack(cdk.Stack):
    """AgentCore Runtime (agente) + Lambda proxy + DLQ + alarmas."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        log_group: logs.LogGroup,
        sessions_table: dynamodb.Table,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # -------------------------------------------------------------------
        # API key de Google Developer Knowledge (documentacion de Google Cloud, ADR-021)
        # -------------------------------------------------------------------
        # CMK dedicada con rotacion anual. El valor inicial es un marcador: la key real la
        # carga el operador (put-secret-value) y CloudFormation no la sobrescribe en despliegues
        # posteriores mientras la plantilla no cambie. Sin key, Kiu responde sin Google Cloud.
        # Google no permite rotar la key automaticamente: se rota a mano (ver Security.md).
        self.google_docs_key = google_docs_key = kms.Key(
            self,
            "GoogleDocsSecretKey",
            description="CMK del secreto con la API key de Google Developer Knowledge.",
            enable_key_rotation=True,
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )
        self.google_docs_secret = secretsmanager.Secret(
            self,
            "GoogleDocsApiKey",
            secret_name="kiu/google-developer-knowledge-api-key",
            description="API key de Google Developer Knowledge MCP. Formato: {\"api_key\": \"...\"}.",
            encryption_key=google_docs_key,
            secret_string_value=cdk.SecretValue.unsafe_plain_text('{"api_key": "NOT-SET"}'),
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )

        # -------------------------------------------------------------------
        # AgentCore Runtime — el agente, un microVM aislado por sesion
        # -------------------------------------------------------------------
        runtime_dir = _package_dir("BUILD_RUNTIME_PKG", "build/runtime_package", "build-runtime")

        self.runtime = agentcore.Runtime(
            self,
            "AgentRuntime",
            runtime_name="kiu_agent",
            description="Agente Kiu (Strands). Un microVM aislado por sesion.",
            agent_runtime_artifact=agentcore.AgentRuntimeArtifact.from_code_asset(
                path=runtime_dir,
                runtime=agentcore.AgentCoreRuntime.PYTHON_3_12,
                entrypoint=["main.py"],
                exclude=["**/__pycache__", "**/*.pyc"],
            ),
            protocol_configuration=agentcore.ProtocolType.HTTP,
            # Autenticacion IAM (por defecto): solo la Lambda proxy puede invocarlo.
            authorizer_configuration=agentcore.RuntimeAuthorizerConfiguration.using_iam(),
            lifecycle_configuration=agentcore.LifecycleConfiguration(
                idle_runtime_session_timeout=_SESSION_IDLE_TIMEOUT,
                max_lifetime=_SESSION_MAX_LIFETIME,
            ),
            environment_variables={
                "KIU_MODEL_ID": _MODEL_ID,
                "KIU_WEB_SEARCH_MODEL_ID": _WEB_SEARCH_MODEL_ID,
                "KIU_GOOGLE_DOCS_SECRET_ARN": self.google_docs_secret.secret_arn,
                "LOG_LEVEL": "INFO",
            },
        )
        # Solo lectura de ESTE secreto (y su CMK). Sin wildcards.
        self.google_docs_secret.grant_read(self.runtime)

        # Bedrock: solo Ergo (perfil de inferencia + modelo base en us-*), no bedrock:*.
        self.runtime.add_to_role_policy(
            iam.PolicyStatement(
                sid="BedrockInvoke",
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=[
                    f"arn:{self.partition}:bedrock:{self.region}:{self.account}:inference-profile/{_MODEL_ID}",
                    f"arn:{self.partition}:bedrock:us-*::foundation-model/{_FOUNDATION_MODEL}",
                ],
            )
        )

        # Busqueda web con Nova Web Grounding (herramienta kiu_web_search, solo en el chat).
        # El perfil de inferencia US enruta entre regiones de EE. UU., por eso el modelo base
        # se permite en us-*; InvokeTool autoriza unicamente la herramienta nova_grounding.
        self.runtime.add_to_role_policy(
            iam.PolicyStatement(
                sid="WebSearchModel",
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeModel"],
                resources=[
                    f"arn:{self.partition}:bedrock:{self.region}:{self.account}"
                    f":inference-profile/{_WEB_SEARCH_MODEL_ID}",
                    f"arn:{self.partition}:bedrock:us-*::foundation-model/{_WEB_SEARCH_FOUNDATION_MODEL}",
                ],
            )
        )
        self.runtime.add_to_role_policy(
            iam.PolicyStatement(
                sid="WebSearchSystemTool",
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeTool"],
                resources=[f"arn:{self.partition}:bedrock::{self.account}:system-tool/amazon.nova_grounding"],
            )
        )

        # -------------------------------------------------------------------
        # Dead Letter Queue de la Lambda proxy (REL-4)
        # -------------------------------------------------------------------
        dlq = sqs.Queue(
            self,
            "AgentDLQ",
            queue_name="kiu-agent-dlq",
            retention_period=cdk.Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
        )

        # -------------------------------------------------------------------
        # Lambda proxy — identidad, cuota y enrutado a la sesion del usuario
        # -------------------------------------------------------------------
        role = iam.Role(
            self,
            "AgentRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description="Rol de la Lambda proxy de Kiu: cuota en DynamoDB e invocar el Runtime.",
        )
        sessions_table.grant_read_write_data(role)
        log_group.grant_write(role)
        self.runtime.grant_invoke_runtime(role)
        dlq.grant_send_messages(role)
        role.add_to_policy(
            iam.PolicyStatement(
                sid="XRayWrite",
                effect=iam.Effect.ALLOW,
                actions=[
                    "xray:PutTraceSegments",
                    "xray:PutTelemetryRecords",
                    "xray:GetSamplingRules",
                    "xray:GetSamplingTargets",
                ],
                resources=["*"],  # X-Ray no admite ARNs de recursos
            )
        )

        proxy_dir = _package_dir("BUILD_PROXY_PKG", "build/proxy_package", "build-proxy")

        self.fn = lambda_.Function(
            self,
            "AgentFunction",
            function_name="kiu-agent",
            description="Proxy hacia AgentCore Runtime: JWT, cuota por usuario, sesion aislada.",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler="kiu.agent.handler.handler",
            code=lambda_.Code.from_asset(
                proxy_dir,
                exclude=["**/__pycache__", "**/*.pyc", "**/.mypy_cache"],
            ),
            role=role,
            timeout=cdk.Duration.seconds(_PROXY_TIMEOUT_SECONDS),
            memory_size=256,
            tracing=lambda_.Tracing.ACTIVE,
            log_group=log_group,
            reserved_concurrent_executions=_RESERVED_CONCURRENCY,
            dead_letter_queue=dlq,
            environment={
                "KIU_AGENT_RUNTIME_ARN": self.runtime.agent_runtime_arn,
                "KIU_SESSIONS_TABLE": sessions_table.table_name,
                "POWERTOOLS_SERVICE_NAME": "kiu-agent",
                "LOG_LEVEL": "INFO",
            },
        )

        # -------------------------------------------------------------------
        # Alarmas CloudWatch (REL-2)
        # -------------------------------------------------------------------
        alarm_topic = sns.Topic(
            self,
            "AgentAlarmTopic",
            topic_name="kiu-agent-alarms",
            display_name="Kiu Agent Alarms",
        )
        ge = cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD
        no_data = cloudwatch.TreatMissingData.NOT_BREACHING

        error_alarm = cloudwatch.Alarm(
            self,
            "AgentErrorAlarm",
            alarm_name="kiu-agent-errors",
            alarm_description="Errores de la Lambda proxy de Kiu. Revisar logs en /kiu/agent.",
            metric=self.fn.metric_errors(period=cdk.Duration.minutes(5), statistic="Sum"),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=ge,
            treat_missing_data=no_data,
        )
        # Correo de alarmas (contexto `alarm_email` de cdk.json). AWS envia un correo de
        # confirmacion que hay que aceptar una vez.
        alarm_email = self.node.try_get_context("alarm_email")
        if alarm_email:
            alarm_topic.add_subscription(subs.EmailSubscription(alarm_email))
        error_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))
        error_alarm.add_ok_action(cloudwatch_actions.SnsAction(alarm_topic))

        throttle_alarm = cloudwatch.Alarm(
            self,
            "AgentThrottleAlarm",
            alarm_name="kiu-agent-throttles",
            alarm_description=(
                f"Throttles en kiu-agent (concurrencia reservada: {_RESERVED_CONCURRENCY}). "
                "Considerar aumentar reserved_concurrent_executions."
            ),
            metric=self.fn.metric_throttles(period=cdk.Duration.minutes(5), statistic="Sum"),
            threshold=5,
            evaluation_periods=2,
            comparison_operator=ge,
            treat_missing_data=no_data,
        )
        throttle_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        # p99 > 25 s: cerca del limite de 30 s de API Gateway (latencia del Runtime/Bedrock).
        duration_alarm = cloudwatch.Alarm(
            self,
            "AgentDurationAlarm",
            alarm_name="kiu-agent-duration-p99",
            alarm_description=(
                "P99 de la Lambda proxy supera 25 s: el Runtime o Bedrock responden lento "
                "y se acerca el limite de 30 s de API Gateway."
            ),
            metric=self.fn.metric_duration(period=cdk.Duration.minutes(5), statistic="p99"),
            threshold=25_000,  # milisegundos
            evaluation_periods=3,
            comparison_operator=ge,
            treat_missing_data=no_data,
        )
        duration_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        dlq_alarm = cloudwatch.Alarm(
            self,
            "AgentDLQAlarm",
            alarm_name="kiu-agent-dlq-messages",
            alarm_description="Mensajes en la DLQ de kiu-agent. Revisar invocaciones fallidas.",
            metric=cloudwatch.Metric(
                namespace="AWS/SQS",
                metric_name="ApproximateNumberOfMessagesVisible",
                dimensions_map={"QueueName": dlq.queue_name},
                period=cdk.Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=ge,
            treat_missing_data=no_data,
        )
        dlq_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        # -------------------------------------------------------------------
        # Outputs
        # -------------------------------------------------------------------
        cdk.CfnOutput(self, "AgentRuntimeArn", value=self.runtime.agent_runtime_arn)
        cdk.CfnOutput(self, "AgentFunctionArn", value=self.fn.function_arn)
        cdk.CfnOutput(self, "AgentFunctionName", value=self.fn.function_name)
        cdk.CfnOutput(self, "AgentDLQUrl", value=dlq.queue_url)
        cdk.CfnOutput(self, "AlarmTopicArn", value=alarm_topic.topic_arn)
