# Payment API POC - Detailed Cost Breakdown for ap-south-1 (Mumbai)

## Overview

This document provides a comprehensive cost analysis for running the Payment API POC in the ap-south-1 (Mumbai) region. Costs are calculated for different usage scenarios.

---

## AWS Pricing for ap-south-1 Region

### 1. Amazon API Gateway (REST API)

**Pricing Model**: Pay per request

| Tier | Requests per Month | Price per Million Requests (INR) | Price per Million Requests (USD) |
|------|-------------------|----------------------------------|----------------------------------|
| First 333 million | 0 - 333M | ₹280 | $3.50 |
| Next 667 million | 333M - 1B | ₹117 | $1.46 |
| Over 1 billion | 1B+ | ₹93 | $1.16 |

**Free Tier**: 1 million API calls per month for 12 months (new AWS accounts)

**Cost Calculation**:
- **Low usage** (1,000 requests/month): ₹0.28 (~$0.003)
- **Medium usage** (10,000 requests/month): ₹2.80 (~$0.035)
- **High usage** (100,000 requests/month): ₹28.00 (~$0.35)
- **Very high** (1 million requests/month): ₹280.00 (~$3.50)

**Additional Costs**:
- Data transfer out: ₹6.16/GB ($0.077/GB) for first 10 TB
- CloudWatch Logs: ₹0.40/GB ingested ($0.005/GB)

---

### 2. AWS Lambda

**Pricing Model**: Pay per request + compute time

#### Request Pricing
- **First 1 million requests/month**: FREE (always free)
- **Additional requests**: ₹0.16 per million requests ($0.002 per million)

#### Compute Pricing (GB-seconds)
- **First 400,000 GB-seconds/month**: FREE (always free)
- **Additional**: ₹1.33 per 100,000 GB-seconds ($0.0166 per 100,000 GB-seconds)

**Our Lambda Configuration**:
- **Ingestion Lambda**: 256 MB memory, ~100ms average duration
- **Processing Lambda**: 512 MB memory, ~200ms average duration

**Cost Calculation**:

| Usage Level | Requests/Month | Ingestion Cost | Processing Cost | Total Lambda Cost |
|-------------|----------------|----------------|-----------------|-------------------|
| **Low** (1,000) | 1,000 | ₹0.00 (free tier) | ₹0.00 (free tier) | **₹0.00** |
| **Medium** (10,000) | 10,000 | ₹0.00 (free tier) | ₹0.00 (free tier) | **₹0.00** |
| **High** (100,000) | 100,000 | ₹0.00 (free tier) | ₹0.00 (free tier) | **₹0.00** |
| **Very High** (1M) | 1,000,000 | ₹0.03 | ₹0.13 | **₹0.16** |
| **Production** (10M) | 10,000,000 | ₹1.60 | ₹13.30 | **₹14.90** |

**Breakdown for 1 million requests**:
- Ingestion: 1M × 0.256 GB × 0.1s = 25,600 GB-seconds (free tier covers 400,000)
- Processing: 1M × 0.512 GB × 0.2s = 102,400 GB-seconds (free tier covers 400,000)
- Both well within free tier!

---

### 3. Amazon DynamoDB

**Pricing Model**: On-demand (pay per request)

#### Write Requests
- **Write Request Units (WRU)**: ₹1.00 per million WRUs ($0.0125 per million)
- 1 WRU = 1 write up to 1 KB

#### Read Requests
- **Read Request Units (RRU)**: ₹0.20 per million RRUs ($0.0025 per million)
- 1 RRU = 1 strongly consistent read up to 4 KB

#### Storage
- **First 25 GB**: FREE (always free)
- **Additional storage**: ₹2.00 per GB-month ($0.025 per GB-month)

**Our Usage Pattern**:
- Each payment = 1 write (transaction storage)
- EOD job = 1 read per transaction per day
- Average transaction size: ~500 bytes

**Cost Calculation**:

| Usage Level | Transactions/Month | Writes | Reads (EOD) | Storage | Total DynamoDB Cost |
|-------------|-------------------|--------|-------------|---------|---------------------|
| **Low** (1,000) | 1,000 | ₹0.001 | ₹0.006 | ₹0.00 (free) | **₹0.01** |
| **Medium** (10,000) | 10,000 | ₹0.01 | ₹0.06 | ₹0.00 (free) | **₹0.07** |
| **High** (100,000) | 100,000 | ₹0.10 | ₹0.60 | ₹0.00 (free) | **₹0.70** |
| **Very High** (1M) | 1,000,000 | ₹1.00 | ₹6.00 | ₹0.01 | **₹7.01** |
| **Production** (10M) | 10,000,000 | ₹10.00 | ₹60.00 | ₹0.12 | **₹70.12** |

