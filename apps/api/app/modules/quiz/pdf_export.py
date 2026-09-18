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
    return getattr(it, "seq", ""), getattr(it, "prompt", "") or "", str(getattr(it, "answer", "") or "")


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
    Build an A4 PDF.
    序号与题干写在同一行、同一单元格内，避免「序号一格、题目一格」造成错位混淆。
    多栏时按「先纵向填满再下一栏」排布。
    """
    font = _register_font()
    cols = max(1, min(int(columns or 2), 4))
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "QuizTitle",
        parent=styles["Heading1"],
        fontName=font,
        fontSize=14,
        leading=18,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "QuizMeta",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9,
        leading=12,
        textColor=colors.Color(0.3, 0.3, 0.3),
    )
    # 序号与题目同一段落，禁止在序号后优先断行
    q_font = 11 if cols >= 4 else (11 if cols == 3 else 12)
    q_lead = 16 if cols >= 4 else (18 if cols == 3 else 20)
    q_style = ParagraphStyle(
        "QuizQ",
        parent=styles["Normal"],
        fontName=font,
        fontSize=q_font,
        leading=q_lead,
        spaceBefore=1,
        spaceAfter=2,
    )
    info_style = ParagraphStyle(
        "QuizInfo",
        parent=styles["Normal"],
        fontName=font,
        fontSize=10,
        leading=14,
    )

    mode = "答案卷" if with_answers else "练习卷"
    story: list = []
    story.append(Paragraph(_esc(title), title_style))
    story.append(
        Paragraph(
            f"{_esc(skill_label)} · {mode} · 共 {len(items)} 题",
            meta_style,
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "姓名：__________　　班级：__________　　日期：__________　　用时：__________",
            info_style,
        )
    )
    story.append(Spacer(1, 6 * mm))

    # 每题：可选序号 + 题干（+ 答案）同一行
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

    usable = A4[0] - 24 * mm
    col_w = usable / cols
    gap = 4 * mm

    if cols == 1:
        for line in lines:
            story.append(Paragraph(line, q_style))
    else:
        # 纵向优先分栏：第 1 栏从上到下，再第 2 栏……
        n = len(lines)
        rows_per_col = int(math.ceil(n / cols)) if n else 0
        buckets: list[list[str]] = [[] for _ in range(cols)]
        for i, line in enumerate(lines):
            buckets[i // rows_per_col if rows_per_col else 0].append(line)

        col_tables = []
        for bucket in buckets:
            if not bucket:
                col_tables.append(Paragraph("", q_style))
                continue
            # 单列内题：每题一行，无内部竖线，序号与题目同格
            inner_data = [[Paragraph(line, q_style)] for line in bucket]
            inner = Table(inner_data, colWidths=[col_w - gap])
            inner.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 2),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                        # 仅底部分隔线，不要左右框，避免像「序号单独一列」
                        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.Color(0.88, 0.88, 0.88)),
                    ]
                )
            )
            col_tables.append(inner)

        outer = Table([col_tables], colWidths=[col_w] * cols)
        style_cmds = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]
        # 栏与栏之间一条浅竖线，不画横穿全表的网格
        for c in range(cols - 1):
            style_cmds.append(
                ("LINEAFTER", (c, 0), (c, 0), 0.5, colors.Color(0.8, 0.8, 0.8))
            )
        outer.setStyle(TableStyle(style_cmds))
        story.append(outer)

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("SK Platform · 题目练习", meta_style))

    doc.build(story)
    return buf.getvalue()


def safe_filename(title: str, with_answers: bool) -> str:
    base = re.sub(r'[\\/:*?"<>|]+', "_", (title or "quiz").strip()) or "quiz"
    base = base[:60]
    suffix = "答案卷" if with_answers else "练习卷"
    return f"{base}_{suffix}.pdf"
