import logging
import uuid

import boto3
from botocore.config import Config

from app.config import settings
from app.exceptions import StorageError

logger = logging.getLogger(__name__)


def get_s3_client():
    kwargs = {
        "region_name": settings.aws_region,
    }
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
    if settings.aws_secret_access_key:
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url
    return boto3.client("s3", config=Config(signature_version="s3v4"), **kwargs)


def generate_presigned_upload_url(filename: str) -> tuple[str, str]:
    try:
        document_id = str(uuid.uuid4())
        s3_key = f"uploads/{document_id}/{filename}"
        client = get_s3_client()
        presigned_url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.s3_bucket,
                "Key": s3_key,
                "ContentType": "application/pdf",
            },
            ExpiresIn=3600,
        )
        logger.info("presigned_url_generated bucket=%s key=%s", settings.s3_bucket, s3_key)
        return s3_key, presigned_url
    except Exception as e:
        logger.error("presigned_url_failed bucket=%s filename=%s error=%s", settings.s3_bucket, filename, str(e), exc_info=True)
        raise StorageError(detail=f"Failed to generate upload URL: {str(e)}") from e


def get_presigned_download_url(s3_key: str) -> str:
    try:
        client = get_s3_client()
        url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.s3_bucket, "Key": s3_key},
            ExpiresIn=3600,
        )
        return url
    except Exception as e:
        logger.error("presigned_download_failed bucket=%s key=%s error=%s", settings.s3_bucket, s3_key, str(e), exc_info=True)
        raise StorageError(detail=f"Failed to generate download URL: {str(e)}") from e


def download_file(s3_key: str) -> bytes:
    try:
        client = get_s3_client()
        response = client.get_object(Bucket=settings.s3_bucket, Key=s3_key)
        content = response["Body"].read()
        logger.info("file_downloaded bucket=%s key=%s bytes=%d", settings.s3_bucket, s3_key, len(content))
        return content
    except Exception as e:
        logger.error("file_download_failed bucket=%s key=%s error=%s", settings.s3_bucket, s3_key, str(e), exc_info=True)
        raise StorageError(detail=f"Failed to download file from S3: {str(e)}") from e
