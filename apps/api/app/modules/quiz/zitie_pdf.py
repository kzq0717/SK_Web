"""Calligraphy practice sheet (字帖) PDF — full A4, fonts, stroke progressive mode."""

from __future__ import annotations

import io
import json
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
        "color": "red",
        "step": "",
        "total": "",
        "font": "",
        "rep": "",
        "poem_title": "",
        "poem_author": "",
        "layout_mode": "",
        "bg_style": "",
        "section": "",
        "offset_x": "",
        "offset_y": "",
        "font_color": "",
        "font_size_scale": "",
    }
    if not analysis:
        return meta
    for part in analysis.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        meta[k.strip()] = v.strip()
    return meta


def _find_bg_image(bg_style: str | None) -> str | None:
    if not bg_style or bg_style == "none":
        return None
    candidates = [
        Path(r"d:\Project\Web\SK_Web\apps\api\storage\backgrounds") / f"{bg_style}.jpg",
        Path(r"d:\Project\Web\SK_Web\apps\web\public\backgrounds") / f"{bg_style}.jpg",
    ]
    for p in candidates:
        if p.is_file():
            return str(p.resolve())
    return None


def _get_grid_palette(color_key: str) -> tuple[colors.Color, colors.Color]:
    ck = (color_key or "red").lower()
    if ck == "green":
        return colors.Color(0.18, 0.52, 0.22), colors.Color(0.72, 0.88, 0.75)
    elif ck == "black":
        return colors.Color(0.28, 0.28, 0.28), colors.Color(0.82, 0.82, 0.82)
    elif ck == "blue":
        return colors.Color(0.15, 0.42, 0.72), colors.Color(0.76, 0.85, 0.95)
    # default red
    return colors.Color(0.78, 0.22, 0.22), colors.Color(0.93, 0.78, 0.78)


def _draw_grid(c: canvas.Canvas, x: float, y: float, size: float, grid_type: str, color_key: str = "red") -> None:
    ink, light = _get_grid_palette(color_key)

    if grid_type == "line":
        # 横线格：上下边框
        c.setStrokeColor(ink)
        c.setLineWidth(1.0)
        c.line(x, y, x + size, y)
        c.line(x, y + size, x + size, y + size)
        c.setStrokeColor(light)
        c.setLineWidth(0.4)
        c.line(x, y, x, y + size)
        c.line(x + size, y, x + size, y + size)
        return

    if grid_type == "pinyin":
        # 拼音田字格：上部 28% 为拼音四线三格，下部 72% 为田字格
        py_h = size * 0.28
        char_h = size - py_h

        # 外框
        c.setStrokeColor(ink)
        c.setLineWidth(1.15)
        c.rect(x, y, size, size, stroke=1, fill=0)

        # 拼音与汉字分隔实线
        c.line(x, y + char_h, x + size, y + char_h)

        # 拼音中间两根虚线
        c.setStrokeColor(light)
        c.setLineWidth(0.5)
        c.setDash(1.2, 1.8)
        py_step = py_h / 3.0
        c.line(x + 1, y + char_h + py_step, x + size - 1, y + char_h + py_step)
        c.line(x + 1, y + char_h + py_step * 2, x + size - 1, y + char_h + py_step * 2)

        # 下部田字格十字虚线
        mx, my = x + size / 2, y + char_h / 2
        c.line(mx, y + 1, mx, y + char_h - 1)
        c.line(x + 1, my, x + size - 1, my)
        c.setDash()
        return

    # 外边框
    c.setStrokeColor(ink)
    c.setLineWidth(1.15)
    c.rect(x, y, size, size, stroke=1, fill=0)

    if grid_type == "fang":
        # 纯方格：无内线
        return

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
    elif grid_type == "hui":
        # 回字格（回宫格）：内方框
        inner_s = size * 0.56
        offset = (size - inner_s) / 2
        c.rect(x + offset, y + offset, inner_s, inner_s, stroke=1, fill=0)
    elif grid_type == "jiugong":
        # 九宫格：三等分横竖虚线
        s1 = size / 3.0
        s2 = size * 2.0 / 3.0
        c.line(x + s1, y + 1, x + s1, y + size - 1)
        c.line(x + s2, y + 1, x + s2, y + size - 1)
        c.line(x + 1, y + s1, x + size - 1, y + s1)
        c.line(x + 1, y + s2, x + size - 1, y + s2)

    c.setDash()


