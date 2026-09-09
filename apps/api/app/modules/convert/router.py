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
from app.core.logging_config import get_logger

router = APIRouter(prefix="/convert", tags=["convert"])
settings = get_settings()
logger = get_logger(__name__)

_bg_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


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
    logger.info(
        "upload ok record_id=%s file=%s pages=%s target=%s scanned=%s",
        record.record_id,
        record.original_filename,
        record.page_count,
        record.target_format,
        record.is_scanned,
    )

    payment_required = bool(settings.PAYMENT_ENABLED)
    msg = "上传成功，请支付后开始转换" if payment_required else "上传成功，支付已关闭，可直接开始转换"
    if record.is_scanned and record.quality_warning:
        msg = record.quality_warning

    return ConvertCreateResponse(
        record_id=record.record_id,
        original_filename=record.original_filename,
        page_count=record.page_count,
        amount=record.amount,
        target_format=record.target_format,
        status=record.status.value,
        is_scanned=bool(record.is_scanned),
        quality_warning=record.quality_warning,
        payment_required=payment_required,
        message=msg,
    )


@router.post("/pay", response_model=PayResponse)
async def mock_pay(payload: PayRequest, db: Session = Depends(get_db)):
    """
    支付 / 开始转换接口。

    - PAYMENT_ENABLED=true：模拟支付成功后触发转换（生产可替换为微信/支付宝回调）
    - PAYMENT_ENABLED=false：跳过支付，直接标记并开始转换（便于本地调试）
    """
    record = service.mark_paid(db, payload.record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    status_val = record.status.value if hasattr(record.status, "value") else str(record.status)
    if status_val in ("paid", "pending", "processing"):
        _spawn(_run_conversion_task(payload.record_id))

    payment_required = bool(settings.PAYMENT_ENABLED)
    msg = (
        "支付成功，已开始转换"
        if payment_required
        else "支付已关闭（PAYMENT_ENABLED=false），已直接开始转换"
    )

    return PayResponse(
        record_id=record.record_id,
        status=record.status.value,
        amount=0.0 if not payment_required else record.amount,
        payment_required=payment_required,
        message=msg,
    )


@router.get("/status/{record_id}", response_model=ConvertStatusResponse)
def get_status(record_id: str, db: Session = Depends(get_db)):
    from app.core.progress import progress_get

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
        is_scanned=bool(record.is_scanned),
        quality_warning=record.quality_warning,
        markdown_preview=record.markdown_preview,
        result_filename=record.result_filename,
        error_message=record.error_message,
        progress_logs=progress_get(record_id),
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
    真实转换任务：源文件 → Markdown → 目标格式。
    使用 pandoc / pdftotext / pypdf。
    生产环境建议迁移至 Celery / ARQ 等任务队列。
    """
    from app.db.session import SessionLocal
    from app.modules.convert.converter import convert_file
    from app.core.progress import progress_clear, progress_log

    db = SessionLocal()
    progress_clear(record_id)
    progress_log(record_id, "转换任务已启动 · 初始化引擎")
    logger.info("conversion task start record_id=%s", record_id)
    try:
        service.mark_processing(db, record_id)
        await asyncio.sleep(0.3)

        record = service.get_record(db, record_id)
        if not record:
            logger.error("conversion task: record not found %s", record_id)
            return

        src_dir = Path(settings.STORAGE_ROOT) / record.stored_path
        src_file = src_dir / record.original_filename
        if not src_file.exists():
            raise FileNotFoundError(f"源文件不存在: {src_file}")

        base = Path(record.original_filename).stem
        progress_log(
            record_id,
            f"读取源文件 {record.original_filename} → 目标 {record.target_format}",
        )
        if record.source_format == "pdf":
            progress_log(record_id, "PDF 管线：文本抽取 / 样式还原 / 内嵌图…")
        else:
            progress_log(record_id, "通用管线：中间格式解析中…")

        result_path, preview, scanned, warning = await asyncio.to_thread(
            convert_file,
            src_file,
            record.source_format or "unknown",
            record.target_format,
            src_dir,
            base,
        )
        progress_log(
            record_id,
            f"转换完成 · 输出 {result_path.name} · {result_path.stat().st_size if result_path.exists() else 0} bytes",
        )
        if scanned:
            progress_log(record_id, "检测到扫描件路径 / OCR 已处理")
        if warning:
            progress_log(record_id, f"提示：{warning[:120]}")

        service.complete_conversion(
            db=db,
            record_id=record_id,
            result_filename=result_path.name,
            result_relative_path=record.stored_path,
            markdown_preview=preview,
            is_scanned=scanned,
            quality_warning=warning,
        )
        progress_log(record_id, "任务结束 · 可下载结果")
    except Exception as e:
        logger.exception("conversion failed record_id=%s error=%s", record_id, e)
        progress_log(record_id, f"转换失败：{e}")
        service.fail_conversion(db, record_id, str(e))
    finally:
        db.close()
