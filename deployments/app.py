#!/usr/bin/env python3
"""
CDK App entry point for Payment API POC.

This file initializes the CDK app and instantiates the payment POC stack.
"""

import aws_cdk as cdk
from payment_poc_stack import PaymentPocStack


app = cdk.App()

PaymentPocStack(
    app,
    "PaymentPocStack",
    description="Payment API POC - Serverless payment processing system",
    env=cdk.Environment(
        account=app.node.try_get_context("account"),
        region=app.node.try_get_context("region") or "ap-south-1",
    ),
)

app.synth()
