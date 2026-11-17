"""S3-compatible object storage (RustFS locally, Supabase Storage hosted).

Bucket is private; clients get short-lived presigned URLs (docs/03-architecture.md §4.6).
"""

from functools import lru_cache
from typing import Any, Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def presigned_get_url(self, key: str, ttl_seconds: int | None = None) -> str: ...


class S3Storage:
    def __init__(self) -> None:
        s = get_settings()
        self.bucket = s.s3_bucket
        self.default_ttl = s.presigned_url_ttl_seconds
        common: dict[str, Any] = {
            "region_name": s.s3_region,
            "aws_access_key_id": s.s3_access_key,
            "aws_secret_access_key": s.s3_secret_key,
            "config": Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        }
        self._client = boto3.client("s3", endpoint_url=s.s3_endpoint_url, **common)
        # Presigned URLs must use the host the *browser* can reach (e.g. localhost:9000
        # while the API talks to storage:9000 inside docker).
        public = s.s3_public_endpoint_url or s.s3_endpoint_url
        self._presign_client = boto3.client("s3", endpoint_url=public, **common)

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes:
        obj = self._client.get_object(Bucket=self.bucket, Key=key)
        body: bytes = obj["Body"].read()
        return body

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=key)

    def presigned_get_url(self, key: str, ttl_seconds: int | None = None) -> str:
        url: str = self._presign_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=ttl_seconds or self.default_ttl,
        )
        return url


class MemoryStorage:
    """In-process storage for tests."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    def get(self, key: str) -> bytes:
        return self.objects[key][0]

    def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    def presigned_get_url(self, key: str, ttl_seconds: int | None = None) -> str:
        return f"memory://{key}"


@lru_cache
def _s3_storage() -> S3Storage:
    return S3Storage()


def get_storage() -> Storage:
    return _s3_storage()
