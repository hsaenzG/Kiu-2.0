"""StorageStack — DynamoDB sessions table and S3 artefacts bucket (ADR-007)."""

from __future__ import annotations

import aws_cdk as cdk
import aws_cdk.aws_dynamodb as dynamodb
import aws_cdk.aws_s3 as s3
from constructs import Construct


class StorageStack(cdk.Stack):
    """Persistent storage resources for Kiu agent sessions and artefacts."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Sessions table — PAY_PER_REQUEST avoids over-provisioning in Phase 1.
        self.sessions_table = dynamodb.Table(
            self,
            "SessionsTable",
            table_name="kiu-sessions",
            partition_key=dynamodb.Attribute(name="session_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="user_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
            encryption=dynamodb.TableEncryption.AWS_MANAGED,
            removal_policy=cdk.RemovalPolicy.RETAIN,
            time_to_live_attribute="ttl",
        )

        # Artefacts bucket — private, versioned, server-side encrypted.
        self.artefacts_bucket = s3.Bucket(
            self,
            "ArtefactsBucket",
            bucket_name=None,  # let CDK generate a unique name
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=cdk.RemovalPolicy.RETAIN,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="expire-old-versions",
                    noncurrent_version_expiration=cdk.Duration.days(90),
                )
            ],
        )

        cdk.CfnOutput(self, "SessionsTableName", value=self.sessions_table.table_name)
        cdk.CfnOutput(self, "ArtefactsBucketName", value=self.artefacts_bucket.bucket_name)
