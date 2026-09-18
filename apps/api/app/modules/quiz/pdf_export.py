"""A4 PDF export for quiz worksheets (practice + answer key)."""

from __future__ import annotations

import io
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


def build_quiz_pdf(
    *,
    title: str,
    skill_label: str,
    items: Sequence[Any],
    columns: int = 2,
    with_answers: bool = False,
) -> bytes:
    """
    Build an A4 PDF. items need .seq, .prompt, .answer attributes (or dicts).
    """
    font = _register_font()
    cols = max(1, min(int(columns or 2), 3))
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
    cell_style = ParagraphStyle(
        "QuizCell",
        parent=styles["Normal"],
        fontName=font,
        fontSize=11,
        leading=16,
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
    story.append(Spacer(1, 5 * mm))

    # Prepare cell paragraphs in reading order, then place into N columns row-wise
    cells: list[str] = []
    for it in items:
        if isinstance(it, dict):
            seq = it.get("seq")
            prompt = it.get("prompt") or ""
            answer = it.get("answer") or ""
        else:
            seq = getattr(it, "seq", "")
            prompt = getattr(it, "prompt", "") or ""
            answer = getattr(it, "answer", "") or ""
        # Keep underline blanks for practice sheet
        line = f"<b>{seq}.</b> {_esc(prompt)}"
        if with_answers:
            line += f' &nbsp;<font color="#007755"><b>（{ _esc(str(answer)) }）</b></font>'
        cells.append(line)

    # Pad to full rows
    while len(cells) % cols:
        cells.append("")

    data: list[list] = []
    for i in range(0, len(cells), cols):
        row = [
            Paragraph(cells[i + j], cell_style) if cells[i + j] else Paragraph("", cell_style)
            for j in range(cols)
        ]
        data.append(row)

    usable = A4[0] - 24 * mm
    col_w = usable / cols
    table = Table(data, colWidths=[col_w] * cols, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("BOX", (0, 0), (-1, -1), 0.3, colors.Color(0.75, 0.75, 0.75)),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.Color(0.85, 0.85, 0.85)),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8 * mm))
    story.append(
        Paragraph(
            "SK Platform · 题目练习",
            meta_style,
        )
    )

    doc.build(story)
    return buf.getvalue()


def safe_filename(title: str, with_answers: bool) -> str:
    base = re.sub(r'[\\/:*?"<>|]+', "_", (title or "quiz").strip()) or "quiz"
    base = base[:60]
    suffix = "答案卷" if with_answers else "练习卷"
    return f"{base}_{suffix}.pdf"
