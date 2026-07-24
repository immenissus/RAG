import uuid

import boto3
from botocore.config import Config

from app.config import settings


def get_s3_client():
    kwargs = {"region_name": settings.aws_region}
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url
    return boto3.client("s3", config=Config(signature_version="s3v4"), **kwargs)


def generate_presigned_upload_url(filename: str) -> tuple[str, str]:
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
    return s3_key, presigned_url


def get_presigned_download_url(s3_key: str) -> str:
    client = get_s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": s3_key},
        ExpiresIn=3600,
    )


def download_file(s3_key: str) -> bytes:
    client = get_s3_client()
    response = client.get_object(Bucket=settings.s3_bucket, Key=s3_key)
    return response["Body"].read()
