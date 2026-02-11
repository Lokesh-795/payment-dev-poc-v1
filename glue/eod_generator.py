"""
EOD (End-of-Day) file generator for payment transactions.

This Glue job queries DynamoDB for transactions from a specific date
and generates a CSV file in S3.
"""

import sys
import csv
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional
import boto3
from botocore.exceptions import ClientError

from models import EODRecord

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def validate_environment_variables() -> tuple[str, str]:
    """
    Validates required Glue job arguments are present.
    
    Returns:
        Tuple of (table_name, bucket_name)
        
    Raises:
        ValueError: If required arguments are missing
    """
    from awsglue.utils import getResolvedOptions
    
    try:
        args = getResolvedOptions(sys.argv, ['TRANSACTION_TABLE_NAME', 'EOD_BUCKET_NAME'])
        table_name = args['TRANSACTION_TABLE_NAME']
        bucket_name = args['EOD_BUCKET_NAME']
        logger.info(f"Job arguments validated: table={table_name}, bucket={bucket_name}")
        return table_name, bucket_name
    except Exception as e:
        error_msg = f"Missing required Glue job arguments: TRANSACTION_TABLE_NAME, EOD_BUCKET_NAME"
        logger.error(error_msg)
        raise ValueError(error_msg) from e


def query_transactions_by_date(
    table_name: str,
    date: str,
    max_retries: int = 3
) -> List[EODRecord]:
    """
    Queries DynamoDB for all transactions on a specific date.
    
    Args:
        table_name: DynamoDB table name
        date: Date in YYYY-MM-DD format
        max_retries: Maximum number of retry attempts
        
    Returns:
        List of EODRecord objects
        
    Raises:
        ClientError: If DynamoDB query fails after retries
    """
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(table_name)
    
    records = []
    attempt = 0
    
    while attempt < max_retries:
        try:
            logger.info(f"Querying transactions for date: {date} (attempt {attempt + 1}/{max_retries})")
            
            # Query using GSI on date field
            response = table.query(
                IndexName='date-timestamp-index',
                KeyConditionExpression='#date = :date_val',
                ExpressionAttributeNames={'#date': 'date'},
                ExpressionAttributeValues={':date_val': date}
            )
            
            items = response.get('Items', [])
            
            # Handle pagination
            while 'LastEvaluatedKey' in response:
                logger.info(f"Fetching next page of results...")
                response = table.query(
                    IndexName='date-timestamp-index',
                    KeyConditionExpression='#date = :date_val',
                    ExpressionAttributeNames={'#date': 'date'},
                    ExpressionAttributeValues={':date_val': date},
                    ExclusiveStartKey=response['LastEvaluatedKey']
                )
                items.extend(response.get('Items', []))
            
            # Convert DynamoDB items to EODRecord objects
            for item in items:
                record = EODRecord(
                    transaction_id=item['transaction_id'],
                    timestamp=item['timestamp'],
                    amount=Decimal(item['amount']),
                    currency=item['currency'],
                    customer_email=item['customer_email'],
                    description=item.get('description'),
                    status=item['status']
                )
                records.append(record)
            
            logger.info(f"Successfully retrieved {len(records)} transactions for date {date}")
            return records
            
        except ClientError as e:
            attempt += 1
            error_code = e.response['Error']['Code']
            
            if error_code in ['ProvisionedThroughputExceededException', 'ThrottlingException']:
                if attempt < max_retries:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    logger.warning(f"DynamoDB throttled, retrying in {wait_time} seconds...")
                    import time
                    time.sleep(wait_time)
                else:
                    logger.error(f"DynamoDB query failed after {max_retries} retries: {e}")
                    raise
            else:
                logger.error(f"DynamoDB query failed with error: {e}")
                raise


