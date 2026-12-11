"""AgentStack — Lambda function hosting the Kiu agent (Phase 1 MVP).

Phase 1 uses Lambda as the compute target because AgentCore Runtime's CDK L2
constructs are still stabilising. The Lambda is wired to the same contracts
(handler, env vars, permissions) that AgentCore Runtime will expect, so the
migration in Phase 1 final is a stack swap, not a code rewrite.

IAM: least-privilege inline policies only (ADR-008).

Changes vs original:
  - REL-1: reserved_concurrent_executions=50 to cap blast radius.
  - REL-2: CloudWatch alarms for Errors, Throttles and Duration.
  - REL-4: SQS Dead Letter Queue for async failure capture.
  - SEC-4: Added xray:GetSamplingRules and xray:GetSamplingTargets.
  - OPS-1: Lambda package is built by Makefile/CI; this stack reads
           the pre-built directory via BUILD_LAMBDA_PKG env var or falls
           back to running the build once at synth time (dev convenience).
  - OPS-3: MetricFilter uses JSON filter pattern instead of columnar.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import aws_cdk as cdk
import aws_cdk.aws_cloudwatch as cloudwatch
import aws_cdk.aws_cloudwatch_actions as cloudwatch_actions
import aws_cdk.aws_dynamodb as dynamodb
import aws_cdk.aws_iam as iam
import aws_cdk.aws_lambda as lambda_
import aws_cdk.aws_logs as logs
import aws_cdk.aws_s3 as s3
import aws_cdk.aws_sns as sns
import aws_cdk.aws_sqs as sqs
from constructs import Construct

# Repo root is two levels above this file (infra/stacks/agent_stack.py -> repo root)
_REPO_ROOT = pathlib.Path(__file__).parent.parent.parent.resolve()
_SRC_DIR = _REPO_ROOT / "src"
_DEFAULT_PACKAGE_DIR = _REPO_ROOT / "build" / "lambda_package"

# Concurrencia reservada: protege el resto de la cuenta de un spike del agente.
# Ajustar según carga esperada antes de Phase 2.
_RESERVED_CONCURRENCY = 50


def _resolve_lambda_package() -> str:
    """Devuelve la ruta al directorio del paquete Lambda.

    Orden de preferencia:
      1. Variable de entorno BUILD_LAMBDA_PKG (seteada por CI/Makefile).
      2. Directorio por defecto build/lambda_package si ya existe
         (construcción previa).
      3. Construye el paquete en synth-time como fallback de desarrollo.

    En CI siempre se usa la opción 1 para builds determinísticos.
    """
    env_override = os.environ.get("BUILD_LAMBDA_PKG")
    if env_override:
        return env_override

    if _DEFAULT_PACKAGE_DIR.exists():
        return str(_DEFAULT_PACKAGE_DIR)

    return _build_lambda_package()


def _build_lambda_package() -> str:
    """Instala dependencias runtime + fuente kiu en build/lambda_package.

    Solo se llama en entornos de desarrollo cuando el directorio no existe.
    CI debe correr `make build-lambda` antes de `cdk synth`.
    """
    pkg = _DEFAULT_PACKAGE_DIR
    pkg.mkdir(parents=True, exist_ok=True)

    subprocess.check_call(
        [
            sys.executable, "-m", "pip", "install",
            "--quiet",
            "--target", str(pkg),
            "--platform", "manylinux2014_aarch64",
            "--implementation", "cp",
            "--python-version", "3.12",
            "--only-binary=:all:",
            "strands-agents>=1.69.0",
            "boto3>=1.38.0",
            "mcp>=1.9.0",
            "pydantic>=2.7.0",
            "aws-lambda-powertools>=3.0.0",
            "aws-xray-sdk>=2.12.0",
        ]
    )

    kiu_src = _SRC_DIR / "kiu"
    kiu_dst = pkg / "kiu"
    if kiu_dst.exists():
        import shutil
        shutil.rmtree(kiu_dst)
    import shutil
    shutil.copytree(str(kiu_src), str(kiu_dst))

    return str(pkg)


class AgentStack(cdk.Stack):
    """Lambda + IAM + SQS DLQ + CloudWatch alarms para el agente Kiu."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        log_group: logs.LogGroup,
        sessions_table: dynamodb.Table,
        artefacts_bucket: s3.Bucket,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # -------------------------------------------------------------------
        # Dead Letter Queue (REL-4)
        # -------------------------------------------------------------------
        dlq = sqs.Queue(
            self,
            "AgentDLQ",
            queue_name="kiu-agent-dlq",
            retention_period=cdk.Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
        )

        # -------------------------------------------------------------------
        # IAM execution role
        # -------------------------------------------------------------------
        role = iam.Role(
            self,
            "AgentRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description="Execution role for the Kiu agent Lambda.",
        )

        # Bedrock — invoke selected models only (not bedrock:*)
        role.add_to_policy(
            iam.PolicyStatement(
                sid="BedrockInvoke",
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=[
                    f"arn:aws:bedrock:{self.region}::foundation-model/amazon.nova-lite-v1:0",
                    f"arn:aws:bedrock:{self.region}::foundation-model/amazon.nova-pro-v1:0",
                    f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0",
                ],
            )
        )

        # DynamoDB — sessions table only
        sessions_table.grant_read_write_data(role)

        # S3 — artefacts bucket only
        artefacts_bucket.grant_read_write(role)

        # CloudWatch Logs
        log_group.grant_write(role)

        # X-Ray — incluye sampling rules para evitar errores silenciosos (SEC-4)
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

        # SQS DLQ — permite que Lambda envie mensajes fallidos
        dlq.grant_send_messages(role)

        # -------------------------------------------------------------------
        # Lambda function
        # -------------------------------------------------------------------
        package_dir = _resolve_lambda_package()

        self.fn = lambda_.Function(
            self,
            "AgentFunction",
            function_name="kiu-agent",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler="kiu.agent.handler.handler",
            code=lambda_.Code.from_asset(
                package_dir,
                exclude=["**/__pycache__", "**/*.pyc", "**/.mypy_cache"],
            ),
            role=role,
            timeout=cdk.Duration.seconds(60),
            memory_size=512,
            tracing=lambda_.Tracing.ACTIVE,
            log_group=log_group,
            # REL-1: reserva de concurrencia para limitar blast radius
            reserved_concurrent_executions=_RESERVED_CONCURRENCY,
            # REL-4: DLQ para captura de fallos async
            dead_letter_queue=dlq,
            environment={
                "KIU_MODEL_ID": "amazon.nova-lite-v1:0",
                "KIU_SESSIONS_TABLE": sessions_table.table_name,
                "KIU_ARTEFACTS_BUCKET": artefacts_bucket.bucket_name,
                "POWERTOOLS_SERVICE_NAME": "kiu-agent",
                "LOG_LEVEL": "INFO",
            },
        )

        # -------------------------------------------------------------------
        # CloudWatch Alarms (REL-2)
        # -------------------------------------------------------------------
        # SNS topic para notificaciones de alarma. Suscribir email en consola
        # o añadir una suscripcion aqui antes de Phase 2.
        alarm_topic = sns.Topic(
            self,
            "AgentAlarmTopic",
            topic_name="kiu-agent-alarms",
            display_name="Kiu Agent Alarms",
        )

        # Alarm: errores de invocacion
        error_alarm = cloudwatch.Alarm(
            self,
            "AgentErrorAlarm",
            alarm_name="kiu-agent-errors",
            alarm_description="Lambda errors en el agente Kiu. Revisar logs en /kiu/agent.",
            metric=self.fn.metric_errors(
                period=cdk.Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        error_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))
        error_alarm.add_ok_action(cloudwatch_actions.SnsAction(alarm_topic))

        # Alarm: throttles (indica que se alcanzo la concurrencia reservada)
        throttle_alarm = cloudwatch.Alarm(
            self,
            "AgentThrottleAlarm",
            alarm_name="kiu-agent-throttles",
            alarm_description=(
                "Lambda throttles en kiu-agent. "
                f"Concurrencia reservada actual: {_RESERVED_CONCURRENCY}. "
                "Considerar aumentar reserved_concurrent_executions."
            ),
            metric=self.fn.metric_throttles(
                period=cdk.Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=5,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        throttle_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        # Alarm: duracion elevada (p99 > 45s indica problemas con Bedrock)
        duration_alarm = cloudwatch.Alarm(
            self,
            "AgentDurationAlarm",
            alarm_name="kiu-agent-duration-p99",
            alarm_description=(
                "P99 de duracion del agente Kiu supera 45s. "
                "Revisar latencia de Bedrock o aumentar timeout."
            ),
            metric=self.fn.metric_duration(
                period=cdk.Duration.minutes(5),
                statistic="p99",
            ),
            threshold=45_000,  # milisegundos
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        duration_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        # Alarm: mensajes en DLQ (indica fallos async no resueltos)
        dlq_alarm = cloudwatch.Alarm(
            self,
            "AgentDLQAlarm",
            alarm_name="kiu-agent-dlq-messages",
            alarm_description="Mensajes en la DLQ de kiu-agent. Revisar logs de invocaciones fallidas.",
            metric=cloudwatch.Metric(
                namespace="AWS/SQS",
                metric_name="ApproximateNumberOfMessagesVisible",
                dimensions_map={"QueueName": dlq.queue_name},
                period=cdk.Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        dlq_alarm.add_alarm_action(cloudwatch_actions.SnsAction(alarm_topic))

        # -------------------------------------------------------------------
        # Outputs
        # -------------------------------------------------------------------
        cdk.CfnOutput(self, "AgentFunctionArn", value=self.fn.function_arn)
        cdk.CfnOutput(self, "AgentFunctionName", value=self.fn.function_name)
        cdk.CfnOutput(self, "AgentDLQUrl", value=dlq.queue_url)
        cdk.CfnOutput(self, "AlarmTopicArn", value=alarm_topic.topic_arn)
