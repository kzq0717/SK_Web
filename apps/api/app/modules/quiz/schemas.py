from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class QuizGenerateRequest(BaseModel):
    subject: str = Field("math", description="科目 code")
    grade: str = Field("g2", description="年级 code，如 g2")
    skill_code: str = Field(..., description="题型 code")
    count: int = Field(30, ge=1, le=200)
    columns: int = Field(2, ge=1, le=3, description="A4 分栏数")
    # 默认不显示序号（对应前端「不需要序号」默认勾选）
    show_seq: bool = Field(False, description="是否显示题号")
    seed: Optional[int] = None
    title: Optional[str] = None


class QuizItemOut(BaseModel):
    seq: int
    prompt: str
    answer: str
    analysis: Optional[str] = None


class QuizSetOut(BaseModel):
    set_id: str
    subject: str
    grade: str
    skill_code: str
    skill_label: str
    title: str
    count: int
    columns: int
    show_seq: bool = False
    created_at: datetime
    items: list[QuizItemOut] = []


class QuizSetListItem(BaseModel):
    set_id: str
    subject: str
    grade: str
    skill_label: str
    title: str
    count: int
    created_at: datetime
