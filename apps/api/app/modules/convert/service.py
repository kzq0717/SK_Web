import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.convert.models import ConvertRecord, RecordStatus

settings = get_settings()


def generate_record_id() -> str:
    return f"RC{uuid.uuid4().hex[:16].upper()}"


def get_date_path() -> str:
    now = datetime.utcnow()
    return f"{now.year:04d}/{now.month:02d}/{now.day:02d}"


def ensure_storage_dir(record_id: str) -> Path:
    """Create and return absolute path: STORAGE_ROOT/yyyy/mm/dd/recordId/"""
    date_path = get_date_path()
    abs_dir = Path(settings.STORAGE_ROOT) / date_path / record_id
    abs_dir.mkdir(parents=True, exist_ok=True)
    return abs_dir


def detect_source_format(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    mapping = {
        "pdf": "pdf",
        "docx": "docx",
        "doc": "doc",
        "md": "markdown",
        "markdown": "markdown",
        "txt": "txt",
        "html": "html",
        "htm": "html",
    }
    return mapping.get(ext, "unknown")


def estimate_pages(file_path: Path, source_format: str, file_size: int) -> int:
    """Accurate page count for PDF; size-based estimate otherwise."""
    from app.modules.convert.converter import estimate_pages as _estimate

    return _estimate(file_path, source_format, file_size)


async def save_upload_file(
    db: Session,
    filename: str,
    content: bytes,
    target_format: str,
) -> ConvertRecord:
    record_id = generate_record_id()
    storage_dir = ensure_storage_dir(record_id)
    safe_name = Path(filename).name
    dest = storage_dir / safe_name
    dest.write_bytes(content)

    source_format = detect_source_format(safe_name)
    page_count = estimate_pages(dest, source_format, len(content))
    amount = round(page_count * settings.PRICE_PER_PAGE, 2)
    relative_path = f"{get_date_path()}/{record_id}"

    from app.modules.convert.converter import detect_scan_and_warning

    is_scanned, quality_warning = detect_scan_and_warning(dest, source_format)

    record = ConvertRecord(
        record_id=record_id,
        original_filename=safe_name,
        stored_path=relative_path,
        source_format=source_format,
        target_format=target_format.lower(),
        page_count=page_count,
        amount=amount,
        status=RecordStatus.PENDING,
        is_scanned=is_scanned,
        quality_warning=quality_warning,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def mark_paid(db: Session, record_id: str) -> Optional[ConvertRecord]:
    record = db.query(ConvertRecord).filter(ConvertRecord.record_id == record_id).first()
    if not record:
        return None
    if record.status != RecordStatus.PENDING:
        return record  # already processed
    record.status = RecordStatus.PAID
    record.paid_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def mark_processing(db: Session, record_id: str) -> Optional[ConvertRecord]:
    record = db.query(ConvertRecord).filter(ConvertRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = RecordStatus.PROCESSING
    db.commit()
    db.refresh(record)
    return record


def complete_conversion(
    db: Session,
    record_id: str,
    result_filename: str,
    result_relative_path: str,
    markdown_preview: str,
    is_scanned: bool = False,
    quality_warning: Optional[str] = None,
) -> Optional[ConvertRecord]:
    record = db.query(ConvertRecord).filter(ConvertRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = RecordStatus.SUCCESS
    record.result_filename = result_filename
    record.result_path = result_relative_path
    record.markdown_preview = markdown_preview[:8000] if markdown_preview else None
    if is_scanned:
        record.is_scanned = True
    if quality_warning:
        record.quality_warning = quality_warning
    record.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def fail_conversion(db: Session, record_id: str, error: str) -> Optional[ConvertRecord]:
    record = db.query(ConvertRecord).filter(ConvertRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = RecordStatus.FAILED
    record.error_message = error[:2000]
    record.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def get_record(db: Session, record_id: str) -> Optional[ConvertRecord]:
    return db.query(ConvertRecord).filter(ConvertRecord.record_id == record_id).first()


def get_result_file_path(record: ConvertRecord) -> Optional[Path]:
    if not record.result_path or not record.result_filename:
        return None
    return Path(settings.STORAGE_ROOT) / record.result_path / record.result_filename