**Storage Calculation**:
- 1 million transactions × 500 bytes = 500 MB (well within 25 GB free tier)
- 10 million transactions × 500 bytes = 5 GB (still within free tier)

---

### 4. Amazon SQS (Simple Queue Service)

**Pricing Model**: Pay per request

#### Standard Queue
- **First 1 million requests/month**: FREE (always free)
- **Additional requests**: ₹0.32 per million requests ($0.004 per million)

**Our Usage Pattern**:
- 1 payment = 1 SendMessage + 1 ReceiveMessage + 1 DeleteMessage = 3 requests

**Cost Calculation**:

| Usage Level | Payments/Month | SQS Requests | Total SQS Cost |
|-------------|----------------|--------------|----------------|
| **Low** (1,000) | 1,000 | 3,000 | **₹0.00** (free tier) |
| **Medium** (10,000) | 10,000 | 30,000 | **₹0.00** (free tier) |
| **High** (100,000) | 100,000 | 300,000 | **₹0.00** (free tier) |
| **Very High** (1M) | 1,000,000 | 3,000,000 | **₹0.64** |
| **Production** (10M) | 10,000,000 | 30,000,000 | **₹9.28** |

**Note**: Dead Letter Queue (DLQ) requests are included in the above calculation.

---

### 5. Amazon SNS (Simple Notification Service)

**Pricing Model**: Pay per request + delivery

#### Publish Requests
- **First 1 million requests/month**: FREE (always free)
- **Additional requests**: ₹0.40 per million requests ($0.005 per million)

#### Email Notifications
- **First 1,000 emails/month**: FREE
- **Additional emails**: ₹1.60 per 100,000 emails ($0.02 per 100,000)

**Our Usage Pattern**:
- 1 payment = 1 SNS publish
- Email notifications (optional, per subscription)

**Cost Calculation**:

| Usage Level | Payments/Month | Publish Requests | Email Notifications (10 subscribers) | Total SNS Cost |
|-------------|----------------|------------------|--------------------------------------|----------------|
| **Low** (1,000) | 1,000 | ₹0.00 (free) | ₹0.00 (free) | **₹0.00** |
| **Medium** (10,000) | 10,000 | ₹0.00 (free) | ₹0.14 | **₹0.14** |
| **High** (100,000) | 100,000 | ₹0.00 (free) | ₹15.84 | **₹15.84** |
| **Very High** (1M) | 1,000,000 | ₹0.00 (free) | ₹159.84 | **₹159.84** |
| **Production** (10M) | 10,000,000 | ₹3.60 | ₹1,599.84 | **₹1,603.44** |

**Note**: Email costs can be eliminated by using SMS, mobile push, or webhook endpoints instead.

---

### 6. Amazon S3 (Simple Storage Service)

**Pricing Model**: Pay per storage + requests

#### Storage
- **First 50 TB/month**: ₹1.84 per GB ($0.023 per GB)
- **Next 450 TB/month**: ₹1.76 per GB ($0.022 per GB)

#### PUT/POST Requests
- ₹0.40 per 10,000 requests ($0.005 per 10,000)

#### GET Requests
- ₹0.032 per 10,000 requests ($0.0004 per 10,000)

**Our Usage Pattern**:
- EOD files: 1 file per day (~100 KB per file)
- Glue scripts: ~50 KB total (one-time)
- Retention: 90 days (configurable)

**Cost Calculation**:

| Usage Level | EOD Files/Month | Storage (90 days) | PUT Requests | GET Requests | Total S3 Cost |
|-------------|-----------------|-------------------|--------------|--------------|---------------|
| **Low** (1,000 txn/day) | 30 files | 0.27 GB | ₹0.001 | ₹0.0001 | **₹0.50** |
| **Medium** (10,000 txn/day) | 30 files | 2.7 GB | ₹0.001 | ₹0.0001 | **₹4.97** |
| **High** (100,000 txn/day) | 30 files | 27 GB | ₹0.001 | ₹0.0001 | **₹49.68** |
| **Very High** (1M txn/day) | 30 files | 270 GB | ₹0.001 | ₹0.0001 | **₹496.80** |

