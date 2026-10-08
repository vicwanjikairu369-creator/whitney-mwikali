"""
Cloudflare R2 storage helper — uses the S3-compatible API via boto3.
No local filesystem writes (Vercel-safe).
"""

import uuid
from pathlib import Path

import boto3
from botocore.config import Config

from .config import settings


def _r2_enabled() -> bool:
    return bool(settings.r2_access_key_id and settings.r2_endpoint and settings.r2_bucket)


def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )


def upload_file(file_bytes: bytes, original_filename: str, content_type: str) -> dict:
    """Upload to Cloudflare R2. Raises if R2 is not configured."""
    if not _r2_enabled():
        raise RuntimeError(
            "Cloudflare R2 is not configured. "
            "Set R2_ACCESS_KEY_ID, R2_ENDPOINT, and R2_BUCKET in your environment."
        )

    ext = Path(original_filename or "").suffix.lower() or ".bin"
    key = f"uploads/{uuid.uuid4().hex}{ext}"

    client = _client()
    client.put_object(
        Bucket=settings.r2_bucket,
        Key=key,
        Body=file_bytes,
        ContentType=content_type,
    )

    base = settings.r2_public_url.rstrip("/")
    url = f"{base}/{key}" if base else f"{settings.r2_endpoint.rstrip('/')}/{settings.r2_bucket}/{key}"
    return {"url": url, "key": key, "storage": "r2"}


def delete_file(key: str) -> bool:
    """Delete a file from R2. Returns True on success."""
    if not _r2_enabled():
        return False
    try:
        _client().delete_object(Bucket=settings.r2_bucket, Key=key)
        return True
    except Exception as e:
        print(f"[STORAGE] Delete failed: {e}")
        return False