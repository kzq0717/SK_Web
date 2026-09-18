"""Calligraphy practice sheet (字帖) PDF — full A4, selectable local font."""

from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.modules.quiz.fonts_util import resolve_font_path


_FONT_CACHE: dict[str, str] = {}


def _register_font(font_path: str | None = None) -> str:
    """Register and return reportlab font name."""
    resolved = resolve_font_path(font_path) if font_path else None
    candidates: list[str] = []
    if resolved:
        candidates.append(resolved)
    candidates.extend(
        [
            r"C:\Windows\Fonts\simkai.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/arphic/uming.ttc",
            "/System/Library/Fonts/PingFang.ttc",
        ]
    )
    for fp in candidates:
        if not fp or not Path(fp).is_file():
            continue
        key = str(Path(fp).resolve())
        if key in _FONT_CACHE:
            return _FONT_CACHE[key]
        try:
            name = f"SKZ_{abs(hash(key)) % 10_000_000}"
            pdfmetrics.registerFont(TTFont(name, key))
            _FONT_CACHE[key] = name
            return name
        except Exception:
            continue
    return "Helvetica"


def _parse_meta(analysis: str | None) -> tuple[str, bool, str | None]:
    grid, trace, font = "tian", True, None
    if not analysis:
        return grid, trace, font
    for part in analysis.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k, v = k.strip(), v.strip()
        if k == "grid":
            grid = v or "tian"
        elif k == "trace":
            trace = v != "0"
        elif k == "font":
            font = v or None
    return grid, trace, font


def _draw_grid(c: canvas.Canvas, x: float, y: float, size: float, grid_type: str) -> None:
    ink = colors.Color(0.78, 0.22, 0.22)
    light = colors.Color(0.93, 0.78, 0.78)
    c.setStrokeColor(ink)
    c.setLineWidth(1.15)
    c.rect(x, y, size, size, stroke=1, fill=0)
    c.setStrokeColor(light)
    c.setLineWidth(0.55)
    c.setDash(1.2, 1.8)
    mx, my = x + size / 2, y + size / 2
    if grid_type in ("tian", "mi"):
        c.line(mx, y + 1, mx, y + size - 1)
        c.line(x + 1, my, x + size - 1, my)
    if grid_type == "mi":
        c.line(x + 1, y + 1, x + size - 1, y + size - 1)
        c.line(x + 1, y + size - 1, x + size - 1, y + 1)
    c.setDash()


def build_zitie_pdf(
    *,
    title: str,
    skill_label: str,
    items: Sequence[Any],
    cells_per_row: int = 10,
    page_title: str | None = None,
    font_path: str | None = None,
) -> bytes:
    chars: list[str] = []
    grid_type = "tian"
    trace = True
    meta_font = None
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
        grid_type, trace, meta_font = _parse_meta(analysis)

    if not chars:
        raise ValueError("没有可练习的汉字")

    font = _register_font(font_path or meta_font)
    cols = max(4, min(int(cells_per_row or 10), 12))

    # ---- page geometry: fill A4 ----
    page_w, page_h = A4
    margin_x = 12 * mm
    margin_top = 14 * mm
    margin_bottom = 12 * mm
    header_h = 28 * mm
    footer_h = 8 * mm

    usable_w = page_w - 2 * margin_x
    usable_h = page_h - margin_top - margin_bottom - header_h - footer_h

    gap = 2.2 * mm
    # cell size from column count (width-driven)
    cell_w = (usable_w - gap * (cols - 1)) / cols
    # how many rows fit with this cell size
    rows_fit = max(1, int((usable_h + gap) / (cell_w + gap)))
    # re-expand cell height to use remaining vertical space evenly
    cell = min(cell_w, (usable_h - gap * (rows_fit - 1)) / rows_fit)
    # center grid block horizontally & vertically in body
    grid_w = cols * cell + (cols - 1) * gap
    grid_h = rows_fit * cell + (rows_fit - 1) * gap
    origin_x = margin_x + (usable_w - grid_w) / 2
    body_top = page_h - margin_top - header_h
    origin_y_top = body_top - (usable_h - grid_h) / 2  # top of first row

    cells_per_page = cols * rows_fit
    total_pages = max(1, math.ceil(len(chars) / cells_per_page))

    grid_label = {"tian": "田字格", "mi": "米字格", "fang": "方格"}.get(grid_type, "田字格")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title or "字帖")

    def draw_page_chrome(page_no: int) -> None:
        # outer soft frame
        c.setStrokeColor(colors.Color(0.85, 0.55, 0.55))
        c.setLineWidth(0.8)
        c.roundRect(
            margin_x - 3 * mm,
            margin_bottom - 2 * mm,
            page_w - 2 * (margin_x - 3 * mm),
            page_h - margin_top - margin_bottom + 5 * mm,
            4,
            stroke=1,
            fill=0,
        )
        # title
        c.setFillColor(colors.Color(0.12, 0.1, 0.12))
        c.setFont(font, 16)
        t = page_title or title or "字帖练习"
        c.drawCentredString(page_w / 2, page_h - margin_top - 12, t)
        # subtitle
        c.setFont(font, 9)
        c.setFillColor(colors.Color(0.4, 0.35, 0.35))
        c.drawCentredString(
            page_w / 2,
            page_h - margin_top - 26,
            f"{skill_label}  ·  {grid_label}  ·  共 {len(chars)} 字"
            + (f"  ·  {page_no}/{total_pages}" if total_pages > 1 else ""),
        )
        # name line
        c.setFillColor(colors.Color(0.25, 0.25, 0.28))
        c.setFont(font, 10)
        y_info = page_h - margin_top - 42
        c.drawString(margin_x, y_info, "姓名：______________")
        c.drawString(margin_x + 70 * mm, y_info, "日期：______________")
        # divider
        c.setStrokeColor(colors.Color(0.75, 0.35, 0.35))
        c.setLineWidth(1.0)
        c.line(margin_x, body_top + 2 * mm, page_w - margin_x, body_top + 2 * mm)
        # footer
        c.setFont(font, 8)
        c.setFillColor(colors.Color(0.55, 0.55, 0.55))
        c.drawCentredString(page_w / 2, margin_bottom - 6, "SK Platform · 字帖练习")

    idx = 0
    for page in range(1, total_pages + 1):
        draw_page_chrome(page)
        for r in range(rows_fit):
            if idx >= len(chars):
                break
            y = origin_y_top - (r + 1) * cell - r * gap
            for col in range(cols):
                if idx >= len(chars):
                    break
                x = origin_x + col * (cell + gap)
                _draw_grid(c, x, y, cell, grid_type)
                ch = chars[idx]
                if trace:
                    c.setFillColor(colors.Color(0.78, 0.78, 0.82))
                    fs = cell * 0.68
                    c.setFont(font, fs)
                    # baseline approx for CJK centering
                    c.drawCentredString(x + cell / 2, y + cell * 0.22, ch)
                idx += 1
        c.showPage()

    c.save()
    return buf.getvalue()


def is_zitie_set(skill_code: str | None, skill_label: str | None = None) -> bool:
    code = (skill_code or "").lower()
    label = skill_label or ""
    return code == "zitie" or "字帖" in label
