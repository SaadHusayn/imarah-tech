import uuid
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.common.enums import FileKind
from app.common.repository import TenantRepository
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.images import InvalidImage, process_image
from app.core.storage import Storage
from app.modules.files.models import StoredFile

PDF_MAGIC = b"%PDF-"


class FileRepository(TenantRepository[StoredFile]):
    model = StoredFile
    not_found_message = "File not found"


def _key(org_id: uuid.UUID, kind: FileKind, ext: str, suffix: str = "") -> str:
    now = datetime.now(UTC)
    return f"org/{org_id}/{kind.value}/{now:%Y}/{now:%m}/{uuid.uuid4()}{suffix}.{ext}"


def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(
            f"File exceeds {max_bytes // (1024 * 1024)} MB limit",
            code="FILE_TOO_LARGE",
            status_code=413,
        )
    if not data:
        raise AppError("File is empty", code="FILE_EMPTY", status_code=422)
    return data


def save_upload(
    db: Session,
    storage: Storage,
    *,
    organization_id: uuid.UUID,
    kind: FileKind,
    upload: UploadFile,
    uploaded_by: uuid.UUID | None,
    allow_pdf: bool = False,
    keep_transparency: bool = False,
) -> StoredFile:
    """Validate, normalise and store an uploaded image (or PDF when allowed)."""
    s = get_settings()
    max_bytes = s.max_document_bytes if allow_pdf else s.max_image_bytes
    raw = _read_limited(upload, max_bytes)

    if allow_pdf and raw.startswith(PDF_MAGIC):
        key = _key(organization_id, kind, "pdf")
        storage.put(key, raw, "application/pdf")
        record = StoredFile(
            storage_key=key,
            kind=kind.value,
            original_name=upload.filename,
            mime_type="application/pdf",
            size_bytes=len(raw),
            uploaded_by=uploaded_by,
        )
    else:
        try:
            img = process_image(
                raw,
                max_dimension=s.image_max_dimension,
                thumb_dimension=s.thumbnail_dimension,
                keep_transparency=keep_transparency,
            )
        except InvalidImage as exc:
            accepted = "JPEG, PNG, WebP" + (" or PDF" if allow_pdf else "")
            raise AppError(
                f"Unsupported file. Accepted: {accepted}",
                code="UNSUPPORTED_FILE_TYPE",
                status_code=415,
            ) from exc
        key = _key(organization_id, kind, img.extension)
        thumb_key = key.rsplit(".", 1)[0] + "_thumb." + img.extension
        storage.put(key, img.data, img.mime_type)
        storage.put(thumb_key, img.thumbnail, img.mime_type)
        record = StoredFile(
            storage_key=key,
            thumbnail_key=thumb_key,
            kind=kind.value,
            original_name=upload.filename,
            mime_type=img.mime_type,
            size_bytes=len(img.data),
            width=img.width,
            height=img.height,
            uploaded_by=uploaded_by,
        )

    FileRepository(db, organization_id).add(record)
    return record


def file_urls(storage: Storage, f: StoredFile) -> tuple[str, str | None]:
    url = storage.presigned_get_url(f.storage_key)
    thumb = storage.presigned_get_url(f.thumbnail_key) if f.thumbnail_key else None
    return url, thumb
