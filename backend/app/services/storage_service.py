from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


def _get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name="us-east-1",
    )


def upload_media_artifact(local_path: Path, object_key: str, content_type: str) -> str:
    """Upload artifact to S3-compatible storage (RustFS), falling back to local store if offline."""
    try:
        client = _get_s3_client()
        try:
            client.head_bucket(Bucket=settings.s3_bucket)
        except ClientError:
            client.create_bucket(Bucket=settings.s3_bucket)
        client.upload_file(
            str(local_path),
            settings.s3_bucket,
            object_key,
            ExtraArgs={"ContentType": content_type},
        )
        return f"s3://{settings.s3_bucket}/{object_key}"
    except (BotoCoreError, ClientError, OSError):
        fallback_dir = Path(settings.local_media_dir)
        fallback_path = fallback_dir / object_key
        fallback_path.parent.mkdir(parents=True, exist_ok=True)
        fallback_path.write_bytes(local_path.read_bytes())
        return f"local://{object_key}"


def read_media_artifact(artifact_uri: str) -> bytes:
    """Read artifact bytes from s3:// or local:// URI."""
    if artifact_uri.startswith("s3://"):
        without_scheme = artifact_uri.removeprefix("s3://")
        bucket, key = without_scheme.split("/", 1)
        client = _get_s3_client()
        resp = client.get_object(Bucket=bucket, Key=key)
        return resp["Body"].read()

    if artifact_uri.startswith("local://"):
        key = artifact_uri.removeprefix("local://")
        return (Path(settings.local_media_dir) / key).read_bytes()

    raise ValueError(f"Unsupported artifact URI scheme: {artifact_uri}")
