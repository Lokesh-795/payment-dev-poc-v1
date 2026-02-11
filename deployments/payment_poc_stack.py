"""
CDK Stack for Payment API POC.

This stack defines all infrastructure components:
- DynamoDB table for transactions
- SQS queue for async processing
- SNS topic for notifications
- S3 bucket for EOD files
- Lambda functions (ingestion and processing)
- API Gateway
- Glue job for EOD generation
- EventBridge schedule
"""

from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    CfnOutput,
    aws_dynamodb as dynamodb,
    aws_sqs as sqs,
    aws_sns as sns,
    aws_s3 as s3,
    aws_lambda as lambda_,
    aws_lambda_event_sources as lambda_event_sources,
    aws_apigateway as apigateway,
    aws_glue as glue,
    aws_events as events,
    aws_events_targets as targets,
    aws_iam as iam,
    aws_logs as logs,
)
from constructs import Construct


class PaymentPocStack(Stack):
    """CDK Stack for Payment API POC infrastructure."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Environment prefix for resource naming
        env_prefix = "dev"

        # ========================================
        # DynamoDB Table
        # ========================================
        transactions_table = dynamodb.Table(
            self,
            "TransactionsTable",
            table_name=f"{env_prefix}-payments-transactions",
            partition_key=dynamodb.Attribute(
                name="transaction_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="timestamp",
                type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,  # For POC only
            point_in_time_recovery=False,  # For POC only
        )

        # Add GSI for date-based queries (EOD generation)
        transactions_table.add_global_secondary_index(
            index_name="date-timestamp-index",
            partition_key=dynamodb.Attribute(
                name="date",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="timestamp",
                type=dynamodb.AttributeType.STRING
            ),
        )

        # ========================================
        # SQS Queue
        # ========================================
        # Dead Letter Queue
        dlq = sqs.Queue(
            self,
            "PaymentDLQ",
            queue_name=f"{env_prefix}-payment-dlq",
            retention_period=Duration.days(14),
        )

        # Main Queue
        payment_queue = sqs.Queue(
            self,
            "PaymentQueue",
            queue_name=f"{env_prefix}-payment-queue",
            visibility_timeout=Duration.seconds(60),  # 2x Lambda timeout
            retention_period=Duration.days(4),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=dlq
            ),
        )

        # ========================================
        # SNS Topic
        # ========================================
        notification_topic = sns.Topic(
            self,
            "NotificationTopic",
            topic_name=f"{env_prefix}-payment-notifications",
            display_name="Payment Notifications",
        )

        # ========================================
        # S3 Bucket for EOD Files
        # ========================================
        eod_bucket = s3.Bucket(
            self,
            "EODBucket",
            bucket_name=f"{env_prefix}-payment-eod-files-{self.account}",
            removal_policy=RemovalPolicy.DESTROY,  # For POC only
            auto_delete_objects=True,  # For POC only
            versioned=False,
        )

        # ========================================
        # Lambda: Payment Ingestion
        # ========================================
        ingestion_lambda = lambda_.Function(
            self,
            "IngestionLambda",
            function_name=f"{env_prefix}-payment-ingestion",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="payments.ingestion.payment_ingestion_handler.payment_ingestion_handler",
            code=lambda_.Code.from_asset("../lambda", exclude=["**/__pycache__", "**/*.pyc"]),
            timeout=Duration.seconds(30),
            memory_size=256,
            environment={
                "PAYMENT_QUEUE_URL": payment_queue.queue_url,
            },
            log_retention=logs.RetentionDays.ONE_WEEK,
        )

        # Grant permissions
        payment_queue.grant_send_messages(ingestion_lambda)

        # ========================================
        # API Gateway
        # ========================================
        api = apigateway.RestApi(
            self,
            "PaymentApi",
            rest_api_name=f"{env_prefix}-payment-api",
            description="Payment API POC",
            deploy_options=apigateway.StageOptions(
                stage_name="v1",
                throttling_rate_limit=100,
                throttling_burst_limit=200,
            ),
        )

        # POST /payments endpoint
        payments_resource = api.root.add_resource("payments")
        payments_integration = apigateway.LambdaIntegration(
            ingestion_lambda,
            proxy=True,
        )
        payments_resource.add_method("POST", payments_integration)

        # ========================================
        # Lambda: Payment Processing
        # ========================================
        processing_lambda = lambda_.Function(
            self,
            "ProcessingLambda",
            function_name=f"{env_prefix}-payment-processing",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="payments.processing.payment_processing_handler.payment_processing_handler",
            code=lambda_.Code.from_asset("../lambda", exclude=["**/__pycache__", "**/*.pyc"]),
            timeout=Duration.seconds(30),
            memory_size=512,
            environment={
                "TRANSACTION_TABLE_NAME": transactions_table.table_name,
                "NOTIFICATION_TOPIC_ARN": notification_topic.topic_arn,
            },
            log_retention=logs.RetentionDays.ONE_WEEK,
            reserved_concurrent_executions=10,  # Limit concurrency for POC
        )

        # Grant permissions
        transactions_table.grant_write_data(processing_lambda)
        notification_topic.grant_publish(processing_lambda)

        # Configure SQS trigger
        processing_lambda.add_event_source(
            lambda_event_sources.SqsEventSource(
                payment_queue,
                batch_size=10,
                max_batching_window=Duration.seconds(5),
                report_batch_item_failures=True,
            )
        )

        # ========================================
        # Glue Job: EOD Generator
        # ========================================
        # IAM role for Glue job
        glue_role = iam.Role(
            self,
            "GlueJobRole",
            role_name=f"{env_prefix}-payment-eod-glue-role",
            assumed_by=iam.ServicePrincipal("glue.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSGlueServiceRole"
                ),
            ],
        )

        # Upload Glue script to S3
        glue_script_bucket = s3.Bucket(
            self,
            "GlueScriptBucket",
            bucket_name=f"{env_prefix}-payment-glue-scripts-{self.account}",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # Grant permissions to Glue role
        transactions_table.grant_read_data(glue_role)
        eod_bucket.grant_write(glue_role)
        glue_script_bucket.grant_read(glue_role)

        # Add CloudWatch Logs permissions
        glue_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                ],
                resources=["*"],
            )
        )

        # Note: In production, you would use aws_s3_deployment to upload the script
        # For this POC, the script needs to be manually uploaded or deployed separately

        # Create Glue job
        glue_job = glue.CfnJob(
            self,
            "EODGlueJob",
            name=f"{env_prefix}-payment-eod-generator",
            role=glue_role.role_arn,
            command=glue.CfnJob.JobCommandProperty(
                name="pythonshell",
                python_version="3.9",
                script_location=f"s3://{glue_script_bucket.bucket_name}/eod_generator.py",
            ),
            default_arguments={
                "--TRANSACTION_TABLE_NAME": transactions_table.table_name,
                "--EOD_BUCKET_NAME": eod_bucket.bucket_name,
                "--extra-py-files": f"s3://{glue_script_bucket.bucket_name}/models.py",
                "--enable-metrics": "",
                "--enable-continuous-cloudwatch-log": "true",
            },
            max_retries=2,
            timeout=15,  # 15 minutes
            glue_version="3.0",
        )

        # ========================================
        # EventBridge Schedule for Glue Job
        # ========================================
        # Create EventBridge rule to trigger Glue job daily at 1:00 AM UTC
        eod_schedule = events.Rule(
            self,
            "EODSchedule",
            rule_name=f"{env_prefix}-payment-eod-schedule",
            description="Triggers EOD file generation daily at 1:00 AM UTC",
            schedule=events.Schedule.cron(
                minute="0",
                hour="1",
                month="*",
                week_day="*",
                year="*",
            ),
        )

        # Add Glue job as target
        eod_schedule.add_target(
            targets.AwsApi(
                service="Glue",
                action="startJobRun",
                parameters={
                    "JobName": glue_job.name,
                },
            )
        )

        # Grant EventBridge permission to start Glue job
        glue_role.add_to_policy(
            iam.PolicyStatement(
                actions=["glue:StartJobRun"],
                resources=[
                    f"arn:aws:glue:{self.region}:{self.account}:job/{glue_job.name}"
                ],
            )
        )

        # ========================================
        # Outputs
        # ========================================
        CfnOutput(
            self,
            "ApiUrl",
            value=api.url,
            description="Payment API Gateway URL",
        )

        CfnOutput(
            self,
            "ApiEndpoint",
            value=f"{api.url}payments",
            description="POST /payments endpoint",
        )

        CfnOutput(
            self,
            "TransactionTableName",
            value=transactions_table.table_name,
            description="DynamoDB transactions table name",
        )

        CfnOutput(
            self,
            "PaymentQueueUrl",
            value=payment_queue.queue_url,
            description="SQS payment queue URL",
        )

        CfnOutput(
            self,
            "NotificationTopicArn",
            value=notification_topic.topic_arn,
            description="SNS notification topic ARN",
        )

        CfnOutput(
            self,
            "EODBucketName",
            value=eod_bucket.bucket_name,
            description="S3 bucket for EOD files",
        )

        CfnOutput(
            self,
            "GlueJobName",
            value=glue_job.name,
            description="Glue job name for EOD generation",
        )
