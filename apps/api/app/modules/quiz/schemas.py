from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class QuizGenerateRequest(BaseModel):
    subject: str = Field("math", description="科目 code")
    grade: str = Field("g2", description="年级 code，如 g2")
    skill_code: str = Field(..., description="题型 code")
    count: int = Field(30, ge=0, le=500)
    # 数学：1-4 栏；字帖：每行格数 4-12
    columns: int = Field(2, ge=1, le=12, description="数学为分栏数；字帖为每行格数")
    seed: Optional[int] = None
    title: Optional[str] = None
    # 字帖专用
    content: Optional[str] = Field(None, description="字帖练习文字")
    grid_type: Optional[str] = Field("tian", description="tian|mi|fang 田字格/米字格/方格")
    trace: Optional[bool] = Field(True, description="是否描红（浅灰范字）")
    font_path: Optional[str] = Field(None, description="本机字体路径或名称")
    style: Optional[str] = Field("trace", description="trace描红 | stroke笔画渐进")

    @field_validator("trace", mode="before")
    @classmethod
    def _coerce_trace(cls, v):
        if v is None:
            return True
        if isinstance(v, str):
            return v.strip().lower() in ("1", "true", "yes", "on")
        return bool(v)

    @field_validator("columns", mode="before")
    @classmethod
    def _coerce_columns(cls, v):
        try:
            n = int(v)
        except (TypeError, ValueError):
            return 2
        return max(1, min(12, n))

    @model_validator(mode="after")
    def _fix_count(self):
        # 字帖以 content 为准；count=0 时改为 1，避免 422
        if self.skill_code == "zitie":
            if self.count is None or self.count < 1:
                object.__setattr__(self, "count", 1)
        elif self.count is None or self.count < 1:
            object.__setattr__(self, "count", 30)
        return self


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
