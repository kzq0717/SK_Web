"""
可扩展题目目录：科目 → 年级 → 题型模板。
后续语文/英语只需在此注册新 generator_key 与前端选项。
"""

from __future__ import annotations

from typing import Any

# 年级编码：1-6 小学，7-9 初中（预留）
GRADES = [
    {"code": "g1", "label": "一年级", "level": 1},
    {"code": "g2", "label": "二年级", "level": 2},
    {"code": "g3", "label": "三年级", "level": 3},
    {"code": "g4", "label": "四年级", "level": 4},
    {"code": "g5", "label": "五年级", "level": 5},
    {"code": "g6", "label": "六年级", "level": 6},
]

SUBJECTS = [
    {
        "code": "math",
        "label": "数学",
        "enabled": True,
        "icon": "∑",
    },
    {
        "code": "chinese",
        "label": "语文",
        "enabled": True,
        "icon": "文",
    },
    {
        "code": "english",
        "label": "英语",
        "enabled": False,
        "icon": "A",
    },
]

# skill 定义：generator_key 对应 generators 中的实现
MATH_SKILLS = [
    {
        "code": "add_sub_within_20",
        "label": "20以内加减法",
        "category": "基础口算",
        "grades": ["g1", "g2"],
        "generator_key": "math_add_sub",
        "params": {"max_num": 20, "ops": ["+", "-"], "result_max": 20},
        "default_count": 20,
    },
    {
        "code": "add_sub_within_100_no_carry",
        "label": "100以内加减（不进位/不退位）",
        "category": "基础口算",
        "grades": ["g1", "g2"],
        "generator_key": "math_add_sub",
        "params": {
            "max_num": 100,
            "ops": ["+", "-"],
            "result_max": 100,
            "no_carry": True,
        },
        "default_count": 30,
    },
    {
        "code": "add_sub_within_100_with_carry",
        "label": "100以内加减（进位/退位）",
        "category": "进退位运算",
        "grades": ["g2", "g3"],
        "generator_key": "math_add_sub",
        "params": {
            "max_num": 100,
            "ops": ["+", "-"],
            "result_max": 100,
            "require_carry": True,
        },
        "default_count": 30,
    },
    {
        "code": "add_sub_within_100",
        "label": "100以内加减法（综合）",
        "category": "进退位运算",
        "grades": ["g2", "g3"],
        "generator_key": "math_add_sub",
        "params": {"max_num": 100, "ops": ["+", "-"], "result_max": 100},
        "default_count": 30,
    },
    {
        "code": "mix_within_100",
        "label": "100以内加减混合",
        "category": "混合运算",
        "grades": ["g2", "g3"],
        "generator_key": "math_add_sub",
        "params": {"max_num": 100, "ops": ["+", "-"], "result_max": 100},
        "default_count": 40,
    },
    {
        "code": "mult_table_within_9",
        "label": "表内乘法（九九乘法表）",
        "category": "表内乘除",
        "grades": ["g2", "g3", "g4"],
        "generator_key": "math_add_sub",
        "params": {"ops": ["*"]},
        "default_count": 30,
    },
    {
        "code": "div_within_81",
        "label": "表内除法",
        "category": "表内乘除",
        "grades": ["g2", "g3", "g4"],
        "generator_key": "math_add_sub",
        "params": {"ops": ["/"]},
        "default_count": 30,
    },
    {
        "code": "mult_div_mix",
        "label": "乘除混合练习",
        "category": "表内乘除",
        "grades": ["g2", "g3", "g4"],
        "generator_key": "math_add_sub",
        "params": {"ops": ["*", "/"]},
        "default_count": 30,
    },
]

CHINESE_SKILLS = [
    {
        "code": "zitie",
        "label": "字帖（田字格描红）",
        "grades": ["g1", "g2", "g3", "g4", "g5", "g6"],
        "generator_key": "chinese_zitie",
        "params": {"grid_type": "tian"},
        "default_count": 1,
        "ui": "zitie",  # 前端特殊表单
    },
]

SKILLS_BY_SUBJECT: dict[str, list[dict[str, Any]]] = {
    "math": MATH_SKILLS,
    "chinese": CHINESE_SKILLS,
    "english": [],
}


def get_catalog() -> dict[str, Any]:
    return {
        "subjects": SUBJECTS,
        "grades": GRADES,
        "skills": SKILLS_BY_SUBJECT,
    }


def resolve_skill(subject: str, skill_code: str) -> dict[str, Any] | None:
    for s in SKILLS_BY_SUBJECT.get(subject, []):
        if s["code"] == skill_code:
            return s
    return None
