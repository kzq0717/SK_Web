from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class QuizGenerateRequest(BaseModel):
    subject: str = Field("math", description="科目 code")
    grade: str = Field("g2", description="年级 code，如 g2")
    skill_code: str = Field(..., description="题型 code")
    count: int = Field(30, ge=1, le=200)
    columns: int = Field(2, ge=1, le=4, description="A4 分栏数（1-4）；字帖为每行格数")
    seed: Optional[int] = None
    title: Optional[str] = None
    # 字帖专用
    content: Optional[str] = Field(None, description="字帖练习文字")
    grid_type: Optional[str] = Field("tian", description="tian|mi|fang 田字格/米字格/方格")
    trace: bool = Field(True, description="是否描红（浅灰范字）")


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
