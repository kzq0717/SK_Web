from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.quiz import service
from app.modules.quiz.catalog import get_catalog
from app.modules.quiz.pdf_export import build_quiz_pdf, safe_filename
from app.modules.quiz.zitie_pdf import build_zitie_pdf, is_zitie_set
from app.modules.quiz.fonts_util import list_system_fonts
from app.modules.quiz.schemas import (
    QuizGenerateRequest,
    QuizItemOut,
    QuizSetListItem,
    QuizSetOut,
)

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.get("/catalog")
def catalog():
    """科目 / 年级 / 题型目录（前端向导用）。"""
    return get_catalog()


@router.get("/fonts")
def fonts():
    """本机已安装字体列表（字帖可选）。"""
    return {"fonts": list_system_fonts()}


@router.post("/generate", response_model=QuizSetOut)
def generate(body: QuizGenerateRequest, db: Session = Depends(get_db)):
    try:
        qset = service.create_quiz_set(
            db,
            subject=body.subject,
            grade=body.grade,
            skill_code=body.skill_code,
            count=body.count,
            columns=body.columns,
            seed=body.seed,
            title=body.title,
            content=body.content,
            grid_type=body.grid_type or "tian",
            trace=body.trace if body.trace is not None else True,
            font_path=body.font_path,
            style=getattr(body, "style", None) or "trace",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    items = service.list_items(db, qset.set_id)
    return QuizSetOut(
        set_id=qset.set_id,
        subject=qset.subject,
        grade=qset.grade,
        skill_code=qset.skill_code,
        skill_label=qset.skill_label,
        title=qset.title,
        count=qset.count,
        columns=qset.columns,
        created_at=qset.created_at,
        items=[
            QuizItemOut(
                seq=it.seq,
                prompt=it.prompt,
                answer=it.answer,
                analysis=it.analysis,
            )
            for it in items
        ],
    )


@router.get("/sets", response_model=list[QuizSetListItem])
def list_sets(db: Session = Depends(get_db), limit: int = 30):
    rows = service.list_sets(db, limit=min(limit, 100))
    return [
        QuizSetListItem(
            set_id=r.set_id,
            subject=r.subject,
            grade=r.grade,
            skill_label=r.skill_label,
            title=r.title,
            count=r.count,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/sets/{set_id}", response_model=QuizSetOut)
def get_set(set_id: str, db: Session = Depends(get_db)):
    qset = service.get_set(db, set_id)
    if not qset:
        raise HTTPException(status_code=404, detail="练习不存在")
    items = service.list_items(db, set_id)
    return QuizSetOut(
        set_id=qset.set_id,
        subject=qset.subject,
        grade=qset.grade,
        skill_code=qset.skill_code,
        skill_label=qset.skill_label,
        title=qset.title,
        count=qset.count,
        columns=qset.columns,
        created_at=qset.created_at,
        items=[
            QuizItemOut(
                seq=it.seq,
                prompt=it.prompt,
                answer=it.answer,
                analysis=it.analysis,
            )
            for it in items
        ],
    )


def _render_print_html(
    title: str,
    skill_label: str,
    items: list,
    columns: int,
    with_answers: bool,
    show_seq: bool = False,
) -> str:
    cols = max(1, min(columns, 4))
    cells = []
    for it in items:
        ans = f'<span class="ans">（{it.answer}）</span>' if with_answers else ""
        no = f'<span class="no">{it.seq}.</span> ' if show_seq else ""
        cells.append(
            f'<div class="q">{no}'
            f'<span class="prompt">{it.prompt}</span>{ans}</div>'
        )
    body = "\n".join(cells)
    mode = "答案卷" if with_answers else "练习卷"
    body_fs = 11 if cols >= 4 else (12 if cols == 3 else 14)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{title} · {mode}</title>
<style>
  @page {{ size: A4; margin: 14mm 12mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    color: #111;
    margin: 0;
    font-size: {body_fs}px;
  }}
  .sheet {{ max-width: 210mm; margin: 0 auto; padding: 8px 4px; }}
  .header {{
    display: flex; justify-content: space-between; align-items: baseline;
    border-bottom: 2px solid #222; padding-bottom: 8px; margin-bottom: 12px;
  }}
  .header h1 {{ font-size: 18px; margin: 0; font-weight: 700; }}
  .meta {{ font-size: 12px; color: #444; }}
  .info-line {{
    display: flex; gap: 24px; font-size: 13px; margin-bottom: 14px; color: #333;
  }}
  .info-line span {{ border-bottom: 1px solid #999; min-width: 120px; display: inline-block; }}
  .grid {{
    column-count: {cols};
    column-gap: 18px;
  }}
  .q {{
    break-inside: avoid;
    padding: 6px 2px 8px;
    line-height: 1.7;
    border-bottom: 1px dashed #ddd;
  }}
  .no {{ color: #555; margin-right: 4px; font-variant-numeric: tabular-nums; }}
  .prompt {{ letter-spacing: 0.02em; }}
  .ans {{ color: #0a7; margin-left: 6px; font-weight: 600; }}
  .footer {{
    margin-top: 16px; padding-top: 8px; border-top: 1px solid #ccc;
    font-size: 11px; color: #666; display: flex; justify-content: space-between;
  }}
  @media print {{
    .no-print {{ display: none !important; }}
    body {{ font-size: 13px; }}
  }}
  .toolbar {{
    position: sticky; top: 0; background: #0b1220; color: #9ef;
    padding: 10px 16px; display: flex; gap: 12px; align-items: center;
    font-size: 13px; z-index: 10;
  }}
  .toolbar button {{
    background: #00e5ff; color: #042; border: 0; border-radius: 6px;
    padding: 6px 14px; font-weight: 600; cursor: pointer;
  }}
  .toolbar a {{ color: #9ef; }}
</style>
</head>
<body>
  <div class="toolbar no-print">
    <strong>{mode}</strong>
    <button onclick="window.print()">打印 A4</button>
    <span>建议：纵向 A4 · 边距默认</span>
  </div>
  <div class="sheet">
    <div class="header">
      <h1>{title}</h1>
      <div class="meta">{skill_label} · {mode}</div>
    </div>
    <div class="info-line">
      <div>姓名：<span></span></div>
      <div>班级：<span></span></div>
      <div>日期：<span></span></div>
      <div>用时：<span></span></div>
    </div>
    <div class="grid">
      {body}
    </div>
    <div class="footer">
      <span>SK Platform · 题目练习</span>
      <span>共 {len(items)} 题</span>
    </div>
  </div>
</body>
</html>"""


@router.get("/sets/{set_id}/print", response_class=HTMLResponse)
def print_sheet(
    set_id: str,
    answers: int = 0,
    show_seq: int = 0,
    db: Session = Depends(get_db),
):
    """
    A4 友好打印页。
    answers=0 练习卷；answers=1 答案卷。
    show_seq=0 不显示题号（默认）；show_seq=1 显示题号。
    """
    qset = service.get_set(db, set_id)
    if not qset:
        raise HTTPException(status_code=404, detail="练习不存在")
    items = service.list_items(db, set_id)
    html = _render_print_html(
        title=qset.title,
        skill_label=qset.skill_label,
        items=items,
        columns=qset.columns or 2,
        with_answers=bool(answers),
        show_seq=bool(show_seq),
    )
    return HTMLResponse(content=html)


@router.get("/sets/{set_id}/pdf")
def export_pdf(
    set_id: str,
    answers: int = 0,
    show_seq: int = 0,
    font_path: str | None = None,
    preview: int = 0,
    db: Session = Depends(get_db),
):
    """
    导出 A4 PDF。
    answers=0 练习卷；answers=1 答案卷。
    show_seq=0 不显示题号（默认）；show_seq=1 显示题号。
    preview=1 时 Content-Disposition: inline，供页面内嵌预览（不强制下载）。
    """
    qset = service.get_set(db, set_id)
    if not qset:
        raise HTTPException(status_code=404, detail="练习不存在")
    items = service.list_items(db, set_id)
    try:
        if is_zitie_set(qset.skill_code, qset.skill_label):
            pdf_bytes = build_zitie_pdf(
                title=qset.title,
                skill_label=qset.skill_label,
                items=items,
                cells_per_row=qset.columns or 10,
                font_path=font_path,
            )
        else:
            pdf_bytes = build_quiz_pdf(
                title=qset.title,
                skill_label=qset.skill_label,
                items=items,
                columns=qset.columns or 2,
                with_answers=bool(answers),
                show_seq=bool(show_seq),
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF 生成失败: {e}") from e

    filename = safe_filename(qset.title, bool(answers))
    headers = {
        "Content-Type": "application/pdf",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    if preview:
        # 预览：不带 Content-Disposition，避免浏览器强制下载
        headers["Content-Disposition"] = "inline"
    else:
        headers["Content-Disposition"] = (
            f"attachment; filename=\"quiz.pdf\"; filename*=UTF-8''{quote(filename)}"
        )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers=headers,
    )
