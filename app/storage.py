"""
Cloudflare R2 storage helper. Uses the S3-compatible API via boto3.
Falls back to local disk if R2 is not configured (for local dev).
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
    """
    Uploads a file. If R2 is configured, uploads there.
    Otherwise falls back to local `uploads/` folder.
    Returns { url, key, storage }.
    """
    ext = Path(original_filename or "").suffix.lower() or ".bin"
    key = f"uploads/{uuid.uuid4().hex}{ext}"

    if _r2_enabled():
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

    # --- Fallback: local disk (development) ---
    local_dir = Path(settings.upload_dir)
    local_dir.mkdir(exist_ok=True, parents=True)
    local_name = key.split("/")[-1]
    local_path = local_dir / local_name
    local_path.write_bytes(file_bytes)
    return {"url": f"/uploads/{local_name}", "key": key, "storage": "local"}