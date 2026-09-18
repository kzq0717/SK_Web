"""Calligraphy practice sheet (字帖) PDF — 田字格 / 米字格 / 方格, E-zitie style."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def _register_font() -> str:
    candidates = (
        "C:\\Windows\\Fonts\\msyh.ttc",
        "C:\\Windows\\Fonts\\simsun.ttc",
        "C:\\Windows\\Fonts\\simhei.ttf",
        "C:\\Windows\\Fonts\\simkai.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    )
    for fp in candidates:
        try:
            if Path(fp).is_file():
                pdfmetrics.registerFont(TTFont("SKZitie", fp))
                return "SKZitie"
        except Exception:
            continue
    return "Helvetica"


def _parse_meta(analysis: str | None) -> tuple[str, bool]:
    grid, trace = "tian", True
    if not analysis:
        return grid, trace
    for part in analysis.split(";"):
        if part.startswith("grid="):
            grid = part.split("=", 1)[1].strip() or "tian"
        elif part.startswith("trace="):
            trace = part.split("=", 1)[1].strip() != "0"
    return grid, trace


def _draw_grid(
    c: canvas.Canvas,
    x: float,
    y: float,
    size: float,
    grid_type: str,
) -> None:
    """Draw one cell; y is bottom of cell."""
    ink = colors.Color(0.75, 0.15, 0.15)  # soft red like traditional paper
    light = colors.Color(0.92, 0.75, 0.75)
    c.setStrokeColor(ink)
    c.setLineWidth(1.0)
    c.rect(x, y, size, size, stroke=1, fill=0)

    c.setStrokeColor(light)
    c.setLineWidth(0.6)
    c.setDash(1, 2)
    mid_x = x + size / 2
    mid_y = y + size / 2
    if grid_type in ("tian", "mi"):
        c.line(mid_x, y, mid_x, y + size)
        c.line(x, mid_y, x + size, mid_y)
    if grid_type == "mi":
        c.line(x, y, x + size, y + size)
        c.line(x, y + size, x + size, y)
    c.setDash()


def build_zitie_pdf(
    *,
    title: str,
    skill_label: str,
    items: Sequence[Any],
    cells_per_row: int = 10,
    page_title: str | None = None,
) -> bytes:
    font = _register_font()
    chars: list[str] = []
    grid_type = "tian"
    trace = True
    for it in items:
        if isinstance(it, dict):
            ch = (it.get("prompt") or "")[:1]
            analysis = it.get("analysis")
        else:
            ch = (getattr(it, "prompt", "") or "")[:1]
            analysis = getattr(it, "analysis", None)
        if not ch:
            continue
        chars.append(ch)
        grid_type, trace = _parse_meta(analysis)

    if not chars:
        raise ValueError("没有可练习的汉字")

    cols = max(4, min(int(cells_per_row or 10), 12))
    margin = 12 * 2.834  # ~12mm in points
    page_w, page_h = A4
    usable_w = page_w - 2 * margin
    # header area
    header_bottom = page_h - margin - 48
    gap = 3
    cell = (usable_w - gap * (cols - 1)) / cols
    # rows that fit on one page under header
    usable_h = header_bottom - margin - 10
    rows_fit = max(1, int((usable_h + gap) // (cell + gap)))

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title or "字帖")

    def draw_header(page_no: int, total_pages: int) -> None:
        c.setFillColor(colors.Color(0.1, 0.1, 0.15))
        c.setFont(font, 14)
        t = page_title or title or "字帖练习"
        c.drawCentredString(page_w / 2, page_h - margin - 16, t)
        c.setFont(font, 9)
        c.setFillColor(colors.Color(0.4, 0.4, 0.45))
        c.drawCentredString(
            page_w / 2,
            page_h - margin - 30,
            f"{skill_label}　·　{'田字格' if grid_type=='tian' else '米字格' if grid_type=='mi' else '方格'}　·　共 {len(chars)} 字",
        )
        c.setFillColor(colors.Color(0.2, 0.2, 0.25))
        c.setFont(font, 9)
        c.drawString(margin, page_h - margin - 44, "姓名：__________")
        c.drawString(margin + 120, page_h - margin - 44, "日期：__________")
        c.setStrokeColor(colors.Color(0.7, 0.3, 0.3))
        c.setLineWidth(0.8)
        c.line(margin, header_bottom + 4, page_w - margin, header_bottom + 4)
        if total_pages > 1:
            c.setFont(font, 8)
            c.setFillColor(colors.Color(0.5, 0.5, 0.5))
            c.drawRightString(page_w - margin, margin / 2, f"{page_no}/{total_pages}")

    total_pages = max(1, (len(chars) + cols * rows_fit - 1) // (cols * rows_fit))
    idx = 0
    for page in range(1, total_pages + 1):
        draw_header(page, total_pages)
        y_top = header_bottom
        for r in range(rows_fit):
            if idx >= len(chars):
                break
            y = y_top - (r + 1) * cell - r * gap
            for col in range(cols):
                if idx >= len(chars):
                    break
                x = margin + col * (cell + gap)
                _draw_grid(c, x, y, cell, grid_type)
                ch = chars[idx]
                if trace:
                    # 浅灰描红范字
                    c.setFillColor(colors.Color(0.82, 0.82, 0.85))
                    font_size = cell * 0.72
                    c.setFont(font, font_size)
                    # vertical centering approximation
                    c.drawCentredString(x + cell / 2, y + cell * 0.22, ch)
                idx += 1
        c.showPage()

    c.save()
    return buf.getvalue()


def is_zitie_set(skill_code: str | None, skill_label: str | None = None) -> bool:
    code = (skill_code or "").lower()
    label = skill_label or ""
    return code == "zitie" or "字帖" in label
