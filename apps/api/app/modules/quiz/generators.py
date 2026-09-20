"""
题目生成器注册表。数学先落地；语文/英语后续在此增加函数并注册。
"""

from __future__ import annotations

import random
from typing import Any, Callable

GeneratorFn = Callable[[dict[str, Any], int, random.Random], list[dict[str, str]]]


def _has_carry_add(a: int, b: int) -> bool:
    while a or b:
        if (a % 10) + (b % 10) >= 10:
            return True
        a //= 10
        b //= 10
    return False


def _has_borrow_sub(a: int, b: int) -> bool:
    """a - b, whether any digit needs borrow."""
    while a or b:
        da, db = a % 10, b % 10
        if da < db:
            return True
        a //= 10
        b //= 10
    return False


def gen_math_add_sub(
    params: dict[str, Any],
    count: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    max_num = int(params.get("max_num", 100))
    ops = list(params.get("ops") or ["+", "-"])
    result_max = int(params.get("result_max", max_num))
    no_carry = bool(params.get("no_carry", False))
    require_carry = bool(params.get("require_carry", False))

    items: list[dict[str, str]] = []
    seen: set[str] = set()
    attempts = 0
    max_attempts = count * 40

    while len(items) < count and attempts < max_attempts:
        attempts += 1
        op = rng.choice(ops)
        if op == "+":
            a = rng.randint(0, max_num)
            b = rng.randint(0, max_num)
            if a + b > result_max:
                continue
            if no_carry and _has_carry_add(a, b):
                continue
            if require_carry and not _has_carry_add(a, b):
                continue
            ans = a + b
            prompt = f"{a} + {b} = ______"
        elif op == "-":
            a = rng.randint(0, max_num)
            b = rng.randint(0, a)  # non-negative
            if no_carry and _has_borrow_sub(a, b):
                continue
            if require_carry and not _has_borrow_sub(a, b):
                continue
            ans = a - b
            prompt = f"{a} − {b} = ______"
        elif op in ("*", "×"):
            a = rng.randint(1, 9)
            b = rng.randint(1, 9)
            ans = a * b
            prompt = f"{a} × {b} = ______"
        elif op in ("/", "÷"):
            b = rng.randint(1, 9)
            ans = rng.randint(1, 9)
            a = ans * b
            prompt = f"{a} ÷ {b} = ______"
        else:
            continue

        key = prompt
        if key in seen:
            continue
        seen.add(key)
        items.append(
            {
                "prompt": prompt,
                "answer": str(ans),
                "analysis": f"{prompt.replace('______', str(ans))}",
                "difficulty": "normal",
            }
        )

    return items


PUNCTUATION_CHARS = set(
    "，。！？；：“”‘’（）《》〈〉【】『』「」〔〕、—…～·.,!?:;\"'()[]{}<>-~/·#￥%&*+=|\\`^$@\u3000\ufeff"
)


def _get_a4_page_capacity(cols: int, layout_mode: str = "normal") -> int:
    if layout_mode == "poem_5":
        return 5 * 4  # 20
    if layout_mode == "poem_7":
        return 7 * 4  # 28
    if layout_mode == "poem_copy":
        return 5 * 8  # 40
    capacity_map = {
        4: 4 * 6,    # 24
        5: 5 * 7,    # 35
        6: 6 * 8,    # 48
        7: 7 * 10,   # 70
        8: 8 * 11,   # 88
        9: 9 * 12,   # 108
        10: 10 * 14, # 140
        11: 11 * 14, # 154
        12: 12 * 16, # 192
    }
    return capacity_map.get(cols, cols * 12)


def gen_chinese_zitie(
    params: dict[str, Any],
    count: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    """Split practice text into cells with styles, stroke breakdown, deduplication and sorting."""
    from app.modules.quiz.stroke_data import stroke_count

    content = (params.get("content") or "").strip()
    ignore_punctuation = bool(params.get("ignore_punctuation", True))

    raw_chars: list[str] = []
    for ch in content:
        if ch.isspace():
            continue
        if ignore_punctuation and ch in PUNCTUATION_CHARS:
            continue
        raw_chars.append(ch)

    if not raw_chars and (params.get("style") != "blank"):
        raise ValueError("请输入要练习的汉字或词语")

    dedup = bool(params.get("dedup", False))
    if dedup:
        seen = set()
        chars: list[str] = []
        for ch in raw_chars:
            if ch not in seen:
                seen.add(ch)
                chars.append(ch)
    else:
        chars = raw_chars

    sort_by_strokes = bool(params.get("sort_by_strokes", False))
    if sort_by_strokes:
        chars.sort(key=lambda c: (stroke_count(c), c))

    max_cells = 400
    grid_type = (params.get("grid_type") or "tian").strip()
    valid_grids = ("tian", "mi", "hui", "jiugong", "fang", "line", "pinyin")
    if grid_type not in valid_grids:
        grid_type = "tian"

    trace = "1" if params.get("trace", True) else "0"
    font_path = (params.get("font_path") or "").strip()
    font_token = font_path.replace(";", "")
    color = (params.get("color") or "red").strip()
    valid_colors = ("red", "green", "black", "blue")
    if color not in valid_colors:
        color = "red"

    # style: trace (全格描红) | stroke (笔顺分解) | copy (范字临摹) | blank (空白练字)
    style = (params.get("style") or "trace").strip()
    if style not in ("trace", "stroke", "copy", "blank"):
        style = "trace"

    poem_title = (params.get("poem_title") or "").strip().replace(";", "")
    poem_author = (params.get("poem_author") or "").strip().replace(";", "")
    layout_mode = (params.get("layout_mode") or "normal").strip()
    bg_style = (params.get("bg_style") or "none").strip()
    layout_format = (params.get("layout_format") or "free").strip()
    fill_page = (params.get("fill_page") or "none").strip()
    columns = max(4, min(int(params.get("columns") or 10), 12))

    items: list[dict[str, str]] = []
    base = f"grid={grid_type};trace={trace};style={style};color={color}"
    if font_token:
        base += f";font={font_token}"
    if poem_title:
        base += f";poem_title={poem_title}"
    if poem_author:
        base += f";poem_author={poem_author}"
    if layout_mode and layout_mode != "normal":
        base += f";layout_mode={layout_mode}"
    if layout_format and layout_format != "free":
        base += f";layout_format={layout_format}"
    if fill_page and fill_page != "none":
        base += f";fill_page={fill_page}"
    if bg_style and bg_style != "none":
        base += f";bg_style={bg_style}"
    font_color = (params.get("font_color") or "").strip().replace(";", "")
    font_size_scale = params.get("font_size_scale")
    if font_color:
        base += f";font_color={font_color}"
    if font_size_scale is not None:
        try:
            scale_val = max(0.5, min(0.95, float(font_size_scale)))
            base += f";font_size_scale={scale_val}"
        except (ValueError, TypeError):
            pass

    if layout_mode == "poem_copy":
        # 古诗抄写上下对照模式：上区范字，下区对应空白抄写格
        for ch in chars:
            if len(items) >= max_cells:
                break
            items.append(
                {
                    "prompt": ch,
                    "answer": ch,
                    "analysis": f"{base};section=ref;step=ref",
                    "difficulty": "normal",
                }
            )
        for ch in chars:
            if len(items) >= max_cells:
                break
            items.append(
                {
                    "prompt": "",
                    "answer": ch,
                    "analysis": f"{base};section=copy;step=blank",
                    "difficulty": "normal",
                }
            )
        return items

    if style == "blank":
        blank_count = max(1, min(count or 20, max_cells))
        if fill_page in ("repeat", "blank"):
            blank_count = max(blank_count, _get_a4_page_capacity(columns, layout_mode))
        for _ in range(blank_count):
            items.append(
                {
                    "prompt": "",
                    "answer": "",
                    "analysis": f"{base};step=blank",
                    "difficulty": "normal",
                }
            )
        return items

    # 双字临摹模式：每行两字，例如 10 列时，第 1、6 列为范字，后 4 格为临摹格
    if layout_format == "dual_char":
        sub_cols = max(2, columns // 2)
        char_list = list(chars)
        target_cells = max_cells
        if fill_page == "repeat":
            target_cells = max(_get_a4_page_capacity(columns, layout_mode), len(char_list) * sub_cols)
            target_cells = min(target_cells, max_cells)

        char_idx = 0
        while len(items) < target_cells and char_idx < len(char_list):
            ch = char_list[char_idx]
            for r in range(sub_cols):
                if len(items) >= target_cells:
                    break
                if r == 0:
                    step_type = "ref"
                    prompt_val = ch
                elif style == "copy" and r > 2:
                    step_type = "blank"
                    prompt_val = ""
                else:
                    step_type = "trace"
                    prompt_val = ch
                items.append(
                    {
                        "prompt": prompt_val,
                        "answer": ch,
                        "analysis": f"{base};step={step_type};sub_pos={r+1};sub_total={sub_cols}",
                        "difficulty": "normal",
                    }
                )
            char_idx += 1
            if fill_page == "repeat" and char_idx >= len(char_list) and len(items) < target_cells:
                char_idx = 0  # 循环取字填满页面

        if fill_page == "blank":
            target_cap = _get_a4_page_capacity(columns, layout_mode)
            while len(items) < target_cap and len(items) < max_cells:
                items.append(
                    {
                        "prompt": "",
                        "answer": "",
                        "analysis": f"{base};step=blank",
                        "difficulty": "normal",
                    }
                )
        return items

    # 单字整行模式：整行练习 1 个字，首格为范字，其余为临摹/描红格
    if layout_format == "single_char":
        char_list = list(chars)
        target_cells = max_cells
        if fill_page == "repeat":
            target_cells = max(_get_a4_page_capacity(columns, layout_mode), len(char_list) * columns)
            target_cells = min(target_cells, max_cells)

        char_idx = 0
        while len(items) < target_cells and char_idx < len(char_list):
            ch = char_list[char_idx]
            for r in range(columns):
                if len(items) >= target_cells:
                    break
                if r == 0:
                    step_type = "ref"
                    prompt_val = ch
                elif style == "copy" and r > (columns // 2):
                    step_type = "blank"
                    prompt_val = ""
                else:
                    step_type = "trace"
                    prompt_val = ch
                items.append(
                    {
                        "prompt": prompt_val,
                        "answer": ch,
                        "analysis": f"{base};step={step_type};line_pos={r+1};line_total={columns}",
                        "difficulty": "normal",
                    }
                )
            char_idx += 1
            if fill_page == "repeat" and char_idx >= len(char_list) and len(items) < target_cells:
                char_idx = 0

        if fill_page == "blank":
            target_cap = _get_a4_page_capacity(columns, layout_mode)
            while len(items) < target_cap and len(items) < max_cells:
                items.append(
                    {
                        "prompt": "",
                        "answer": "",
                        "analysis": f"{base};step=blank",
                        "difficulty": "normal",
                    }
                )
        return items

    # 自由连续模式 (free)
    char_list = list(chars)
    target_cells = max_cells
    if fill_page == "repeat":
        target_cells = max(_get_a4_page_capacity(columns, layout_mode), len(char_list))
        target_cells = min(target_cells, max_cells)

    char_idx = 0
    while len(items) < target_cells and char_idx < len(char_list):
        ch = char_list[char_idx]
        if style == "stroke":
            n = stroke_count(ch)
            if n <= 0:
                items.append(
                    {
                        "prompt": ch,
                        "answer": ch,
                        "analysis": f"{base};step=0;total=0",
                        "difficulty": "normal",
                    }
                )
            else:
                for step in range(1, n + 1):
                    if len(items) >= target_cells:
                        break
                    items.append(
                        {
                            "prompt": ch,
                            "answer": ch,
                            "analysis": f"{base};step={step};total={n}",
                            "difficulty": "normal",
                        }
                    )
        elif style == "copy":
            copy_reps = max(2, min(int(params.get("copy_reps") or 5), 20))
            for r in range(copy_reps):
                if len(items) >= target_cells:
                    break
                if r == 0:
                    step_type = "ref"
                    prompt_val = ch
                elif r <= 2:
                    step_type = "trace"
                    prompt_val = ch
                else:
                    step_type = "blank"
                    prompt_val = ""
                items.append(
                    {
                        "prompt": prompt_val,
                        "answer": ch,
                        "analysis": f"{base};step={step_type};rep={r+1};total={copy_reps}",
                        "difficulty": "normal",
                    }
                )
        else:
            items.append(
                {
                    "prompt": ch,
                    "answer": ch,
                    "analysis": base,
                    "difficulty": "normal",
                }
            )

        char_idx += 1
        if fill_page == "repeat" and char_idx >= len(char_list) and len(items) < target_cells:
            char_idx = 0

    if fill_page == "blank":
        target_cap = _get_a4_page_capacity(columns, layout_mode)
        while len(items) < target_cap and len(items) < max_cells:
            items.append(
                {
                    "prompt": "",
                    "answer": "",
                    "analysis": f"{base};step=blank",
                    "difficulty": "normal",
                }
            )

    return items


GENERATORS: dict[str, GeneratorFn] = {
    "math_add_sub": gen_math_add_sub,
    "chinese_zitie": gen_chinese_zitie,
}



def generate_items(
    generator_key: str,
    params: dict[str, Any],
    count: int,
    seed: int | None = None,
) -> list[dict[str, str]]:
    fn = GENERATORS.get(generator_key)
    if not fn:
        raise ValueError(f"未知生成器: {generator_key}")
    count = max(1, min(int(count), 200))
    rng = random.Random(seed)
    return fn(params or {}, count, rng)
