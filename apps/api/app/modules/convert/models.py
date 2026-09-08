from datetime import datetime
from typing import Optional

from sqlalchemy import String, Integer, Float, DateTime, Text, Boolean, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
import enum

from app.db.session import Base


class RecordStatus(str, enum.Enum):
    PENDING = "pending"          # 已创建，待支付
    PAID = "paid"                # 已支付，待转换
    PROCESSING = "processing"    # 转换中
    SUCCESS = "success"          # 成功
    FAILED = "failed"            # 失败


class ConvertRecord(Base):
    __tablename__ = "convert_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(1024), nullable=False)  # relative path yyyy/mm/dd/recordId/
    source_format: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    target_format: Mapped[str] = mapped_column(String(32), nullable=False)

    page_count: Mapped[int] = mapped_column(Integer, default=1)
    amount: Mapped[float] = mapped_column(Float, default=0.0)

    status: Mapped[str] = mapped_column(
        SAEnum(RecordStatus), default=RecordStatus.PENDING, nullable=False, index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Scan / OCR
    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False)
    quality_warning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # result
    result_filename: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    result_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    markdown_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<ConvertRecord {self.record_id} status={self.status}>"
