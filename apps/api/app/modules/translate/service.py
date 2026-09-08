import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.translate.models import TranslateRecord, TranslateStatus
from app.modules.convert.service import detect_source_format, estimate_pages, get_date_path

settings = get_settings()


def generate_record_id() -> str:
    return f"TR{uuid.uuid4().hex[:16].upper()}"


def ensure_storage_dir(record_id: str) -> Path:
    date_path = get_date_path()
    abs_dir = Path(settings.STORAGE_ROOT) / "translate" / date_path / record_id
    abs_dir.mkdir(parents=True, exist_ok=True)
    return abs_dir


async def save_upload_file(
    db: Session,
    filename: str,
    content: bytes,
    source_lang: str,
    target_lang: str,
    target_format: str,
    preserve_layout: bool = True,
) -> TranslateRecord:
    record_id = generate_record_id()
    storage_dir = ensure_storage_dir(record_id)
    safe_name = Path(filename).name
    dest = storage_dir / safe_name
    dest.write_bytes(content)

    source_format = detect_source_format(safe_name)
    page_count = estimate_pages(dest, source_format, len(content))
    amount = round(page_count * settings.PRICE_PER_PAGE, 2)
    relative_path = f"translate/{get_date_path()}/{record_id}"

    record = TranslateRecord(
        record_id=record_id,
        original_filename=safe_name,
        stored_path=relative_path,
        source_format=source_format,
        target_format=target_format.lower(),
        source_lang=source_lang or "auto",
        target_lang=target_lang,
        page_count=page_count,
        amount=amount,
        status=TranslateStatus.PENDING,
        preserve_layout=preserve_layout,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def mark_paid(db: Session, record_id: str) -> Optional[TranslateRecord]:
    record = db.query(TranslateRecord).filter(TranslateRecord.record_id == record_id).first()
    if not record:
        return None
    if record.status != TranslateStatus.PENDING:
        return record
    record.status = TranslateStatus.PAID
    record.paid_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def mark_processing(db: Session, record_id: str) -> Optional[TranslateRecord]:
    record = db.query(TranslateRecord).filter(TranslateRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = TranslateStatus.PROCESSING
    db.commit()
    db.refresh(record)
    return record


def complete_translation(
    db: Session,
    record_id: str,
    result_filename: str,
    result_relative_path: str,
    preview_text: str,
) -> Optional[TranslateRecord]:
    record = db.query(TranslateRecord).filter(TranslateRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = TranslateStatus.SUCCESS
    record.result_filename = result_filename
    record.result_path = result_relative_path
    record.preview_text = (preview_text or "")[:8000]
    record.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def fail_translation(db: Session, record_id: str, error: str) -> Optional[TranslateRecord]:
    record = db.query(TranslateRecord).filter(TranslateRecord.record_id == record_id).first()
    if not record:
        return None
    record.status = TranslateStatus.FAILED
    record.error_message = error[:2000]
    record.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record


def get_record(db: Session, record_id: str) -> Optional[TranslateRecord]:
    return db.query(TranslateRecord).filter(TranslateRecord.record_id == record_id).first()


def get_result_file_path(record: TranslateRecord) -> Optional[Path]:
    if not record.result_path or not record.result_filename:
        return None
    return Path(settings.STORAGE_ROOT) / record.result_path / record.result_filename