**Storage Calculation**:
- 1,000 transactions/day × 30 days × 100 bytes/txn × 3 months = ~0.27 GB
- 1 million transactions/day × 30 days × 100 bytes/txn × 3 months = ~270 GB

---

### 7. AWS Glue

**Pricing Model**: Pay per DPU-hour

#### Glue Job (Python Shell)
- **DPU (Data Processing Unit)**: ₹35.20 per DPU-hour ($0.44 per DPU-hour)
- **Python Shell**: 0.0625 DPU (1/16 DPU)
- **Minimum billing**: 1 minute

**Our Usage Pattern**:
- Runs once per day
- Average duration: 5 minutes
- DPU: 0.0625 (Python Shell)

**Cost Calculation**:

| Usage Level | Transactions/Day | Job Duration | DPU-Hours/Month | Total Glue Cost |
|-------------|------------------|--------------|-----------------|-----------------|
| **Low** (1,000) | 1,000 | 2 min | 0.0625 | **₹2.20** |
| **Medium** (10,000) | 10,000 | 3 min | 0.09375 | **₹3.30** |
| **High** (100,000) | 100,000 | 5 min | 0.15625 | **₹5.50** |
| **Very High** (1M) | 1,000,000 | 10 min | 0.3125 | **₹11.00** |
| **Production** (10M) | 10,000,000 | 20 min | 0.625 | **₹22.00** |

**Calculation**:
- Daily cost = 0.0625 DPU × (5/60) hours × ₹35.20 = ₹0.18
- Monthly cost = ₹0.18 × 30 days = ₹5.50

---

### 8. Amazon EventBridge

**Pricing Model**: Pay per event

#### Custom Events
- **First 1 million events/month**: FREE
- **Additional events**: ₹0.80 per million events ($0.01 per million)

**Our Usage Pattern**:
- 1 scheduled event per day = 30 events/month

**Cost Calculation**:
- **All usage levels**: **₹0.00** (well within free tier)

---

### 9. Amazon CloudWatch

**Pricing Model**: Pay per metric + logs + alarms

#### Logs
- **Ingestion**: ₹0.40 per GB ($0.005 per GB)
- **Storage**: ₹0.024 per GB-month ($0.0003 per GB-month)
- **First 5 GB ingestion/month**: FREE

#### Metrics
- **First 10 custom metrics**: FREE
- **Additional metrics**: ₹0.24 per metric-month ($0.003 per metric-month)

#### Alarms
- **First 10 alarms**: FREE
- **Additional alarms**: ₹0.08 per alarm-month ($0.001 per alarm-month)

**Our Usage Pattern**:
- Lambda logs: ~100 MB/month (low usage)
- Glue logs: ~10 MB/month
- Standard metrics: ~15 metrics (covered by free tier)
- Alarms: 5 alarms (covered by free tier)

**Cost Calculation**:

| Usage Level | Log Ingestion | Log Storage | Metrics | Alarms | Total CloudWatch Cost |
|-------------|---------------|-------------|---------|--------|-----------------------|
| **Low** | 0.1 GB | 0.1 GB | ₹0.00 (free) | ₹0.00 (free) | **₹0.00** |
| **Medium** | 0.5 GB | 0.5 GB | ₹0.00 (free) | ₹0.00 (free) | **₹0.00** |
| **High** | 2 GB | 2 GB | ₹0.00 (free) | ₹0.00 (free) | **₹0.00** |
| **Very High** | 10 GB | 10 GB | ₹2.00 | ₹0.00 (free) | **₹2.24** |
| **Production** | 50 GB | 50 GB | ₹18.00 | ₹0.00 (free) | **₹19.20** |

---

### 10. Data Transfer

**Pricing Model**: Pay per GB transferred

#### Data Transfer OUT (to Internet)
- **First 1 GB/month**: FREE (always free)
- **Up to 10 TB/month**: ₹6.16 per GB ($0.077 per GB)
- **Next 40 TB/month**: ₹5.84 per GB ($0.073 per GB)

#### Data Transfer IN
- **All data transfer IN**: FREE

**Our Usage Pattern**:
- API responses: ~1 KB per request
- EOD file downloads: Minimal (internal AWS access)
- Most traffic is within AWS (free)

