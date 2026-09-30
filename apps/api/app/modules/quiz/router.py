from __future__ import annotations

import json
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
from app.modules.quiz.textbooks import get_textbook_vocab, PUBLISHERS_LIST, SEMESTERS_LIST
from app.modules.quiz.llm_service import query_llm_for_quiz, AIQueryRequest, AIQueryResponse

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.get("/catalog")
def catalog():
    """科目 / 年级 / 题型目录（前端向导用）。"""
    return get_catalog()


@router.get("/fonts")
def fonts():
    """本机已安装字体列表（字帖可选）。"""
    return {"fonts": list_system_fonts()}


@router.get("/textbook-vocab")
def textbook_vocab(
    publisher: str = "pep",
    grade: str = "g2",
    semester: str = "term2",
):
    """获取指定教材版本、年级、学期的权威词库"""
    data = get_textbook_vocab(publisher, grade, semester)
    return {
        **data,
        "publishers": PUBLISHERS_LIST,
        "semesters": SEMESTERS_LIST,
    }


@router.post("/ai-query", response_model=AIQueryResponse)
def ai_query(req: AIQueryRequest):
    """大模型 AI 智能查询与生词生成（支持离线智能兜底）"""
    return query_llm_for_quiz(req)


@router.get("/stroke-data")
def stroke_data(chars: str = ""):
    """批量获取指定汉字的笔画数据（供前端 SVG 绘制笔画渐进/笔顺）。"""
    from app.modules.quiz.stroke_data import get_chars_stroke_data
    clean_chars = [c for c in chars if not c.isspace()]
    return {"data": get_chars_stroke_data(clean_chars)}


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
            dedup=bool(getattr(body, "dedup", False)),
            sort_by_strokes=bool(getattr(body, "sort_by_strokes", False)),
            color=getattr(body, "color", None) or "red",
            copy_reps=getattr(body, "copy_reps", None) or 5,
            ignore_punctuation=bool(getattr(body, "ignore_punctuation", True)),
            poem_title=getattr(body, "poem_title", None),
            poem_author=getattr(body, "poem_author", None),
            layout_mode=getattr(body, "layout_mode", None),
            bg_style=getattr(body, "bg_style", None),
            font_color=getattr(body, "font_color", None),
            font_size_scale=getattr(body, "font_size_scale", None),
            layout_format=getattr(body, "layout_format", None) or "free",
            fill_page=getattr(body, "fill_page", None) or "none",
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


