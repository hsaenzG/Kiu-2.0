"""ObservabilityStack — CloudWatch log group and X-Ray tracing config (ADR-007)."""

from __future__ import annotations

import aws_cdk as cdk
import aws_cdk.aws_logs as logs
from constructs import Construct


class ObservabilityStack(cdk.Stack):
    """Shared observability resources used by all other stacks."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.log_group = logs.LogGroup(
            self,
            "KiuLogGroup",
            log_group_name="/kiu/agent",
            retention=logs.RetentionDays.THREE_MONTHS,
            removal_policy=cdk.RemovalPolicy.RETAIN,
        )

        # Metric filter: cuenta invocaciones del agente usando el campo JSON
        # que emite Lambda Powertools ("level": "INFO"). El patron columnar
        # anterior no coincidia con el formato JSON de Powertools (OPS-3).
        logs.MetricFilter(
            self,
            "InvocationMetric",
            log_group=self.log_group,
            metric_namespace="Kiu",
            metric_name="AgentInvocations",
            filter_pattern=logs.FilterPattern.string_value("$.level", "=", "INFO"),
            metric_value="1",
        )

        # Metric filter: cuenta errores del agente para dashboards.
        logs.MetricFilter(
            self,
            "ErrorMetric",
            log_group=self.log_group,
            metric_namespace="Kiu",
            metric_name="AgentErrors",
            filter_pattern=logs.FilterPattern.string_value("$.level", "=", "ERROR"),
            metric_value="1",
        )

        cdk.CfnOutput(self, "LogGroupName", value=self.log_group.log_group_name)
