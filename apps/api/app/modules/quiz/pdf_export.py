"""A4 PDF export for quiz worksheets (practice + answer key)."""

from __future__ import annotations

import io
import math
import re
from pathlib import Path
from typing import Any, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _register_font() -> str:
    """Prefer CJK-capable fonts on Windows/Linux/macOS."""
    candidates = (
        "C:\\Windows\\Fonts\\msyh.ttc",
        "C:\\Windows\\Fonts\\msyh.ttf",
        "C:\\Windows\\Fonts\\simsun.ttc",
        "C:\\Windows\\Fonts\\simhei.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    )
    for fp in candidates:
        try:
            if Path(fp).is_file():
                pdfmetrics.registerFont(TTFont("SKQuiz", fp))
                return "SKQuiz"
        except Exception:
            continue
    return "Helvetica"


def _esc(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _item_fields(it: Any) -> tuple[Any, str, str]:
    if isinstance(it, dict):
        return it.get("seq"), (it.get("prompt") or ""), str(it.get("answer") or "")
    return (
        getattr(it, "seq", ""),
        getattr(it, "prompt", "") or "",
        str(getattr(it, "answer", "") or ""),
    )


def build_quiz_pdf(
    *,
    title: str,
    skill_label: str,
    items: Sequence[Any],
    columns: int = 2,
    with_answers: bool = False,
    show_seq: bool = False,
) -> bytes:
    """
    A4 PDF：标题区与题目区留白适中；题区按行数均分行高，尽量铺满页面减少页底空洞。
    """
    font = _register_font()
    cols = max(1, min(int(columns or 2), 4))
    n = len(items)
    buf = io.BytesIO()

    margin_x = 9 * mm
    margin_y = 9 * mm
    page_w, page_h = A4
    usable_w = page_w - 2 * margin_x
    usable_h = page_h - 2 * margin_y

    # 标题区预留（标题+副标题+姓名栏+分隔线+与题干间距）
    header_h = 32 * mm
    body_h = max(usable_h - header_h, 80 * mm)

    rows_per_col = max(1, int(math.ceil(n / cols))) if n else 1
    target_row_h = body_h / rows_per_col
    # 放宽上限，80题/4栏时行高足以铺满题区
    min_row_h = 5.5 * mm
    max_row_h = 15 * mm if cols >= 3 else 16 * mm
    row_h = max(min_row_h, min(max_row_h, target_row_h))

    if cols >= 4:
        q_font = 10
    elif cols == 3:
        q_font = 11
    else:
        q_font = 12
    q_lead = max(q_font + 2, min(int(row_h * 0.5), q_font + 7))
    pad_v = max(1.0, (row_h - q_lead) / 2)

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_y,
        bottomMargin=margin_y,
        title=title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "QuizTitle",
        parent=styles["Heading1"],
        fontName=font,
        fontSize=14,
        leading=18,
        spaceAfter=2,
        spaceBefore=0,
        alignment=1,
        textColor=colors.Color(0.08, 0.08, 0.12),
    )
    meta_style = ParagraphStyle(
        "QuizMeta",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9,
        leading=12,
        alignment=1,
        textColor=colors.Color(0.35, 0.35, 0.4),
        spaceAfter=0,
    )
    q_style = ParagraphStyle(
        "QuizQ",
        parent=styles["Normal"],
        fontName=font,
        fontSize=q_font,
        leading=q_lead,
        spaceBefore=0,
        spaceAfter=0,
    )
    info_style = ParagraphStyle(
        "QuizInfo",
        parent=styles["Normal"],
        fontName=font,
        fontSize=10,
        leading=13,
        spaceAfter=0,
    )

    mode = "答案卷" if with_answers else "练习卷"
    story: list = []
    story.append(Paragraph(_esc(title), title_style))
    story.append(
        Paragraph(
            f"{_esc(skill_label)}　·　{mode}　·　共 {n} 题",
            meta_style,
        )
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            "姓名：____________　　班级：____________　　日期：____________　　用时：____________",
            info_style,
        )
    )
    story.append(Spacer(1, 2.5 * mm))
    story.append(
        HRFlowable(
            width="100%",
            thickness=1.0,
            color=colors.Color(0.25, 0.25, 0.3),
            spaceBefore=0,
            spaceAfter=0,
        )
    )
    # 分隔线与第一题之间明确留白（解决「题目与标题太近」）
    story.append(Spacer(1, 5 * mm))

    lines: list[str] = []
    for it in items:
        seq, prompt, answer = _item_fields(it)
        body = _esc(prompt).replace(" ", "&nbsp;")
        if show_seq:
            line = f"<b>{seq}.</b>&nbsp;{body}"
        else:
            line = body
        if with_answers:
            line += f'&nbsp;&nbsp;<font color="#0a7a4c"><b>（{_esc(answer)}）</b></font>'
        lines.append(line)

    col_w = usable_w / cols
    gap = 3 * mm

    table_style_common = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.Color(0.88, 0.88, 0.9)),
    ]

    if cols == 1:
        inner_data = [[Paragraph(line, q_style)] for line in lines]
        table = Table(
            inner_data,
            colWidths=[usable_w],
            rowHeights=[row_h] * len(lines) if lines else None,
        )
        table.setStyle(TableStyle(table_style_common))
        story.append(table)
    else:
        buckets: list[list[str]] = [[] for _ in range(cols)]
        for i, line in enumerate(lines):
            buckets[i // rows_per_col].append(line)

        col_tables = []
        for bucket in buckets:
            if not bucket:
                col_tables.append(Spacer(1, 1))
                continue
            inner_data = [[Paragraph(line, q_style)] for line in bucket]
            inner = Table(
                inner_data,
                colWidths=[col_w - gap],
                rowHeights=[row_h] * len(bucket),
            )
            inner.setStyle(TableStyle(table_style_common))
            col_tables.append(inner)

        outer = Table([col_tables], colWidths=[col_w] * cols)
        style_cmds = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]
        for c in range(cols - 1):
            style_cmds.append(
                ("LINEAFTER", (c, 0), (c, 0), 0.5, colors.Color(0.78, 0.78, 0.82))
            )
        outer.setStyle(TableStyle(style_cmds))
        story.append(outer)

    doc.build(story)
    return buf.getvalue()


def safe_filename(title: str, with_answers: bool) -> str:
    base = re.sub(r'[\\/:*?"<>|]+', "_", (title or "quiz").strip()) or "quiz"
    base = base[:60]
    suffix = "答案卷" if with_answers else "练习卷"
    return f"{base}_{suffix}.pdf"
