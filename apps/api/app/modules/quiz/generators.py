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
        else:
            a = rng.randint(0, max_num)
            b = rng.randint(0, a)  # non-negative
            if no_carry and _has_borrow_sub(a, b):
                continue
            if require_carry and not _has_borrow_sub(a, b):
                continue
            ans = a - b
            prompt = f"{a} − {b} = ______"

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
    if sort_by_strokes and chars:
        chars = sorted(chars, key=lambda c: (stroke_count(c), c))

    max_cells = int(params.get("max_cells") or 400)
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

    for ch in chars:
        if len(items) >= max_cells:
            break

        if style == "stroke":
            n = stroke_count(ch)
            if n <= 0:
                # 无笔画数据时退化为单格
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
                    if len(items) >= max_cells:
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
            # 范字临摹：每字输出一组格子（首格深色范字，后续为描红+空格）
            copy_reps = max(2, min(int(params.get("copy_reps") or 5), 20))
            for r in range(copy_reps):
                if len(items) >= max_cells:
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
            # trace: 全格描红
            items.append(
                {
                    "prompt": ch,
                    "answer": ch,
                    "analysis": base,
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