**Cost Calculation**:

| Usage Level | Requests/Month | Response Size | Data OUT | Total Transfer Cost |
|-------------|----------------|---------------|----------|---------------------|
| **Low** (1,000) | 1,000 | 1 KB | 0.001 GB | **₹0.00** (free tier) |
| **Medium** (10,000) | 10,000 | 1 KB | 0.01 GB | **₹0.00** (free tier) |
| **High** (100,000) | 100,000 | 1 KB | 0.1 GB | **₹0.00** (free tier) |
| **Very High** (1M) | 1,000,000 | 1 KB | 1 GB | **₹0.00** (free tier) |
| **Production** (10M) | 10,000,000 | 1 KB | 10 GB | **₹55.44** |

---

## Total Cost Summary

### Scenario 1: POC/Development (1,000 transactions/month)

| Service | Monthly Cost (INR) | Monthly Cost (USD) |
|---------|-------------------|-------------------|
| API Gateway | ₹0.28 | $0.003 |
| Lambda | ₹0.00 | $0.00 |
| DynamoDB | ₹0.01 | $0.0001 |
| SQS | ₹0.00 | $0.00 |
| SNS | ₹0.00 | $0.00 |
| S3 | ₹0.50 | $0.006 |
| Glue | ₹2.20 | $0.028 |
| EventBridge | ₹0.00 | $0.00 |
| CloudWatch | ₹0.00 | $0.00 |
| Data Transfer | ₹0.00 | $0.00 |
| **TOTAL** | **₹2.99** | **$0.037** |

---

### Scenario 2: Light Production (10,000 transactions/month)

| Service | Monthly Cost (INR) | Monthly Cost (USD) |
|---------|-------------------|-------------------|
| API Gateway | ₹2.80 | $0.035 |
| Lambda | ₹0.00 | $0.00 |
| DynamoDB | ₹0.07 | $0.001 |
| SQS | ₹0.00 | $0.00 |
| SNS | ₹0.14 | $0.002 |
| S3 | ₹4.97 | $0.062 |
| Glue | ₹3.30 | $0.041 |
| EventBridge | ₹0.00 | $0.00 |
| CloudWatch | ₹0.00 | $0.00 |
| Data Transfer | ₹0.00 | $0.00 |
| **TOTAL** | **₹11.28** | **$0.141** |

---

### Scenario 3: Medium Production (100,000 transactions/month)

| Service | Monthly Cost (INR) | Monthly Cost (USD) |
|---------|-------------------|-------------------|
| API Gateway | ₹28.00 | $0.35 |
| Lambda | ₹0.00 | $0.00 |
| DynamoDB | ₹0.70 | $0.009 |
| SQS | ₹0.00 | $0.00 |
| SNS | ₹15.84 | $0.198 |
| S3 | ₹49.68 | $0.621 |
| Glue | ₹5.50 | $0.069 |
| EventBridge | ₹0.00 | $0.00 |
| CloudWatch | ₹0.00 | $0.00 |
| Data Transfer | ₹0.00 | $0.00 |
| **TOTAL** | **₹99.72** | **$1.247** |

---

### Scenario 4: High Production (1 million transactions/month)

| Service | Monthly Cost (INR) | Monthly Cost (USD) |
|---------|-------------------|-------------------|
| API Gateway | ₹280.00 | $3.50 |
| Lambda | ₹0.16 | $0.002 |
| DynamoDB | ₹7.01 | $0.088 |
| SQS | ₹0.64 | $0.008 |
| SNS | ₹159.84 | $1.998 |
| S3 | ₹496.80 | $6.21 |
| Glue | ₹11.00 | $0.138 |
| EventBridge | ₹0.00 | $0.00 |
| CloudWatch | ₹2.24 | $0.028 |
| Data Transfer | ₹0.00 | $0.00 |
| **TOTAL** | **₹957.69** | **$11.972** |

---

### Scenario 5: Very High Production (10 million transactions/month)

