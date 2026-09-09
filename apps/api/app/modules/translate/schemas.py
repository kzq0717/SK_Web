from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class TranslateCreateResponse(BaseModel):
    record_id: str
    original_filename: str
    page_count: int
    amount: float
    source_lang: str
    target_lang: str
    target_format: str
    status: str
    preserve_layout: bool = True
    payment_required: bool = True
    message: str = "上传成功，请支付后开始翻译"


class TranslatePayRequest(BaseModel):
    record_id: str


class TranslatePayResponse(BaseModel):
    record_id: str
    status: str
    amount: float
    payment_required: bool = True
    message: str


class TranslateStatusResponse(BaseModel):
    record_id: str
    status: str
    page_count: int
    amount: float
    original_filename: str
    source_lang: str
    target_lang: str
    target_format: str
    preserve_layout: bool = True
    preview_text: Optional[str] = None
    result_filename: Optional[str] = None
    error_message: Optional[str] = None
    progress_logs: list[str] = []
    created_at: datetime
    paid_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
