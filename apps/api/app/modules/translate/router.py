import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.progress import progress_clear, progress_get, progress_log
from app.db.session import get_db
from app.modules.translate import service
from app.modules.translate.models import TranslateStatus
from app.modules.translate.schemas import (
    TranslateCreateResponse,
    TranslatePayRequest,
    TranslatePayResponse,
    TranslateStatusResponse,
)

router = APIRouter(prefix="/translate", tags=["translate"])
settings = get_settings()

# Prevent asyncio.create_task from being garbage-collected mid-flight
_bg_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".markdown", ".txt", ".html", ".htm"}
MAX_SIZE = 50 * 1024 * 1024


@router.post("/upload", response_model=TranslateCreateResponse)
async def upload_file(
    file: UploadFile = File(...),
    source_lang: str = Form("auto"),
    target_lang: str = Form("en"),
    target_format: str = Form("docx"),
    preserve_layout: bool = Form(True),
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
    if not content:
        raise HTTPException(status_code=400, detail="空文件")

    if not target_lang or target_lang.lower() in ("auto", ""):
        raise HTTPException(status_code=400, detail="请指定目标语言 target_lang")

    record = await service.save_upload_file(
        db=db,
        filename=file.filename,
        content=content,
        source_lang=source_lang,
        target_lang=target_lang,
        target_format=target_format,
        preserve_layout=preserve_layout,
    )

    payment_required = bool(settings.PAYMENT_ENABLED)
    return TranslateCreateResponse(
        record_id=record.record_id,
        original_filename=record.original_filename,
        page_count=record.page_count,
        amount=record.amount,
        source_lang=record.source_lang,
        target_lang=record.target_lang,
        target_format=record.target_format,
        status=record.status.value,
        preserve_layout=record.preserve_layout,
        payment_required=payment_required,
        message=(
            "上传成功，将尽量保持原版式进行翻译"
            if payment_required
            else "上传成功，支付已关闭，可直接开始翻译"
        ),
    )


@router.post("/pay", response_model=TranslatePayResponse)
async def mock_pay(payload: TranslatePayRequest, db: Session = Depends(get_db)):
    """
    支付 / 开始翻译。PAYMENT_ENABLED=false 时跳过支付直接开始。
    """
    record = service.mark_paid(db, payload.record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")

    status_val = record.status.value if hasattr(record.status, "value") else str(record.status)
    # Start job when paid or still pending (debug re-entry)
    if status_val in ("paid", "pending", "processing"):
        if status_val == "pending":
            service.mark_paid(db, payload.record_id)
        progress_clear(payload.record_id)
        progress_log(payload.record_id, "已接收开始指令，调度翻译任务…")
        _spawn(_run_translate_task(payload.record_id))
        progress_log(payload.record_id, "后台任务已入队（spawn ok）")

    payment_required = bool(settings.PAYMENT_ENABLED)
    return TranslatePayResponse(
        record_id=record.record_id,
        status=status_val,
        amount=0.0 if not payment_required else record.amount,
        payment_required=payment_required,
        message=(
            "支付成功，已开始翻译"
            if payment_required
            else "支付已关闭（PAYMENT_ENABLED=false），已直接开始翻译"
        ),
    )


@router.get("/status/{record_id}", response_model=TranslateStatusResponse)
def get_status(record_id: str, db: Session = Depends(get_db)):
    record = service.get_record(db, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    status_val = record.status.value if hasattr(record.status, "value") else str(record.status)
    return TranslateStatusResponse(
        record_id=record.record_id,
        status=status_val,
        page_count=record.page_count,
        amount=record.amount,
        original_filename=record.original_filename,
        source_lang=record.source_lang,
        target_lang=record.target_lang,
        target_format=record.target_format,
        preserve_layout=bool(record.preserve_layout),
        preview_text=record.preview_text,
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
    if record.status != TranslateStatus.SUCCESS:
        raise HTTPException(status_code=400, detail="翻译尚未完成")
    path = service.get_result_file_path(record)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="结果文件不存在")
    return FileResponse(
        path=str(path),
        filename=record.result_filename,
        media_type="application/octet-stream",
    )


async def _run_translate_task(record_id: str):
    from app.db.session import SessionLocal
    from app.modules.translate.layout import translate_file_preserve_layout

    progress_log(record_id, "翻译 worker 已进入 _run_translate_task")
    db = SessionLocal()
    try:
        service.mark_processing(db, record_id)
        progress_log(record_id, "状态 → processing")
        await asyncio.sleep(0.2)

        record = service.get_record(db, record_id)
        if not record:
            progress_log(record_id, "错误：数据库中无此 record")
            return

        src_dir = Path(settings.STORAGE_ROOT) / record.stored_path
        src_file = src_dir / record.original_filename
        progress_log(record_id, f"源路径检查：{src_file}")
        if not src_file.exists():
            raise FileNotFoundError(f"源文件不存在: {src_file}")

        base = Path(record.original_filename).stem
        progress_log(
            record_id,
            f"开始翻译 {record.original_filename} · {record.source_lang}→{record.target_lang} → {record.target_format}",
        )

        result_path, preview = await asyncio.to_thread(
            translate_file_preserve_layout,
            src_file,
            record.source_format or "txt",
            record.source_lang,
            record.target_lang,
            record.target_format,
            src_dir,
            base,
            record_id,
        )

        progress_log(record_id, f"翻译成功：{result_path.name}")
        service.complete_translation(
            db=db,
            record_id=record_id,
            result_filename=result_path.name,
            result_relative_path=record.stored_path,
            preview_text=preview,
        )
    except Exception as e:
        progress_log(record_id, f"翻译失败：{type(e).__name__}: {e}")
        try:
            service.fail_translation(db, record_id, str(e))
        except Exception:
            pass
    finally:
        db.close()