def format_csv(records: List[EODRecord]) -> str:
    """
    Formats transaction records as CSV string.
    
    Args:
        records: List of EODRecord objects
        
    Returns:
        CSV formatted string with headers
    """
    import io
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write headers
    headers = [
        'transaction_id',
        'timestamp',
        'amount',
        'currency',
        'customer_email',
        'description',
        'status'
    ]
    writer.writerow(headers)
    
    # Write data rows
    for record in records:
        writer.writerow(record.to_csv_row())
    
    csv_content = output.getvalue()
    output.close()
    
    logger.info(f"Formatted {len(records)} records as CSV")
    return csv_content


def write_to_s3(
    bucket_name: str,
    date: str,
    csv_content: str,
    max_retries: int = 3
) -> None:
    """
    Writes CSV content to S3 bucket.
    
    Args:
        bucket_name: S3 bucket name
        date: Date in YYYY-MM-DD format
        csv_content: CSV formatted string
        max_retries: Maximum number of retry attempts
        
    Raises:
        ClientError: If S3 write fails after retries
    """
    s3_client = boto3.client('s3')
    filename = f"eod-files/eod-{date}.csv"
    
    attempt = 0
    
    while attempt < max_retries:
        try:
            logger.info(f"Writing EOD file to S3: s3://{bucket_name}/{filename} (attempt {attempt + 1}/{max_retries})")
            
            s3_client.put_object(
                Bucket=bucket_name,
                Key=filename,
                Body=csv_content.encode('utf-8'),
                ContentType='text/csv'
            )
            
            logger.info(f"Successfully wrote EOD file to S3: s3://{bucket_name}/{filename}")
            return
            
        except ClientError as e:
            attempt += 1
            error_code = e.response['Error']['Code']
            
            if error_code in ['SlowDown', 'ServiceUnavailable']:
                if attempt < max_retries:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    logger.warning(f"S3 throttled, retrying in {wait_time} seconds...")
                    import time
                    time.sleep(wait_time)
                else:
                    logger.error(f"S3 write failed after {max_retries} retries: {e}")
                    raise
            else:
                logger.error(f"S3 write failed with error: {e}")
                raise


def generate_eod_file(date: str, table_name: str, bucket_name: str) -> None:
    """
    Generates EOD CSV file for specified date.
    
    This is the main entry point for the Glue job.
    
    Args:
        date: Date in YYYY-MM-DD format
        table_name: DynamoDB table name
        bucket_name: S3 bucket name for output
        
    Raises:
        Exception: If EOD generation fails
    """
    try:
        logger.info(f"Starting EOD file generation for date: {date}")
        
        # Query transactions
        records = query_transactions_by_date(table_name, date)
        
        # Format as CSV (even if empty, include headers)
        csv_content = format_csv(records)
        
        # Write to S3
        write_to_s3(bucket_name, date, csv_content)
        
        logger.info(f"EOD file generation completed successfully for date: {date}")
        
    except Exception as e:
        logger.error(f"EOD file generation failed: {e}", exc_info=True)
        raise


def main():
    """
    Main entry point for Glue job.
    
    Expects command line arguments:
        --date: Date in YYYY-MM-DD format (optional, defaults to yesterday)
    """
    try:
        # Validate environment variables
        table_name, bucket_name = validate_environment_variables()
        
        # Get date argument (default to yesterday if not provided)
        from awsglue.utils import getResolvedOptions
        
        # Check if date argument is provided
        if '--date' in sys.argv:
            args = getResolvedOptions(sys.argv, ['date'])
            date = args['date']
            logger.info(f"Using provided date: {date}")
        else:
            # Default to yesterday
            yesterday = datetime.utcnow() - timedelta(days=1)
            date = yesterday.strftime('%Y-%m-%d')
            logger.info(f"No date argument provided, using yesterday: {date}")
        
        # Generate EOD file
        generate_eod_file(date, table_name, bucket_name)
        
        logger.info("Glue job completed successfully")
        
    except Exception as e:
        logger.error(f"Glue job failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