def _draw_svg_path_to_canvas(c: canvas.Canvas, path_str: str, map_fn) -> None:
    """Parse SVG path (M, L, Q, C, Z) and draw as filled vector bezier in ReportLab."""
    import re
    tokens = re.findall(r"([MLQCZmlqcz])|(-?\d*\.?\d+(?:e[-+]?\d+)?)", path_str, re.I)
    tokens = [m[0] or m[1] for m in tokens if m[0] or m[1]]
    i = 0
    cmd = "M"
    cx, cy = 0.0, 0.0
    start_pt = (0.0, 0.0)
    path_obj = c.beginPath()

    def num() -> float:
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        t = tokens[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in ("Z", "z"):
                path_obj.close()
                cx, cy = start_pt
            continue

        if cmd in ("M", "m"):
            x, y = num(), num()
            if cmd == "m":
                x += cx; y += cy
            cx, cy = x, y
            start_pt = (cx, cy)
            rx, ry = map_fn(cx, cy)
            path_obj.moveTo(rx, ry)
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x, y = num(), num()
            if cmd == "l":
                x += cx; y += cy
            cx, cy = x, y
            rx, ry = map_fn(cx, cy)
            path_obj.lineTo(rx, ry)
        elif cmd in ("Q", "q"):
            x1, y1, x, y = num(), num(), num(), num()
            if cmd == "q":
                x1 += cx; y1 += cy
                x += cx; y += cy
            # Quad to Cubic Bezier conversion
            cx1 = cx + (2.0 / 3.0) * (x1 - cx)
            cy1 = cy + (2.0 / 3.0) * (y1 - cy)
            cx2 = x + (2.0 / 3.0) * (x1 - x)
            cy2 = y + (2.0 / 3.0) * (y1 - y)
            rx1, ry1 = map_fn(cx1, cy1)
            rx2, ry2 = map_fn(cx2, cy2)
            rx, ry = map_fn(x, y)
            path_obj.curveTo(rx1, ry1, rx2, ry2, rx, ry)
            cx, cy = x, y
        elif cmd in ("C", "c"):
            x1, y1, x2, y2, x, y = num(), num(), num(), num(), num(), num()
            if cmd == "c":
                x1 += cx; y1 += cy
                x2 += cx; y2 += cy
                x += cx; y += cy
            rx1, ry1 = map_fn(x1, y1)
            rx2, ry2 = map_fn(x2, y2)
            rx, ry = map_fn(x, y)
            path_obj.curveTo(rx1, ry1, rx2, ry2, rx, ry)
            cx, cy = x, y
        else:
            i += 1

    c.drawPath(path_obj, fill=1, stroke=0)


def _draw_strokes(
    c: canvas.Canvas,
    x: float,
    y: float,
    size: float,
    char: str,
    step: int | None,
    scale: float = 0.85,
) -> bool:
    """Draw progressive strokes with filled vector paths. Returns True if data drawn."""
    data = get_stroke_data(char)
    if not data or not data.get("strokes"):
        return False

    raw_strokes = data["strokes"]
    n = len(raw_strokes)
    upto = n if (step is None or step <= 0) else max(1, min(int(step), n))

    scale = max(0.5, min(0.95, scale))
    pad = size * (1.0 - scale) / 2.0
    box = size * scale

    # HanziWriter: (0,0) is origin on baseline, Y goes UP (top ~900, bottom ~-124).
    # In ReportLab, Y also goes UP.
    def map_pt(px: float, py: float) -> tuple[float, float]:
        rx = x + pad + (px / 1024.0) * box
        ry = y + pad + ((py + 124.0) / 1024.0) * box
        return rx, ry

    # 1. 绘制未来的笔画（极浅灰色，供轮廓参考）
    c.setFillColor(colors.Color(0.88, 0.88, 0.92))
    for s_idx in range(upto, n):
        try:
            _draw_svg_path_to_canvas(c, raw_strokes[s_idx], map_pt)
        except Exception:
            pass

    # 2. 绘制之前已完成的笔画（深色墨黑）
    c.setFillColor(colors.Color(0.22, 0.22, 0.25))
    for s_idx in range(upto - 1):
        try:
            _draw_svg_path_to_canvas(c, raw_strokes[s_idx], map_pt)
        except Exception:
            pass

    # 3. 绘制当前新增的笔画（醒目朱红色高亮）
    c.setFillColor(colors.Color(0.85, 0.22, 0.22))
    try:
        _draw_svg_path_to_canvas(c, raw_strokes[upto - 1], map_pt)
    except Exception:
        pass

    # 笔画序号角标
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
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    font_color: str = "#18181a",
    font_size_scale: float = 0.85,
    layout_config: str | dict[str, Any] | None = None,
) -> bytes:
    cells: list[dict[str, Any]] = []
    grid_type = "tian"
    grid_color = "red"
    meta_font = None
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
        if isinstance(it, dict):
            ch = (it.get("prompt") or "")[:1]
            analysis = it.get("analysis")
        else:
            ch = (getattr(it, "prompt", "") or "")[:1]
            analysis = getattr(it, "analysis", None)
        meta = _parse_meta(analysis)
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
        if meta.get("font"):
            meta_font = meta["font"]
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
        step = int(step_raw) if step_raw.isdigit() else None
        cells.append(
            {
                "ch": ch,
                "trace": meta.get("trace", "1") != "0",
                "style": style_mode,
                "color": grid_color,
                "step_raw": step_raw,
                "step": step,
                "section": meta.get("section", ""),
            }
        )

    if not cells:
        raise ValueError("没有可练习的格子数据")

    if offset_x == 0.0 and meta_offset_x != 0.0:
        offset_x = meta_offset_x
    if offset_y == 0.0 and meta_offset_y != 0.0:
        offset_y = meta_offset_y

    # 解析模块化布局配置 (layout_config)
    cfg: dict[str, Any] = {}
    if isinstance(layout_config, str) and layout_config.strip():
        try:
            cfg = json.loads(layout_config)
        except Exception:
            pass
    elif isinstance(layout_config, dict):
        cfg = layout_config

    global_scale = float(cfg.get("globalScale") or 1.0)
    title_cfg = cfg.get("title") or {}
    grid_cfg = cfg.get("grid") or {}
    copy_grid_cfg = cfg.get("copyGrid") or {}
    footer_cfg = cfg.get("footer") or {}

    title_x = float(title_cfg.get("x", offset_x))
    title_y = float(title_cfg.get("y", offset_y))
    title_scale = float(title_cfg.get("scale", 1.0)) * global_scale

    grid_x = float(grid_cfg.get("x", offset_x))
    grid_y = float(grid_cfg.get("y", offset_y))
    grid_scale = float(grid_cfg.get("scale", 1.0)) * global_scale

    copy_grid_x = float(copy_grid_cfg.get("x", grid_x))
    copy_grid_y = float(copy_grid_cfg.get("y", grid_y))
    copy_grid_scale = float(copy_grid_cfg.get("scale", 1.0)) * global_scale

    footer_x = float(footer_cfg.get("x", offset_x))
    footer_y = float(footer_cfg.get("y", offset_y))
    footer_scale = float(footer_cfg.get("scale", 1.0)) * global_scale

    # 字体颜色解析
    def parse_hex_color(hex_str: str, default: colors.Color) -> colors.Color:
        if not hex_str:
            return default
        try:
            clean = hex_str.strip().lstrip("#")
            if len(clean) == 3:
                clean = "".join([c * 2 for c in clean])
            if len(clean) == 6:
                r = int(clean[0:2], 16) / 255.0
                g = int(clean[2:4], 16) / 255.0
                b = int(clean[4:6], 16) / 255.0
                return colors.Color(r, g, b)
        except Exception:
            pass
        return default

    effective_font_color = font_color or meta_font_color or "#18181a"
    primary_font_color = parse_hex_color(effective_font_color, colors.Color(0.12, 0.1, 0.12))
    # 描红字柔和浅色调
    trace_font_color = colors.Color(
        primary_font_color.red * 0.35 + 0.65,
        primary_font_color.green * 0.35 + 0.65,
        primary_font_color.blue * 0.35 + 0.65,
    )

    font = _register_font(font_path or meta_font)
    if layout_mode in ("poem_5", "poem_copy"):
        cols = 5
    elif layout_mode == "poem_7":
        cols = 7
    else:
        cols = max(4, min(int(cells_per_row or 10), 12))

    page_w, page_h = A4
    margin_x = 14 * mm
    margin_top = 16 * mm
    margin_bottom = 14 * mm
    is_poem = bool(poem_title or layout_mode in ("poem_5", "poem_7", "poem_copy"))
    header_h = (34 * mm) if is_poem else (28 * mm)
    footer_h = 10 * mm

    usable_w = page_w - 2 * margin_x
    usable_h = page_h - margin_top - margin_bottom - header_h - footer_h

    card_gap = 14 * mm
    copy_cell = 0.0
    copy_gap = 0.0
    copy_grid_w = 0.0
    copy_origin_x = 0.0

    if layout_mode == "poem_5":
        cols = 5
        base_cell = 26 * mm
        base_gap = 3.8 * mm
        cell = base_cell * grid_scale
        gap = base_gap * grid_scale
        rows_fit = 4
        grid_w = cols * cell + (cols - 1) * gap
        grid_h = rows_fit * cell + (rows_fit - 1) * gap
        origin_x = (page_w - grid_w) / 2 + grid_x * mm
        usable_y_center = (margin_bottom + footer_h + (page_h - margin_top - header_h)) / 2
        origin_y_top = usable_y_center + grid_h / 2 - grid_y * mm
    elif layout_mode == "poem_7":
        cols = 7
        base_cell = 21 * mm
        base_gap = 3.0 * mm
        cell = base_cell * grid_scale
        gap = base_gap * grid_scale
        rows_fit = 4
        grid_w = cols * cell + (cols - 1) * gap
        grid_h = rows_fit * cell + (rows_fit - 1) * gap
        origin_x = (page_w - grid_w) / 2 + grid_x * mm
        usable_y_center = (margin_bottom + footer_h + (page_h - margin_top - header_h)) / 2
        origin_y_top = usable_y_center + grid_h / 2 - grid_y * mm
    elif layout_mode == "poem_copy":
        cols = 5
        base_cell = 19.5 * mm
        base_gap = 2.4 * mm
        cell = base_cell * grid_scale
        gap = base_gap * grid_scale
        copy_cell = base_cell * copy_grid_scale
        copy_gap = base_gap * copy_grid_scale
        rows_fit = 8
        card_gap = 16 * mm
        grid_w = cols * cell + (cols - 1) * gap
        copy_grid_w = cols * copy_cell + (cols - 1) * copy_gap
        grid_h = (4 * cell + 3 * gap) + (4 * copy_cell + 3 * copy_gap) + card_gap
        origin_x = (page_w - grid_w) / 2 + grid_x * mm
        copy_origin_x = (page_w - copy_grid_w) / 2 + copy_grid_x * mm
        usable_y_center = (margin_bottom + footer_h + (page_h - margin_top - header_h)) / 2
        origin_y_top = usable_y_center + grid_h / 2 - grid_y * mm
    else:
        base_gap = 2.2 * mm
        gap = base_gap * grid_scale
        cell_w = (usable_w - gap * (cols - 1)) / cols
        rows_fit = max(1, int((usable_h + gap) / (cell_w + gap)))
        cell = min(cell_w, (usable_h - gap * (rows_fit - 1)) / rows_fit) * grid_scale
        grid_w = cols * cell + (cols - 1) * gap
        grid_h = rows_fit * cell + (rows_fit - 1) * gap
        origin_x = margin_x + (usable_w - grid_w) / 2 + grid_x * mm
        body_top = page_h - margin_top - header_h
        origin_y_top = body_top - (usable_h - grid_h) / 2 - grid_y * mm

    bg_file = _find_bg_image(bg_style)

    cells_per_page = cols * rows_fit
    total_pages = max(1, math.ceil(len(cells) / cells_per_page))
    grid_label = {
        "tian": "田字格",
        "mi": "米字格",
        "hui": "回字格",
        "jiugong": "九宫格",
        "fang": "方格",
        "line": "横线格",
        "pinyin": "拼音田字格",
    }.get(grid_type, "田字格")
    style_label = {
        "stroke": "笔顺分解",
        "copy": "范字临摹",
        "blank": "空白练字",
        "trace": "描红",
    }.get(style_mode, "描红")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title or (f"《{poem_title}》" if poem_title else "字帖"))

    ink, light = _get_grid_palette(grid_color)

    def draw_page_chrome(page_no: int) -> None:
        if bg_file and Path(bg_file).is_file():
            try:
                c.drawImage(str(bg_file), 0, 0, width=page_w, height=page_h, preserveAspectRatio=False)
            except Exception:
                pass

        if is_poem:
            # 绘制古典雅致双线八角边框 (有背景时将上层设为透明 fill=0，完全突出背景国风画卷)
            if not bg_file:
                c.setFillColor(colors.Color(1, 1, 1, alpha=1.0))
                c.setStrokeColor(ink)
                c.setLineWidth(1.4)
                c.roundRect(
                    margin_x - 3 * mm,
                    margin_bottom - 2 * mm,
                    page_w - 2 * (margin_x - 3 * mm),
                    page_h - margin_top - margin_bottom + 5 * mm,
                    6,
                    stroke=1,
                    fill=1,
                )
            else:
                c.setStrokeColor(ink)
                c.setLineWidth(1.4)
                c.roundRect(
                    margin_x - 3 * mm,
                    margin_bottom - 2 * mm,
                    page_w - 2 * (margin_x - 3 * mm),
                    page_h - margin_top - margin_bottom + 5 * mm,
                    6,
                    stroke=1,
                    fill=0,
                )
            c.setLineWidth(0.6)
            c.setStrokeColor(light)
            c.roundRect(
                margin_x,
                margin_bottom + 1 * mm,
                page_w - 2 * margin_x,
                page_h - margin_top - margin_bottom - 1 * mm,
                4,
                stroke=1,
                fill=0,
            )
            # 中式卷轴题名牌
            badge_w = 96 * mm * title_scale
            badge_h = 15 * mm * title_scale
            badge_x = (page_w - badge_w) / 2 + title_x * mm
            badge_y = page_h - margin_top - 17 * mm - title_y * mm
            c.setFillColor(colors.Color(1, 1, 1, alpha=0.85 if bg_file else 1.0))
            c.setStrokeColor(ink)
            c.setLineWidth(1.0 * title_scale)
            c.roundRect(badge_x, badge_y, badge_w, badge_h, 3 * title_scale, stroke=1, fill=1)
            c.setFillColor(ink)
            c.rect(badge_x + 3 * mm * title_scale, badge_y + 2 * mm * title_scale, 2.2 * mm * title_scale, badge_h - 4 * mm * title_scale, stroke=0, fill=1)
            c.rect(badge_x + badge_w - 5.2 * mm * title_scale, badge_y + 2 * mm * title_scale, 2.2 * mm * title_scale, badge_h - 4 * mm * title_scale, stroke=0, fill=1)

            c.setFillColor(primary_font_color)
            c.setFont(font, max(8, 16 * title_scale))
            c.drawCentredString(page_w / 2 + title_x * mm, badge_y + 4.5 * mm * title_scale, f"【  {poem_title or '古诗书法'}  】")

            if poem_author:
                c.setFont(font, max(6, 10 * title_scale))
                c.setFillColor(primary_font_color)
                c.drawCentredString(page_w / 2 + title_x * mm, badge_y - 4.8 * mm * title_scale, poem_author)

            # 底部姓名 (精准对齐到书画格两侧)
            c.setFillColor(primary_font_color)
            footer_font_size = max(6, 10 * footer_scale)
            c.setFont(font, footer_font_size)
            footer_pos_y = margin_bottom + 4 * mm - footer_y * mm
            cur_grid_w = copy_grid_w if layout_mode == "poem_copy" else grid_w
            foot_left = (page_w - cur_grid_w) / 2 + footer_x * mm
            foot_right = foot_left + cur_grid_w
            c.drawString(foot_left, footer_pos_y, "姓名：______________")
            if layout_mode == "poem_copy":
                c.drawCentredString((foot_left + foot_right) / 2, footer_pos_y, "日期：______________")
                c.drawRightString(foot_right, footer_pos_y, "得分：________")
            else:
                c.drawRightString(foot_right, footer_pos_y, "日期：______________")
        else:
            c.setFillColor(colors.Color(1, 1, 1, alpha=0.92 if bg_file else 1.0))
            c.setStrokeColor(colors.Color(0.85, 0.55, 0.55))
            c.setLineWidth(0.8)
            c.roundRect(
                margin_x - 3 * mm,
                margin_bottom - 2 * mm,
                page_w - 2 * (margin_x - 3 * mm),
                page_h - margin_top - margin_bottom + 5 * mm,
                4,
                stroke=1,
                fill=1,
            )
            c.setFillColor(primary_font_color)
            c.setFont(font, 16 * title_scale)
            c.drawCentredString(page_w / 2 + title_x * mm, page_h - margin_top - 12 - title_y * mm, page_title or title or "字帖练习")
            c.setFont(font, 9 * title_scale)
            c.setFillColor(primary_font_color)
            c.drawCentredString(
                page_w / 2 + title_x * mm,
                page_h - margin_top - 26 - title_y * mm,
                f"{skill_label}  ·  {grid_label}  ·  {style_label}  ·  共 {len(cells)} 格"
                + (f"  ·  {page_no}/{total_pages}" if total_pages > 1 else ""),
            )
            c.setFillColor(primary_font_color)
            c.setFont(font, 10 * footer_scale)
            y_info = page_h - margin_top - 42 - footer_y * mm
            c.drawString(margin_x + footer_x * mm, y_info, "姓名：______________")
            c.drawString(margin_x + 70 * mm + footer_x * mm, y_info, "日期：______________")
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
            if layout_mode == "poem_copy" and r >= 4:
                copy_r = r - 4
                copy_y_start = origin_y_top - (4 * cell + 3 * gap) - card_gap - (copy_grid_y - grid_y) * mm
                y = copy_y_start - (copy_r + 1) * copy_cell - copy_r * copy_gap
                cur_cell = copy_cell
                cur_gap = copy_gap
                cur_origin_x = copy_origin_x
                if r == 4:
                    # 绘制「【 自主抄写 】」标签
                    sec_y = origin_y_top - (4 * cell + 3 * gap) - card_gap / 2 - (copy_grid_y - grid_y) * mm / 2
                    sec_w = 48 * mm * copy_grid_scale
                    sec_h = 6.5 * mm * copy_grid_scale
                    c.setFillColor(colors.Color(1, 1, 1, alpha=0.88 if bg_file else 1.0))
                    c.setStrokeColor(light)
                    c.setLineWidth(0.8 * copy_grid_scale)
                    c.roundRect((page_w - sec_w) / 2 + copy_grid_x * mm, sec_y - sec_h / 2, sec_w, sec_h, 2 * copy_grid_scale, stroke=1, fill=1)
                    c.setFillColor(ink)
                    c.setFont(font, max(6, 9 * copy_grid_scale))
                    c.drawCentredString(page_w / 2 + copy_grid_x * mm, sec_y - 1.2 * mm * copy_grid_scale, "【  自 主 抄 写  】")
            else:
                y = origin_y_top - (r + 1) * cell - r * gap
                cur_cell = cell
                cur_gap = gap
                cur_origin_x = origin_x

            for col in range(cols):
                if idx >= len(cells):
                    break
                x = cur_origin_x + col * (cur_cell + cur_gap)
                cell_info = cells[idx]
                _draw_grid(c, x, y, cur_cell, grid_type, grid_color)
                ch = cell_info["ch"]
                st_mode = cell_info["style"]
                step_raw = cell_info.get("step_raw", "")

                # 字号比例限制：不超过 0.95，防止溢出田字格
                clamped_font_scale = max(0.5, min(0.95, float(font_size_scale if font_size_scale is not None else (meta_font_size_scale or 0.85))))

                if grid_type == "pinyin":
                    # 拼音四线三格占上部 28%，下部 72% 为田字格汉字区
                    tian_h = cur_cell * 0.72
                    char_size = tian_h
                    char_x = x + (cur_cell - char_size) / 2
                    char_y = y
                    # 汉字垂直居中中心为下部田字格中线
                    cy = y + tian_h / 2.0
                    cx = x + cur_cell / 2.0
                    effective_font_size = tian_h * clamped_font_scale
                    baseline_y = cy - (effective_font_size * 0.35)
                else:
                    char_size = cur_cell
                    char_x = x
                    char_y = y
                    cy = y + cur_cell / 2.0
                    cx = x + cur_cell / 2.0
                    effective_font_size = cur_cell * clamped_font_scale
                    baseline_y = cy - (effective_font_size * 0.35)

                if st_mode == "stroke" and ch:
                    ok = _draw_strokes(c, char_x, char_y, char_size, ch, cell_info.get("step"), scale=clamped_font_scale)
                    if not ok:
                        c.setFillColor(trace_font_color)
                        c.setFont(font, effective_font_size)
                        c.drawCentredString(cx, baseline_y, ch)
                        c.setFillColor(colors.Color(0.75, 0.4, 0.4))
                        c.setFont("Helvetica", max(6, char_size * 0.1))
                        c.drawCentredString(cx, char_y + 4, "no stroke")
                elif st_mode == "copy":
                    if step_raw == "ref" and ch:
                        # 范字：深色标准字
                        c.setFillColor(primary_font_color)
                        c.setFont(font, effective_font_size)
                        c.drawCentredString(cx, baseline_y, ch)
                    elif step_raw == "trace" and ch:
                        # 描红：浅灰字
                        c.setFillColor(trace_font_color)
                        c.setFont(font, effective_font_size)
                        c.drawCentredString(cx, baseline_y, ch)
                    # blank: 不绘制字
                elif st_mode == "trace" and ch and cell_info.get("trace"):
                    c.setFillColor(trace_font_color)
                    c.setFont(font, effective_font_size)
                    c.drawCentredString(cx, baseline_y, ch)
                # blank 模式不绘制字符

                idx += 1
        c.showPage()

    c.save()
    return buf.getvalue()


def is_zitie_set(skill_code: str | None, skill_label: str | None = None) -> bool:
    code = (skill_code or "").lower()
    label = skill_label or ""
    return code == "zitie" or "字帖" in label