| Service | Monthly Cost (INR) | Monthly Cost (USD) |
|---------|-------------------|-------------------|
| API Gateway | ₹2,800.00 | $35.00 |
| Lambda | ₹14.90 | $0.186 |
| DynamoDB | ₹70.12 | $0.877 |
| SQS | ₹9.28 | $0.116 |
| SNS | ₹1,603.44 | $20.043 |
| S3 | ₹4,968.00 | $62.10 |
| Glue | ₹22.00 | $0.275 |
| EventBridge | ₹0.00 | $0.00 |
| CloudWatch | ₹19.20 | $0.240 |
| Data Transfer | ₹55.44 | $0.693 |
| **TOTAL** | **₹9,562.38** | **$119.53** |

---

## Cost Optimization Tips

### 1. **Reduce SNS Email Costs**
- Use webhook endpoints instead of email (free)
- Batch notifications (send daily summary instead of per-transaction)
- **Savings**: Up to 90% on SNS costs

### 2. **Optimize S3 Storage**
- Reduce EOD file retention from 90 to 30 days
- Use S3 Intelligent-Tiering for older files
- Compress CSV files (gzip)
- **Savings**: Up to 70% on S3 costs

### 3. **Use Reserved Capacity for DynamoDB**
- Switch from on-demand to provisioned capacity for predictable workloads
- **Savings**: Up to 50% on DynamoDB costs

### 4. **Optimize Lambda Memory**
- Right-size Lambda memory allocation
- Current: 256 MB (ingestion), 512 MB (processing)
- Test with 128 MB if possible
- **Savings**: Up to 50% on Lambda costs

### 5. **Reduce CloudWatch Logs Retention**
- Default: Never expire
- Recommended: 7-30 days for POC, 90 days for production
- **Savings**: Up to 80% on CloudWatch storage costs

### 6. **Use CloudFront for API Caching**
- Cache API responses at edge locations
- Reduce API Gateway requests
- **Savings**: Up to 30% on API Gateway costs

---

## Free Tier Benefits (First 12 Months)

For new AWS accounts, the following are FREE for 12 months:

| Service | Free Tier Allowance |
|---------|-------------------|
| API Gateway | 1 million API calls/month |
| Lambda | 1 million requests/month + 400,000 GB-seconds |
| DynamoDB | 25 GB storage + 25 WCU + 25 RCU |
| SQS | 1 million requests/month |
| SNS | 1 million publishes/month + 1,000 emails |
| S3 | 5 GB storage + 20,000 GET + 2,000 PUT |
| CloudWatch | 10 metrics + 10 alarms + 5 GB logs |
| Data Transfer | 1 GB/month OUT |

**With Free Tier**: Most POC and light production usage is **completely FREE**!

---

## Cost Comparison: ap-south-1 vs Other Regions

| Region | 1M Transactions/Month | 10M Transactions/Month |
|--------|----------------------|------------------------|
| **ap-south-1 (Mumbai)** | ₹957.69 ($11.97) | ₹9,562.38 ($119.53) |
| us-east-1 (N. Virginia) | $11.50 | $115.00 |
| eu-west-1 (Ireland) | $12.30 | $123.00 |
| ap-southeast-1 (Singapore) | $12.80 | $128.00 |

**Note**: ap-south-1 pricing is competitive and optimized for Indian market.

---

## Billing Alerts Recommendation

Set up billing alerts to monitor costs:

```bash
# Create billing alarm for ₹500/month
aws cloudwatch put-metric-alarm \
  --alarm-name payment-poc-billing-alert \
  --alarm-description "Alert when monthly bill exceeds ₹500" \
  --metric-name EstimatedCharges \
  --namespace AWS/Billing \
  --statistic Maximum \
  --period 21600 \
  --evaluation-periods 1 \
  --threshold 500 \
  --comparison-operator GreaterThanThreshold \
  --region us-east-1
```

---

## Summary

- **POC/Testing**: < ₹3/month (~$0.04)
- **Light Production**: ~₹11/month (~$0.14)
- **Medium Production**: ~₹100/month (~$1.25)
- **High Production**: ~₹960/month (~$12)
- **Very High Production**: ~₹9,560/month (~$120)

**Most expensive services**:
1. S3 storage (for high transaction volumes)
2. API Gateway (per-request charges)
3. SNS email notifications (can be optimized)

**Most cost-effective services**:
1. Lambda (generous free tier)
2. SQS (free tier covers most usage)
3. EventBridge (free tier covers all usage)

---

**Last Updated**: February 2026  
**Region**: ap-south-1 (Mumbai)  
**Currency**: INR (₹) and USD ($)  
**Exchange Rate**: 1 USD = ₹80 (approximate)
