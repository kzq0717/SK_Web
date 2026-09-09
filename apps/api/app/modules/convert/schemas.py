from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ConvertCreateResponse(BaseModel):
    record_id: str
    original_filename: str
    page_count: int
    amount: float
    target_format: str
    status: str
    is_scanned: bool = False
    quality_warning: Optional[str] = None
    payment_required: bool = True
    message: str = "上传成功，请支付后开始转换"


class PayRequest(BaseModel):
    record_id: str


class PayResponse(BaseModel):
    record_id: str
    status: str
    amount: float
    payment_required: bool = True
    message: str


class ConvertStatusResponse(BaseModel):
    record_id: str
    status: str
    page_count: int
    amount: float
    original_filename: str
    target_format: str
    is_scanned: bool = False
    quality_warning: Optional[str] = None
    markdown_preview: Optional[str] = None
    result_filename: Optional[str] = None
    error_message: Optional[str] = None
    progress_logs: list[str] = []
    created_at: datetime
    paid_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class ConvertRecordListItem(BaseModel):
    record_id: str
    original_filename: str
    target_format: str
    page_count: int
    amount: float
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
