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


def gen_chinese_zitie(
    params: dict[str, Any],
    count: int,
    rng: random.Random,
) -> list[dict[str, str]]:
    """Split practice text into cells; optional stroke-progressive expansion."""
    from app.modules.quiz.stroke_data import stroke_count

    content = (params.get("content") or "").strip()
    chars: list[str] = []
    for ch in content:
        if ch.isspace():
            continue
        chars.append(ch)
    if not chars:
        raise ValueError("请输入要练习的汉字或词语")
    max_cells = int(params.get("max_cells") or 400)
    grid_type = (params.get("grid_type") or "tian").strip()
    trace = "1" if params.get("trace", True) else "0"
    font_path = (params.get("font_path") or "").strip()
    font_token = font_path.replace(";", "")
    # style: trace (描红) | stroke (按笔画逐步到完整字)
    style = (params.get("style") or "trace").strip()
    if style not in ("trace", "stroke"):
        style = "trace"

    items: list[dict[str, str]] = []
    for ch in chars:
        if len(items) >= max_cells:
            break
        base = f"grid={grid_type};trace={trace};style={style}"
        if font_token:
            base += f";font={font_token}"

        if style == "stroke":
            n = stroke_count(ch)
            if n <= 0:
                # no data → single full glyph cell
                items.append(
                    {
                        "prompt": ch,
                        "answer": ch,
                        "analysis": base + ";step=0",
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
        else:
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
