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
    """Split practice text into single characters for calligraphy sheet."""
    content = (params.get("content") or "").strip()
    # keep CJK + common punctuation; drop whitespace/newlines for grid cells
    chars: list[str] = []
    for ch in content:
        if ch.isspace():
            continue
        chars.append(ch)
    if not chars:
        raise ValueError("请输入要练习的汉字或词语")
    # optional max cells
    max_cells = int(params.get("max_cells") or 200)
    chars = chars[:max_cells]
    grid_type = (params.get("grid_type") or "tian").strip()
    trace = "1" if params.get("trace", True) else "0"
    font_path = (params.get("font_path") or "").strip()
    # analysis keeps path for PDF re-export (escape semicolons)
    font_token = font_path.replace(";", "")
    items = []
    for ch in chars:
        meta = f"grid={grid_type};trace={trace}"
        if font_token:
            meta += f";font={font_token}"
        items.append(
            {
                "prompt": ch,
                "answer": ch,
                "analysis": meta,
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
