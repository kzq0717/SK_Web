"""Calligraphy practice sheet (字帖) PDF — full A4, fonts, stroke progressive mode."""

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
from app.modules.quiz.stroke_data import get_stroke_data, svg_path_to_points

_FONT_CACHE: dict[str, str] = {}


def _register_font(font_path: str | None = None) -> str:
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


def _parse_meta(analysis: str | None) -> dict[str, str]:
    meta: dict[str, str] = {
        "grid": "tian",
        "trace": "1",
        "style": "trace",
        "step": "",
        "total": "",
        "font": "",
    }
    if not analysis:
        return meta
    for part in analysis.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        meta[k.strip()] = v.strip()
    return meta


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


def _map_pt(x: float, y: float, cell_x: float, cell_y: float, size: float) -> tuple[float, float]:
    """Map hanzi-writer 1024 coord (y-down) into cell (reportlab y-up)."""
    pad = size * 0.1
    box = size - 2 * pad
    rx = cell_x + pad + (x / 1024.0) * box
    ry = cell_y + pad + box - (y / 1024.0) * box
    return rx, ry


def _stroke_polylines(char: str) -> list[list[tuple[float, float]]]:
    """
    Return list of strokes as polylines in 1024 space.
    Prefer medians (centerlines); fallback to SVG stroke path sampling.
    """
    data = get_stroke_data(char)
    if not data:
        return []
    medians = data.get("medians") or []
    lines: list[list[tuple[float, float]]] = []
    if medians:
        for m in medians:
            pts = [(float(p[0]), float(p[1])) for p in m if len(p) >= 2]
            if len(pts) >= 2:
                lines.append(pts)
        if lines:
            return lines
    for path in data.get("strokes") or []:
        pts = svg_path_to_points(path, samples_per_curve=12)
        if len(pts) >= 2:
            lines.append(pts)
    return lines


def _draw_strokes(
    c: canvas.Canvas,
    x: float,
    y: float,
    size: float,
    char: str,
    step: int | None,
) -> bool:
    """Draw cumulative strokes 1..step. Returns True if data drawn."""
    lines = _stroke_polylines(char)
    if not lines:
        return False
    n = len(lines)
    if step is None or step <= 0:
        upto = n
    else:
        upto = max(1, min(int(step), n))

    c.setLineCap(1)
    c.setLineJoin(1)
    for si in range(upto):
        pts = lines[si]
        if len(pts) < 2:
            continue
        is_current = si == upto - 1
        if is_current:
            c.setStrokeColor(colors.Color(0.15, 0.15, 0.18))
            c.setLineWidth(max(1.8, size * 0.055))
        else:
            c.setStrokeColor(colors.Color(0.62, 0.62, 0.68))
            c.setLineWidth(max(1.2, size * 0.04))
        p0 = _map_pt(pts[0][0], pts[0][1], x, y, size)
        path_obj = c.beginPath()
        path_obj.moveTo(p0[0], p0[1])
        for px, py in pts[1:]:
            q = _map_pt(px, py, x, y, size)
            path_obj.lineTo(q[0], q[1])
        c.drawPath(path_obj, stroke=1, fill=0)

    # step badge
    c.setFillColor(colors.Color(0.7, 0.25, 0.25))
    c.setFont("Helvetica", max(7, min(11, size * 0.14)))
    c.drawRightString(x + size - 3, y + 3, f"{upto}/{n}")
    return True


