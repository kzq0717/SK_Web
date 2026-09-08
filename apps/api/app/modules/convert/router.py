import asyncio
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.convert import service
from app.modules.convert.schemas import (
    ConvertCreateResponse,
    ConvertStatusResponse,
    PayRequest,
    PayResponse,
)
from app.modules.convert.models import RecordStatus
from app.core.config import get_settings

router = APIRouter(prefix="/convert", tags=["convert"])
settings = get_settings()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".markdown", ".txt", ".html", ".htm"}
MAX_SIZE = 50 * 1024 * 1024  # 50MB


@router.post("/upload", response_model=ConvertCreateResponse)
async def upload_file(
    file: UploadFile = File(...),
    target_format: str = Form("markdown"),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名无效")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")

    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过 50MB 限制")

    if len(content) == 0:
        raise HTTPException(status_code=400, detail="空文件")

    record = await service.save_upload_file(
        db=db,
        filename=file.filename,
        content=content,
        target_format=target_format,
    )

    return ConvertCreateResponse(
        record_id=record.record_id,
        original_filename=record.original_filename,
        page_count=record.page_count,
        amount=record.amount,
        target_format=record.target_format,
        status=record.status.value,
    )


@router.post("/pay", response_model=PayResponse)
async def mock_pay(payload: PayRequest, db: Session = Depends(get_db)):
    """
    演示用支付接口。生产环境应替换为微信支付/支付宝回调。
    """
    record = service.mark_paid(db, payload.record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    if record.status == RecordStatus.PAID:
        # 触发异步转换（演示中使用后台任务模拟）
        asyncio.create_task(_run_conversion_task(payload.record_id))

    return PayResponse(
        record_id=record.record_id,
        status=record.status.value,
        amount=record.amount,
        message="支付成功，已开始转换",
    )


@router.get("/status/{record_id}", response_model=ConvertStatusResponse)
def get_status(record_id: str, db: Session = Depends(get_db)):
    record = service.get_record(db, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    return ConvertStatusResponse(
        record_id=record.record_id,
        status=record.status.value,
        page_count=record.page_count,
        amount=record.amount,
        original_filename=record.original_filename,
        target_format=record.target_format,
        markdown_preview=record.markdown_preview,
        result_filename=record.result_filename,
        error_message=record.error_message,
        created_at=record.created_at,
        paid_at=record.paid_at,
        finished_at=record.finished_at,
    )


@router.get("/download/{record_id}")
def download_result(record_id: str, db: Session = Depends(get_db)):
    record = service.get_record(db, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    if record.status != RecordStatus.SUCCESS:
        raise HTTPException(status_code=400, detail="文件尚未转换完成")

    file_path = service.get_result_file_path(record)
    if not file_path or not file_path.exists():
        raise HTTPException(status_code=404, detail="结果文件不存在")

    return FileResponse(
        path=str(file_path),
        filename=record.result_filename,
        media_type="application/octet-stream",
    )


async def _run_conversion_task(record_id: str):
    """
    演示转换任务。生产环境应放入 Celery / ARQ 等任务队列，
    并调用 markitdown / docling / pandoc 完成真实转换。
    """
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        service.mark_processing(db, record_id)
        await asyncio.sleep(2.5)  # 模拟耗时

        record = service.get_record(db, record_id)
        if not record:
            return

        # 读取原文件生成简单 Markdown 预览（演示）
        src_dir = Path(settings.STORAGE_ROOT) / record.stored_path
        src_file = src_dir / record.original_filename
        preview = f"# {record.original_filename}\n\n"
        preview += f"- Record ID: {record.record_id}\n"
        preview += f"- Source: {record.source_format}\n"
        preview += f"- Target: {record.target_format}\n"
        preview += f"- Pages: {record.page_count}\n\n"
        preview += "（生产环境此处将调用开源模型完成真实 Markdown 转换，再输出目标格式）\n"

        if src_file.exists() and record.source_format in ("markdown", "txt", "html"):
            try:
                text = src_file.read_text(encoding="utf-8", errors="ignore")
                preview = text[:6000]
            except Exception:
                pass

        # 写出结果文件
        base = Path(record.original_filename).stem
        if record.target_format == "txt":
            result_name = f"{base}_converted.txt"
            content = preview.encode("utf-8")
        elif record.target_format == "html":
            result_name = f"{base}_converted.html"
            content = f"<!DOCTYPE html><html><body><pre>{preview}</pre></body></html>".encode("utf-8")
        else:
            result_name = f"{base}_converted.md"
            content = preview.encode("utf-8")

        result_path = src_dir / result_name
        result_path.write_bytes(content)

        service.complete_conversion(
            db=db,
            record_id=record_id,
            result_filename=result_name,
            result_relative_path=record.stored_path,
            markdown_preview=preview,
        )
    except Exception as e:
        service.fail_conversion(db, record_id, str(e))
    finally:
        db.close()
