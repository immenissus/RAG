import os
import uuid

import boto3

from app.config import settings


def _get_s3_kwargs():
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
    if settings.aws_secret_access_key:
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url
    return kwargs


def save_file(file_content: bytes, filename: str) -> tuple[str, str]:
    document_id = str(uuid.uuid4())
    if settings.storage_backend == "s3":
        return _save_to_s3(file_content, filename, document_id)
    return _save_to_local(file_content, filename, document_id)


def _save_to_local(file_content: bytes, filename: str, document_id: str) -> tuple[str, str]:
    os.makedirs(settings.local_storage_path, exist_ok=True)
    path = os.path.join(settings.local_storage_path, f"{document_id}_{filename}")
    with open(path, "wb") as f:
        f.write(file_content)
    return document_id, path


def _save_to_s3(file_content: bytes, filename: str, document_id: str) -> tuple[str, str]:
    key = f"pdfs/{document_id}/{filename}"
    s3 = boto3.client("s3", **_get_s3_kwargs())
    s3.put_object(Bucket=settings.s3_bucket, Key=key, Body=file_content)
    return document_id, f"s3://{settings.s3_bucket}/{key}"


def delete_file(path: str):
    if path.startswith("s3://"):
        parts = path.replace("s3://", "").split("/", 1)
        bucket, key = parts[0], parts[1]
        s3 = boto3.client("s3", **_get_s3_kwargs())
        s3.delete_object(Bucket=bucket, Key=key)
    elif os.path.exists(path):
        os.remove(path)