def build_zitie_pdf(
    *,
    title: str,
    skill_label: str,
    items: Sequence[Any],
    cells_per_row: int = 10,
    page_title: str | None = None,
    font_path: str | None = None,
) -> bytes:
    cells: list[dict[str, Any]] = []
    grid_type = "tian"
    meta_font = None
    style_mode = "trace"

    for it in items:
        if isinstance(it, dict):
            ch = (it.get("prompt") or "")[:1]
            analysis = it.get("analysis")
        else:
            ch = (getattr(it, "prompt", "") or "")[:1]
            analysis = getattr(it, "analysis", None)
        if not ch:
            continue
        meta = _parse_meta(analysis)
        grid_type = meta.get("grid") or "tian"
        style_mode = meta.get("style") or "trace"
        if meta.get("font"):
            meta_font = meta["font"]
        step_raw = meta.get("step") or ""
        step = int(step_raw) if step_raw.isdigit() else None
        cells.append(
            {
                "ch": ch,
                "trace": meta.get("trace", "1") != "0",
                "style": style_mode,
                "step": step,
            }
        )

    if not cells:
        raise ValueError("没有可练习的汉字")

    font = _register_font(font_path or meta_font)
    cols = max(4, min(int(cells_per_row or 10), 12))

    page_w, page_h = A4
    margin_x = 12 * mm
    margin_top = 14 * mm
    margin_bottom = 12 * mm
    header_h = 28 * mm
    footer_h = 8 * mm

    usable_w = page_w - 2 * margin_x
    usable_h = page_h - margin_top - margin_bottom - header_h - footer_h
    gap = 2.2 * mm
    cell_w = (usable_w - gap * (cols - 1)) / cols
    rows_fit = max(1, int((usable_h + gap) / (cell_w + gap)))
    cell = min(cell_w, (usable_h - gap * (rows_fit - 1)) / rows_fit)
    grid_w = cols * cell + (cols - 1) * gap
    grid_h = rows_fit * cell + (rows_fit - 1) * gap
    origin_x = margin_x + (usable_w - grid_w) / 2
    body_top = page_h - margin_top - header_h
    origin_y_top = body_top - (usable_h - grid_h) / 2

    cells_per_page = cols * rows_fit
    total_pages = max(1, math.ceil(len(cells) / cells_per_page))
    grid_label = {"tian": "田字格", "mi": "米字格", "fang": "方格"}.get(grid_type, "田字格")
    style_label = "笔画渐进" if style_mode == "stroke" else "描红"

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title or "字帖")

    def draw_page_chrome(page_no: int) -> None:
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
        c.setFillColor(colors.Color(0.12, 0.1, 0.12))
        c.setFont(font, 16)
        c.drawCentredString(page_w / 2, page_h - margin_top - 12, page_title or title or "字帖练习")
        c.setFont(font, 9)
        c.setFillColor(colors.Color(0.4, 0.35, 0.35))
        c.drawCentredString(
            page_w / 2,
            page_h - margin_top - 26,
            f"{skill_label}  ·  {grid_label}  ·  {style_label}  ·  共 {len(cells)} 格"
            + (f"  ·  {page_no}/{total_pages}" if total_pages > 1 else ""),
        )
        c.setFillColor(colors.Color(0.25, 0.25, 0.28))
        c.setFont(font, 10)
        y_info = page_h - margin_top - 42
        c.drawString(margin_x, y_info, "姓名：______________")
        c.drawString(margin_x + 70 * mm, y_info, "日期：______________")
        c.setStrokeColor(colors.Color(0.75, 0.35, 0.35))
        c.setLineWidth(1.0)
        c.line(margin_x, body_top + 2 * mm, page_w - margin_x, body_top + 2 * mm)
        c.setFont(font, 8)
        c.setFillColor(colors.Color(0.55, 0.55, 0.55))
        c.drawCentredString(page_w / 2, margin_bottom - 6, "SK Platform · 字帖练习")

    idx = 0
    for page in range(1, total_pages + 1):
        draw_page_chrome(page)
        for r in range(rows_fit):
            if idx >= len(cells):
                break
            y = origin_y_top - (r + 1) * cell - r * gap
            for col in range(cols):
                if idx >= len(cells):
                    break
                x = origin_x + col * (cell + gap)
                cell_info = cells[idx]
                _draw_grid(c, x, y, cell, grid_type)
                ch = cell_info["ch"]
                if cell_info["style"] == "stroke":
                    ok = _draw_strokes(c, x, y, cell, ch, cell_info.get("step"))
                    if not ok:
                        # 无笔画数据时仅显示淡字 + 提示，避免「多格同一完整字」误解
                        c.setFillColor(colors.Color(0.85, 0.85, 0.88))
                        c.setFont(font, cell * 0.5)
                        c.drawCentredString(x + cell / 2, y + cell * 0.28, ch)
                        c.setFillColor(colors.Color(0.75, 0.4, 0.4))
                        c.setFont("Helvetica", max(6, cell * 0.1))
                        c.drawCentredString(x + cell / 2, y + 4, "no stroke")
                elif cell_info.get("trace"):
                    c.setFillColor(colors.Color(0.78, 0.78, 0.82))
                    c.setFont(font, cell * 0.68)
                    c.drawCentredString(x + cell / 2, y + cell * 0.22, ch)
                idx += 1
        c.showPage()

    c.save()
    return buf.getvalue()


def is_zitie_set(skill_code: str | None, skill_label: str | None = None) -> bool:
    code = (skill_code or "").lower()
    label = skill_label or ""
    return code == "zitie" or "字帖" in label