def _render_zitie_print_html(
    title: str,
    skill_label: str,
    items: list,
    columns: int,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    font_color: str = "#18181a",
    font_size_scale: float = 0.85,
    layout_config: str | None = None,
) -> str:
    from app.modules.quiz.stroke_data import get_stroke_data
    from app.modules.quiz.zitie_pdf import _parse_meta

    parsed_cells = []
    grid_type = "tian"
    grid_color = "red"
    style_mode = "trace"
    poem_title = ""
    poem_author = ""
    layout_mode = "normal"
    bg_style = "none"
    meta_offset_x = 0.0
    meta_offset_y = 0.0
    meta_font_color = None
    meta_font_size_scale = None

    for it in items:
        ch = (it.prompt or "")[:1]
        meta = _parse_meta(it.analysis)
        grid_type = meta.get("grid") or "tian"
        grid_color = meta.get("color") or "red"
        style_mode = meta.get("style") or "trace"
        if not poem_title and meta.get("poem_title"):
            poem_title = meta["poem_title"]
        if not poem_author and meta.get("poem_author"):
            poem_author = meta["poem_author"]
        if layout_mode == "normal" and meta.get("layout_mode"):
            layout_mode = meta["layout_mode"]
        if bg_style == "none" and meta.get("bg_style"):
            bg_style = meta["bg_style"]
        if not meta_font_color and meta.get("font_color"):
            meta_font_color = meta["font_color"]
        if meta_font_size_scale is None and meta.get("font_size_scale"):
            try:
                meta_font_size_scale = float(meta["font_size_scale"])
            except ValueError:
                pass
        if meta.get("offset_x") and meta_offset_x == 0.0:
            try:
                meta_offset_x = float(meta["offset_x"])
            except ValueError:
                pass
        if meta.get("offset_y") and meta_offset_y == 0.0:
            try:
                meta_offset_y = float(meta["offset_y"])
            except ValueError:
                pass
        step_raw = meta.get("step") or ""
        total_raw = meta.get("total") or ""
        parsed_cells.append(
            {
                "ch": ch,
                "grid": grid_type,
                "color": grid_color,
                "style": style_mode,
                "step_raw": step_raw,
                "step": int(step_raw) if step_raw.isdigit() else None,
                "total": int(total_raw) if total_raw.isdigit() else None,
                "section": meta.get("section", ""),
            }
        )

    if offset_x == 0.0 and meta_offset_x != 0.0:
        offset_x = meta_offset_x
    if offset_y == 0.0 and meta_offset_y != 0.0:
        offset_y = meta_offset_y

    cfg: dict[str, Any] = {}
    if isinstance(layout_config, str) and layout_config.strip():
        try:
            cfg = json.loads(layout_config)
        except Exception:
            pass

    global_scale = float(cfg.get("globalScale") or 1.0)
    title_cfg = cfg.get("title") or {}
    grid_cfg = cfg.get("grid") or {}
    copy_grid_cfg = cfg.get("copyGrid") or {}
    footer_cfg = cfg.get("footer") or {}

    title_x = float(title_cfg.get("x", offset_x))
    title_y = float(title_cfg.get("y", offset_y))
    title_scale = float(title_cfg.get("scale", 1.0))

    grid_x = float(grid_cfg.get("x", offset_x))
    grid_y = float(grid_cfg.get("y", offset_y))
    grid_scale = float(grid_cfg.get("scale", 1.0))

    copy_grid_x = float(copy_grid_cfg.get("x", grid_x))
    copy_grid_y = float(copy_grid_cfg.get("y", grid_y))
    copy_grid_scale = float(copy_grid_cfg.get("scale", 1.0))

    footer_x = float(footer_cfg.get("x", offset_x))
    footer_y = float(footer_cfg.get("y", offset_y))
    footer_scale = float(footer_cfg.get("scale", 1.0))

    effective_font_color = font_color or meta_font_color or "#18181a"
    effective_font_size_scale = font_size_scale if font_size_scale is not None else (meta_font_size_scale or 0.85)
    effective_font_size_scale = max(0.5, min(0.95, float(effective_font_size_scale)))

    def get_trace_hex(hex_str: str) -> str:
        clean = (hex_str or "#18181a").strip().lstrip("#")
        if len(clean) == 3:
            clean = "".join([c * 2 for c in clean])
        if len(clean) == 6:
            r = int(clean[0:2], 16)
            g = int(clean[2:4], 16)
            b = int(clean[4:6], 16)
            tr = int(r * 0.35 + 255 * 0.65)
            tg = int(g * 0.35 + 255 * 0.65)
            tb = int(b * 0.35 + 255 * 0.65)
            return f"#{tr:02x}{tg:02x}{tb:02x}"
        return "#c0c0c8"

    trace_font_color = get_trace_hex(effective_font_color)

    if layout_mode in ("poem_5", "poem_copy"):
        cols = 5
    elif layout_mode == "poem_7":
        cols = 7
    else:
        cols = max(4, min(int(columns or 10), 12))

    is_poem = bool(poem_title or layout_mode in ("poem_5", "poem_7", "poem_copy"))

    grid_names = {
        "tian": "田字格", "mi": "米字格", "hui": "回字格",
        "jiugong": "九宫格", "fang": "方格", "line": "横线格",
        "pinyin": "拼音田字格"
    }
    style_names = {
        "trace": "描红", "stroke": "笔顺分解",
        "copy": "范字临摹", "blank": "空白练字"
    }
    grid_label = grid_names.get(grid_type, "田字格")
    style_label = style_names.get(style_mode, "描红")

    # Cache stroke data for characters in this set
    unique_chars = {c["ch"] for c in parsed_cells if c["ch"]}
    stroke_cache = {ch: get_stroke_data(ch) for ch in unique_chars}

    def render_grid_bg(gtype: str) -> str:
        if gtype == "tian":
            return '<svg class="grid-bg" viewBox="0 0 100 100"><line x1="50" y1="0" x2="50" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="50" x2="100" y2="50" stroke="currentColor" stroke-dasharray="3,3"/></svg>'
        elif gtype == "mi":
            return '<svg class="grid-bg" viewBox="0 0 100 100"><line x1="50" y1="0" x2="50" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="50" x2="100" y2="50" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="0" x2="100" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="100" y1="0" x2="0" y2="100" stroke="currentColor" stroke-dasharray="3,3"/></svg>'
        elif gtype == "hui":
            return '<svg class="grid-bg" viewBox="0 0 100 100"><rect x="22" y="22" width="56" height="56" fill="none" stroke="currentColor" stroke-dasharray="3,3"/></svg>'
        elif gtype == "jiugong":
            return '<svg class="grid-bg" viewBox="0 0 100 100"><line x1="33.3" y1="0" x2="33.3" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="66.6" y1="0" x2="66.6" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="33.3" x2="100" y2="33.3" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="66.6" x2="100" y2="66.6" stroke="currentColor" stroke-dasharray="3,3"/></svg>'
        elif gtype == "pinyin":
            return '<svg class="grid-bg" viewBox="0 0 100 100"><line x1="0" y1="28" x2="100" y2="28" stroke="currentColor" stroke-width="1.2"/><line x1="0" y1="9.33" x2="100" y2="9.33" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="18.66" x2="100" y2="18.66" stroke="currentColor" stroke-dasharray="3,3"/><line x1="50" y1="28" x2="50" y2="100" stroke="currentColor" stroke-dasharray="3,3"/><line x1="0" y1="64" x2="100" y2="64" stroke="currentColor" stroke-dasharray="3,3"/></svg>'
        return ''

    def render_cell_content(cell: dict) -> str:
        ch = cell["ch"]
        st = cell["style"]
        step_raw = cell["step_raw"]
        step = cell["step"]
        total = cell["total"]

        if step_raw == "ref" and ch:
            return f'<span class="char ref">{ch}</span>'
        elif st == "stroke" and ch:
            sd = stroke_cache.get(ch)
            if sd and sd.get("strokes") and step:
                strokes = sd["strokes"]
                n = len(strokes)
                upto = min(step, n)
                paths = []
                for s_idx in range(upto, n):
                    paths.append(f'<path d="{strokes[s_idx]}" fill="#ebebef"/>')
                for s_idx in range(upto - 1):
                    paths.append(f'<path d="{strokes[s_idx]}" fill="#2c2c30"/>')
                if upto >= 1:
                    paths.append(f'<path d="{strokes[upto - 1]}" fill="#d32f2f"/>')

                inner = "".join(paths)
                badge = f'<span class="step-badge">{upto}/{total or n}</span>'
                return f'<svg class="stroke-svg" viewBox="0 0 1024 1024"><g transform="scale(1, -1) translate(0, -900)">{inner}</g></svg>{badge}'
            else:
                return f'<span class="char trace">{ch}</span>'
        elif step_raw == "blank":
            return ''
        elif (step_raw == "trace" or st == "trace") and ch:
            return f'<span class="char trace">{ch}</span>'
        return ''

    pages_html = []
    if layout_mode == "poem_copy":
        # 上下双卡片抄写模式
        ref_cells = [c for c in parsed_cells if c.get("section") == "ref"]
        copy_cells = [c for c in parsed_cells if c.get("section") == "copy"]
        if not copy_cells and len(parsed_cells) >= 40:
            ref_cells = parsed_cells[:20]
            copy_cells = parsed_cells[20:40]

        ref_markup = "".join(f'<div class="cell grid-{c["grid"]}">{render_grid_bg(c["grid"])}{render_cell_content(c)}</div>' for c in ref_cells)
        copy_markup = "".join(f'<div class="cell grid-{c["grid"]}">{render_grid_bg(c["grid"])}{render_cell_content(c)}</div>' for c in copy_cells)

        pages_html.append(f"""
        <div class="page {'has-bg bg-' + bg_style if bg_style != 'none' else ''}">
          <div class="chinese-frame">
            <div class="poem-content-wrap" id="poem-content">
              <div class="poem-title-badge draggable-block" id="block-title" data-block="title" style="transform: translate({title_x}mm, {title_y}mm) scale({title_scale * global_scale});">
                <span class="badge-title">【  {poem_title or '五言古诗'}  】</span>
                {f'<span class="badge-author">{poem_author}</span>' if poem_author else ''}
              </div>
              <div class="poem-card ref-card draggable-block" id="block-grid" data-block="grid" style="transform: translate({grid_x}mm, {grid_y}mm) scale({grid_scale * global_scale});">
                <div class="zitie-grid cols-5">
                  {ref_markup}
                </div>
              </div>
              <div class="poem-card copy-card draggable-block" id="block-copy-grid" data-block="copyGrid" style="transform: translate({copy_grid_x}mm, {copy_grid_y}mm) scale({copy_grid_scale * global_scale});">
                <div class="section-badge">【  自 主 抄 写  】</div>
                <div class="zitie-grid cols-5">
                  {copy_markup}
                </div>
              </div>
              <div class="poem-footer draggable-block" id="block-footer" data-block="footer" style="transform: translate({footer_x}mm, {footer_y}mm) scale({footer_scale * global_scale});">
                <span>姓名：______________</span>
                <span>日期：______________</span>
                <span>得分：________</span>
              </div>
            </div>
          </div>
        </div>
        """)
    else:
        if layout_mode in ("poem_5", "poem_7"):
            rows_per_page = 4 if len(parsed_cells) <= cols * 4 else 6
        elif layout_mode == "poem_copy":
            rows_per_page = 8
        else:
            if cols <= 5:
                rows_per_page = 6 if is_poem else 8
            elif cols <= 7:
                rows_per_page = 8 if is_poem else 10
            else:
                rows_per_page = 11 if is_poem else 12
        cells_per_page = cols * rows_per_page
        pages = [parsed_cells[i:i + cells_per_page] for i in range(0, len(parsed_cells), cells_per_page)]
        if not pages:
            pages = [[]]
        total_pages = len(pages)

        for p_idx, page_cells in enumerate(pages, start=1):
            cells_markup = [
                f'<div class="cell grid-{c["grid"]}">{render_grid_bg(c["grid"])}{render_cell_content(c)}</div>'
                for c in page_cells
            ]
            grid_html = "".join(cells_markup)

            if is_poem:
                pages_html.append(f"""
                <div class="page {'has-bg bg-' + bg_style if bg_style != 'none' else ''}">
                  <div class="chinese-frame">
                    <div class="poem-content-wrap" id="poem-content">
                      <div class="poem-title-badge draggable-block" id="block-title" data-block="title" style="transform: translate({title_x}mm, {title_y}mm) scale({title_scale * global_scale});">
                        <span class="badge-title">【  {poem_title or '古诗书法'}  】</span>
                        {f'<span class="badge-author">{poem_author}</span>' if poem_author else ''}
                      </div>
                      <div class="poem-grid-wrapper draggable-block" id="block-grid" data-block="grid" style="transform: translate({grid_x}mm, {grid_y}mm) scale({grid_scale * global_scale});">
                        <div class="zitie-grid cols-{cols}">
                          {grid_html}
                        </div>
                      </div>
                      <div class="poem-footer draggable-block" id="block-footer" data-block="footer" style="transform: translate({footer_x}mm, {footer_y}mm) scale({footer_scale * global_scale});">
                        <span>姓名：______________</span>
                        <span>日期：______________</span>
                      </div>
                    </div>
                  </div>
                </div>
                """)
            else:
                pages_html.append(f"""
                <div class="page {'has-bg bg-' + bg_style if bg_style != 'none' else ''}">
                  <div class="header draggable-block" id="block-title" data-block="title" style="transform: translate({title_x}mm, {title_y}mm) scale({title_scale * global_scale});">
                    <div class="title-row">
                      <h1>{title}</h1>
                      <div class="meta">{skill_label} · {grid_label} · {style_label} · 第 {p_idx}/{total_pages} 页</div>
                    </div>
                    <div class="info-line">
                      <div>姓名：<span></span></div>
                      <div>班级：<span></span></div>
                      <div>日期：<span></span></div>
                      <div>得分：<span></span></div>
                    </div>
                  </div>
                  <div class="zitie-grid cols-{cols} draggable-block" id="block-grid" data-block="grid" style="transform: translate({grid_x}mm, {grid_y}mm) scale({grid_scale * global_scale});">
                    {grid_html}
                  </div>
                  <div class="footer draggable-block" id="block-footer" data-block="footer" style="transform: translate({footer_x}mm, {footer_y}mm) scale({footer_scale * global_scale});">
                    <span>SK Platform · 字帖练习</span>
                    <span>共 {len(parsed_cells)} 格 · A4 纵向</span>
                  </div>
                </div>
                """)

    body_content = "\n".join(pages_html)

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-color="{grid_color}">
<head>
<meta charset="utf-8"/>
<title>{title} · 字帖打印</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 10mm 12mm 10mm 12mm;
  }}
  * {{
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}
  :root {{
    --grid-ink: #c83838;
    --grid-light: #f0a8a8;
    --font-color: {effective_font_color};
    --font-trace-color: {trace_font_color};
    --font-size-scale: {effective_font_size_scale};
  }}
  html[data-color="green"] {{
    --grid-ink: #2e7d32;
    --grid-light: #a5d6a7;
  }}
  html[data-color="black"] {{
    --grid-ink: #333333;
    --grid-light: #cccccc;
  }}
  html[data-color="blue"] {{
    --grid-ink: #1976d2;
    --grid-light: #90caf9;
  }}

  body {{
    font-family: "KaiTi", "STKaiti", "SimSun", "Microsoft YaHei", serif;
    color: #111;
    margin: 0;
    background: #181d28;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}

  .toolbar {{
    position: sticky; top: 0; background: #0b1220; color: #9ef;
    padding: 8px 16px; display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
    font-size: 13px; z-index: 100; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35);
  }}
  .toolbar button {{
    background: #00e5ff; color: #042; border: 0; border-radius: 5px;
    padding: 6px 12px; font-weight: 700; cursor: pointer; font-size: 12px;
    transition: all 0.2s;
  }}
  .toolbar button:hover {{ background: #33ebff; transform: translateY(-1px); }}
  .toolbar select {{
    background: #162438; color: #e8fbff; border: 1px solid rgba(0, 229, 255, 0.4);
    border-radius: 5px; padding: 4px 8px; font-size: 12px;
  }}
  .toolbar a {{ color: #9ef; }}

  .page {{
    width: 210mm;
    min-height: 297mm;
    height: 297mm;
    margin: 24px auto;
    background: #fff;
    padding: 10mm 12mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
    box-shadow: 0 14px 44px rgba(0, 0, 0, 0.35), 0 2px 10px rgba(0, 0, 0, 0.15);
    border-radius: 4px;
    box-sizing: border-box;
    position: relative;
    overflow: hidden;
  }}
  .page:last-child {{
    page-break-after: auto;
  }}

  .header {{
    border-bottom: 2px solid var(--grid-ink);
    padding-bottom: 6px;
    margin-bottom: 8px;
  }}
  .title-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }}
  .header h1 {{
    font-size: 20px;
    margin: 0;
    font-weight: 700;
    font-family: "KaiTi", "STKaiti", serif;
    color: var(--font-color);
  }}
  .meta {{
    font-size: 12px;
    color: #555;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}
  .info-line {{
    display: flex;
    gap: 20px;
    font-size: 13px;
    margin-top: 8px;
    color: var(--font-color);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}
  .info-line span {{
    border-bottom: 1px solid #888;
    min-width: 90px;
    display: inline-block;
  }}

  .zitie-grid {{
    display: grid;
    gap: 3.5px;
    flex: 1;
    align-content: start;
  }}
  .zitie-grid.cols-4 {{ grid-template-columns: repeat(4, 1fr); }}
  .zitie-grid.cols-5 {{ grid-template-columns: repeat(5, 1fr); }}
  .zitie-grid.cols-6 {{ grid-template-columns: repeat(6, 1fr); }}
  .zitie-grid.cols-7 {{ grid-template-columns: repeat(7, 1fr); }}
  .zitie-grid.cols-8 {{ grid-template-columns: repeat(8, 1fr); }}
  .zitie-grid.cols-9 {{ grid-template-columns: repeat(9, 1fr); }}
  .zitie-grid.cols-10 {{ grid-template-columns: repeat(10, 1fr); }}
  .zitie-grid.cols-11 {{ grid-template-columns: repeat(11, 1fr); }}
  .zitie-grid.cols-12 {{ grid-template-columns: repeat(12, 1fr); }}

  .cell {{
    position: relative;
    aspect-ratio: 1;
    border: 1.2px solid var(--grid-ink);
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--grid-light);
    overflow: hidden;
  }}
  .cell.grid-line {{
    border-left: 0.5px solid var(--grid-light);
    border-right: 0.5px solid var(--grid-light);
    border-top: 1.2px solid var(--grid-ink);
    border-bottom: 1.2px solid var(--grid-ink);
  }}
  .cell.grid-fang {{
    /* pure box without inner lines */
  }}
  .cell.grid-pinyin {{
    position: relative;
    align-items: unset;
  }}
  .cell.grid-pinyin .char {{
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 72%;
    font-size: calc(2.4rem * 0.72 * var(--font-size-scale, 0.85));
    margin: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .cell.grid-pinyin .stroke-svg {{
    position: absolute;
    left: 0;
    right: 0;
    top: 28%;
    height: 72%;
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .grid-bg {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }}

  .char {{
    font-size: calc(2.4rem * var(--font-size-scale, 0.85));
    line-height: 1;
    user-select: none;
    z-index: 1;
    font-family: "KaiTi", "STKaiti", "SimSun", serif;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .char.ref {{
    color: var(--font-color);
  }}
  .char.trace {{
    color: var(--font-trace-color);
  }}

  .stroke-svg {{
    position: absolute;
    inset: 6%;
    width: 88%;
    height: 88%;
    z-index: 1;
  }}
  .step-badge {{
    position: absolute;
    right: 2px;
    bottom: 1px;
    font-size: 9px;
    color: #e53935;
    font-family: ui-monospace, SFMono-Regular, monospace;
    z-index: 2;
  }}

  /* Background themes */
  .page.bg-spring_willow {{
    background-image: url('/backgrounds/spring_willow.jpg');
    background-size: cover;
    background-position: center;
  }}
  .page.bg-green_mountain {{
    background-image: url('/backgrounds/green_mountain.jpg');
    background-size: cover;
    background-position: center;
  }}
  .page.bg-ink_paper {{
    background-image: url('/backgrounds/ink_paper.jpg');
    background-size: cover;
    background-position: center;
  }}

  /* Classical Chinese Frame */
  .chinese-frame {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    padding: 10mm 12mm 8mm;
    background: transparent;
    border: 2.5px solid var(--grid-ink);
    outline: 1.2px solid var(--grid-light);
    outline-offset: -6px;
    border-radius: 6px;
    position: relative;
    box-sizing: border-box;
    width: 100%;
    height: 100%;
  }}

  .poem-grid-wrapper {{
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    margin: auto 0;
  }}

  .chinese-frame .zitie-grid {{
    margin: auto;
    align-content: center;
    justify-content: center;
    flex: unset;
  }}

  .chinese-frame .zitie-grid.cols-4 {{
    grid-template-columns: repeat(4, 32mm);
    gap: 4.5mm;
  }}

  .chinese-frame .zitie-grid.cols-5 {{
    grid-template-columns: repeat(5, 26mm);
    gap: 3.8mm;
  }}

  .chinese-frame .zitie-grid.cols-6 {{
    grid-template-columns: repeat(6, 23mm);
    gap: 3.2mm;
  }}

  .chinese-frame .zitie-grid.cols-7 {{
    grid-template-columns: repeat(7, 21mm);
    gap: 3.0mm;
  }}

  .chinese-frame .zitie-grid.cols-8 {{
    grid-template-columns: repeat(8, 18.5mm);
    gap: 2.5mm;
  }}

  .chinese-frame .zitie-grid.cols-9 {{
    grid-template-columns: repeat(9, 16.8mm);
    gap: 2.2mm;
  }}

  .chinese-frame .zitie-grid.cols-10 {{
    grid-template-columns: repeat(10, 15.2mm);
    gap: 2.0mm;
  }}

  .chinese-frame .zitie-grid.cols-11 {{
    grid-template-columns: repeat(11, 13.8mm);
    gap: 1.8mm;
  }}

  .chinese-frame .zitie-grid.cols-12 {{
    grid-template-columns: repeat(12, 12.8mm);
    gap: 1.6mm;
  }}

  .chinese-frame:has(.cols-8) .poem-footer,
  .chinese-frame:has(.cols-9) .poem-footer,
  .chinese-frame:has(.cols-10) .poem-footer,
  .chinese-frame:has(.cols-11) .poem-footer,
  .chinese-frame:has(.cols-12) .poem-footer {{
    max-width: 170mm;
  }}

  .poem-title-badge {{
    text-align: center;
    margin: 0 auto 6mm;
    padding: 6px 32px 7px;
    background: rgba(255, 255, 255, 0.88);
    border: 1.5px solid var(--grid-ink);
    border-radius: 4px;
    display: inline-block;
    box-shadow: 0 3px 12px rgba(0, 0, 0, 0.06);
    position: relative;
  }}
  .poem-title-badge::before,
  .poem-title-badge::after {{
    content: "◆";
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    font-size: 9px;
    color: var(--grid-ink);
  }}
  .poem-title-badge::before {{ left: 12px; }}
  .poem-title-badge::after {{ right: 12px; }}

  .badge-title {{
    font-size: 22px;
    font-weight: 700;
    font-family: "KaiTi", "STKaiti", serif;
    color: var(--font-color);
    letter-spacing: 0.14em;
  }}
  .badge-author {{
    display: block;
    font-size: 13px;
    color: var(--font-color);
    opacity: 0.8;
    margin-top: 3px;
    font-family: "KaiTi", "STKaiti", serif;
    letter-spacing: 0.06em;
  }}

  .poem-card {{
    width: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 5mm 6mm;
    border-radius: 6px;
    background: transparent;
    border: 1px dashed var(--grid-light);
    margin-bottom: 5mm;
    box-sizing: border-box;
  }}
  .poem-card:last-child {{
    margin-bottom: 0;
  }}
  .poem-card .zitie-grid.cols-5 {{
    grid-template-columns: repeat(5, 20mm);
    gap: 2.5mm;
    margin: auto;
    justify-content: center;
    flex: unset;
  }}

  .section-badge {{
    text-align: center;
    font-size: 13px;
    font-weight: 700;
    color: var(--grid-ink);
    margin: 0 auto 5mm;
    font-family: "KaiTi", "STKaiti", serif;
    letter-spacing: 0.15em;
    background: rgba(255, 255, 255, 0.85);
    padding: 3px 18px;
    border-radius: 4px;
    border: 1px solid var(--grid-light);
    display: inline-block;
  }}

  .poem-footer {{
    width: 100%;
    max-width: 146mm;
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    color: var(--font-color);
    margin: 6mm auto 0;
    padding: 6px 4px 0;
    border-top: 1px dashed var(--grid-light);
    font-family: "KaiTi", "STKaiti", serif;
    box-sizing: border-box;
  }}
  .chinese-frame .zitie-grid.cols-7 ~ .poem-footer,
  .chinese-frame:has(.cols-7) .poem-footer {{
    max-width: 165mm;
  }}
  .poem-card .poem-footer {{
    max-width: 110mm;
  }}

  body.hide-bg .page {{
    background-image: none !important;
    background-color: #fff !important;
  }}
  body.hide-bg .chinese-frame {{
    background: #fff !important;
  }}

  .footer {{
    margin-top: 8px;
    padding-top: 6px;
    border-top: 1px solid #ddd;
    font-size: 11px;
    color: #777;
    display: flex;
    justify-content: space-between;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}

  .poem-content-wrap {{
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    user-select: none;
    box-sizing: border-box;
  }}

  .draggable-block {{
    cursor: grab;
    transition: outline 0.15s, box-shadow 0.15s;
    outline: 1.5px dashed transparent;
    transform-origin: center center;
    user-select: none;
  }}
  .draggable-block:hover {{
    outline: 1.5px dashed rgba(0, 229, 255, 0.5);
  }}
  .draggable-block.is-active {{
    outline: 2px solid #00e5ff !important;
    box-shadow: 0 0 10px rgba(0, 229, 255, 0.4);
  }}
  .draggable-block.is-dragging {{
    cursor: grabbing !important;
  }}

  @media print {{
    @page {{
      size: A4 portrait;
      margin: 0;
    }}
    body {{
      background: transparent !important;
      margin: 0 !important;
      padding: 0 !important;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}
    .no-print {{
      display: none !important;
    }}
    body.hide-bg .page {{
      background-image: none !important;
      background-color: #fff !important;
    }}
    body.hide-bg .chinese-frame {{
      background: #fff !important;
    }}
    .page {{
      width: 210mm !important;
      height: 297mm !important;
      min-height: 297mm !important;
      max-height: 297mm !important;
      margin: 0 auto !important;
      padding: 10mm 12mm !important;
      box-shadow: none !important;
      border-radius: 0 !important;
      page-break-after: always !important;
      page-break-inside: avoid !important;
      box-sizing: border-box !important;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}
    .draggable-block {{
      outline: none !important;
      box-shadow: none !important;
    }}
  }}
</style>
</head>
<body>
  <div class="toolbar no-print">
    <strong>字帖打印预览</strong>
    <button onclick="window.print()">立即打印 A4</button>
    <button type="button" onclick="document.body.classList.toggle('hide-bg')">切换背景/省墨</button>
    <label>格线：
      <select onchange="document.documentElement.setAttribute('data-color', this.value)">
        <option value="red" {'selected' if grid_color == 'red' else ''}>朱砂红</option>
        <option value="green" {'selected' if grid_color == 'green' else ''}>竹绿</option>
        <option value="black" {'selected' if grid_color == 'black' else ''}>墨黑</option>
        <option value="blue" {'selected' if grid_color == 'blue' else ''}>青蓝</option>
      </select>
    </label>
    <label>字体颜色：
      <select id="font-color-select" onchange="updateFontColor(this.value)">
        <option value="#18181a" {'selected' if effective_font_color == '#18181a' else ''}>雅致墨黑</option>
        <option value="#b71c1c" {'selected' if effective_font_color == '#b71c1c' else ''}>传统朱砂</option>
        <option value="#1a365d" {'selected' if effective_font_color == '#1a365d' else ''}>典雅藏青</option>
        <option value="#4a2f13" {'selected' if effective_font_color == '#4a2f13' else ''}>沉香茶褐</option>
        <option value="#1b4332" {'selected' if effective_font_color == '#1b4332' else ''}>黛青竹绿</option>
      </select>
      <input type="color" id="font-color-picker" value="{effective_font_color}" onchange="updateFontColor(this.value)" style="width:20px;height:20px;padding:0;border:0;vertical-align:middle;cursor:pointer;" />
    </label>
    <label>字号大小：
      <select id="font-size-select" onchange="updateFontSize(this.value)">
        <option value="0.72" {'selected' if abs(effective_font_size_scale - 0.72) < 0.04 else ''}>小号 (72%)</option>
        <option value="0.82" {'selected' if abs(effective_font_size_scale - 0.82) < 0.04 else ''}>标准 (82%)</option>
        <option value="0.88" {'selected' if abs(effective_font_size_scale - 0.88) < 0.04 else ''}>大号 (88%)</option>
        <option value="0.94" {'selected' if abs(effective_font_size_scale - 0.94) < 0.04 else ''}>特大 (94%)</option>
      </select>
    </label>
    <label>选中模块：
      <select id="active-block-select" onchange="setActiveBlock(this.value)">
        <option value="all">整体/全部</option>
        <option value="title">题名牌</option>
        <option value="grid">诗词表格</option>
        {('<option value="copyGrid">自主抄写格</option>' if layout_mode == 'poem_copy' else '')}
        <option value="footer">姓名/日期</option>
      </select>
    </label>
    <span>模块缩放:
      <button type="button" onclick="adjustScale(-0.05)" style="padding:3px 7px;">-</button>
      <span id="scale-indicator" style="color:#00e5ff;font-family:monospace;font-size:12px;">100%</span>
      <button type="button" onclick="adjustScale(0.05)" style="padding:3px 7px;">+</button>
    </span>
    <span>全局:
      <button type="button" onclick="adjustGlobalScale(-0.05)" style="padding:3px 7px;">-</button>
      <span id="global-scale-indicator" style="color:#00e5ff;font-family:monospace;font-size:12px;">{int(global_scale * 100)}%</span>
      <button type="button" onclick="adjustGlobalScale(0.05)" style="padding:3px 7px;">+</button>
    </span>
    <span id="pos-indicator" style="color: #00e5ff; font-family: monospace; font-size:12px;">位移: 居中</span>
    <button type="button" onclick="resetCurrentBlock()" style="background: rgba(0, 229, 255, 0.15); color: #9ef; border: 1px solid rgba(0, 229, 255, 0.4); padding:3px 8px;">↺ 选中复位</button>
    <button type="button" onclick="resetAllBlocks()" style="background: rgba(255, 100, 100, 0.15); color: #faa; border: 1px solid rgba(255, 100, 100, 0.4); padding:3px 8px;">↺ 全部复位</button>
  </div>
  {body_content}
  <script>
  let activeBlockId = 'all';
  let isDragging = false;
  let startX = 0, startY = 0;
  const MM_TO_PX = 3.7795;

  const layout = {{
    globalScale: {global_scale},
    title: {{ x: {title_x}, y: {title_y}, scale: {title_scale} }},
    grid: {{ x: {grid_x}, y: {grid_y}, scale: {grid_scale} }},
    copyGrid: {{ x: {copy_grid_x}, y: {copy_grid_y}, scale: {copy_grid_scale} }},
    footer: {{ x: {footer_x}, y: {footer_y}, scale: {footer_scale} }}
  }};

  let dragInitialLayout = null;

  function updateBlockTransform(blockId) {{
    const el = document.getElementById('block-' + (blockId === 'copyGrid' ? 'copy-grid' : blockId));
    if (!el) return;
    const b = layout[blockId];
    if (!b) return;
    el.style.transform = `translate(${{b.x.toFixed(1)}}mm, ${{b.y.toFixed(1)}}mm) scale(${{(b.scale * layout.globalScale).toFixed(2)}})`;
  }}

  function updateAllTransforms() {{
    ['title', 'grid', 'copyGrid', 'footer'].forEach(updateBlockTransform);
    updateIndicators();
  }}

  function updateIndicators() {{
    const posInd = document.getElementById('pos-indicator');
    const scaleInd = document.getElementById('scale-indicator');
    const globalScaleInd = document.getElementById('global-scale-indicator');

    if (globalScaleInd) {{
      globalScaleInd.textContent = `${{Math.round(layout.globalScale * 100)}}%`;
    }}

    if (activeBlockId === 'all') {{
      if (posInd) posInd.textContent = '位移: 整体';
      if (scaleInd) scaleInd.textContent = `${{Math.round(layout.globalScale * 100)}}%`;
    }} else {{
      const b = layout[activeBlockId];
      if (b && posInd) {{
        posInd.textContent = `${{activeBlockId}}: X ${{b.x >= 0 ? '+' : ''}}${{b.x.toFixed(1)}}mm, Y ${{b.y >= 0 ? '+' : ''}}${{b.y.toFixed(1)}}mm`;
      }}
      if (b && scaleInd) {{
        scaleInd.textContent = `${{Math.round(b.scale * 100)}}%`;
      }}
    }}
  }}

  function setActiveBlock(blockId) {{
    activeBlockId = blockId;
    const sel = document.getElementById('active-block-select');
    if (sel && sel.value !== blockId) sel.value = blockId;

    document.querySelectorAll('.draggable-block').forEach(el => {{
      if (blockId === 'all' || el.getAttribute('data-block') === blockId) {{
        el.classList.add('is-active');
      }} else {{
        el.classList.remove('is-active');
      }}
    }});
    updateIndicators();
  }}

  function adjustScale(delta) {{
    if (activeBlockId === 'all') {{
      layout.globalScale = Math.max(0.5, Math.min(1.8, layout.globalScale + delta));
    }} else {{
      const b = layout[activeBlockId];
      if (b) {{
        b.scale = Math.max(0.5, Math.min(2.0, b.scale + delta));
      }}
    }}
    updateAllTransforms();
  }}

  function adjustGlobalScale(delta) {{
    layout.globalScale = Math.max(0.5, Math.min(1.8, layout.globalScale + delta));
    updateAllTransforms();
  }}

  function resetCurrentBlock() {{
    if (activeBlockId === 'all') {{
      resetAllBlocks();
    }} else {{
      const b = layout[activeBlockId];
      if (b) {{
        b.x = 0;
        b.y = 0;
        b.scale = 1.0;
        updateBlockTransform(activeBlockId);
        updateIndicators();
      }}
    }}
  }}

  function resetAllBlocks() {{
    layout.globalScale = 1.0;
    ['title', 'grid', 'copyGrid', 'footer'].forEach(id => {{
      if (layout[id]) {{
        layout[id].x = 0;
        layout[id].y = 0;
        layout[id].scale = 1.0;
      }}
    }});
    updateAllTransforms();
  }}

  function updateFontColor(color) {{
    document.documentElement.style.setProperty('--font-color', color);
    const sel = document.getElementById('font-color-select');
    const picker = document.getElementById('font-color-picker');
    if (sel) sel.value = color;
    if (picker) picker.value = color;

    let clean = color.replace('#', '');
    if (clean.length === 3) clean = clean.split('').map(c => c + c).join('');
    if (clean.length === 6) {{
      const r = parseInt(clean.substring(0, 2), 16);
      const g = parseInt(clean.substring(2, 4), 16);
      const b = parseInt(clean.substring(4, 6), 16);
      const tr = Math.round(r * 0.35 + 255 * 0.65);
      const tg = Math.round(g * 0.35 + 255 * 0.65);
      const tb = Math.round(b * 0.35 + 255 * 0.65);
      const traceHex = `#${{tr.toString(16).padStart(2, '0')}}${{tg.toString(16).padStart(2, '0')}}${{tb.toString(16).padStart(2, '0')}}`;
      document.documentElement.style.setProperty('--font-trace-color', traceHex);
    }}
  }}

  function updateFontSize(val) {{
    document.documentElement.style.setProperty('--font-size-scale', val);
  }}

  document.querySelectorAll('.draggable-block').forEach(el => {{
    el.addEventListener('mousedown', (e) => {{
      const blockType = el.getAttribute('data-block') || 'grid';
      setActiveBlock(blockType);
      isDragging = true;
      startX = e.clientX;
      startY = e.clientY;
      dragInitialLayout = JSON.parse(JSON.stringify(layout));
      el.classList.add('is-dragging');
      e.stopPropagation();
      e.preventDefault();
    }});
  }});

  window.addEventListener('mousemove', (e) => {{
    if (!isDragging || !dragInitialLayout) return;
    const dx = (e.clientX - startX) / MM_TO_PX;
    const dy = (e.clientY - startY) / MM_TO_PX;

    if (activeBlockId === 'all') {{
      ['title', 'grid', 'copyGrid', 'footer'].forEach(k => {{
        if (layout[k] && dragInitialLayout[k]) {{
          layout[k].x = Math.max(-80, Math.min(80, dragInitialLayout[k].x + dx));
          layout[k].y = Math.max(-100, Math.min(100, dragInitialLayout[k].y + dy));
          updateBlockTransform(k);
        }}
      }});
    }} else {{
      const b = layout[activeBlockId];
      const initB = dragInitialLayout[activeBlockId];
      if (b && initB) {{
        b.x = Math.max(-80, Math.min(80, initB.x + dx));
        b.y = Math.max(-100, Math.min(100, initB.y + dy));
        updateBlockTransform(activeBlockId);
      }}
    }}
    updateIndicators();
  }});

  window.addEventListener('mouseup', () => {{
    if (!isDragging) return;
    isDragging = false;
    document.querySelectorAll('.draggable-block').forEach(el => el.classList.remove('is-dragging'));
  }});
  </script>
</body>
</html>"""


@router.get("/sets/{set_id}/print", response_class=HTMLResponse)
def print_sheet(
    set_id: str,
    answers: int = 0,
    show_seq: int = 0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    font_color: str = "#18181a",
    font_size_scale: float = 0.85,
    layout_config: str | None = None,
    db: Session = Depends(get_db),
):
    """
    A4 友好打印页。
    数学题：answers=0 练习卷；answers=1 答案卷。
    字帖：自动渲染 A4 田字格/米字格字帖排版。
    """
    qset = service.get_set(db, set_id)
    if not qset:
        raise HTTPException(status_code=404, detail="练习不存在")
    items = service.list_items(db, set_id)

    if is_zitie_set(qset.skill_code, qset.skill_label):
        html = _render_zitie_print_html(
            title=qset.title,
            skill_label=qset.skill_label,
            items=items,
            columns=qset.columns or 10,
            offset_x=offset_x,
            offset_y=offset_y,
            font_color=font_color,
            font_size_scale=font_size_scale,
            layout_config=layout_config,
        )
    else:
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
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    font_color: str = "#18181a",
    font_size_scale: float = 0.85,
    layout_config: str | None = None,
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
                offset_x=offset_x,
                offset_y=offset_y,
                font_color=font_color,
                font_size_scale=font_size_scale,
                layout_config=layout_config,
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
