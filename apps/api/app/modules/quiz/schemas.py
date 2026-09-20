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
    grid_type: Optional[str] = Field("tian", description="tian|mi|hui|jiugong|fang|line|pinyin 田字格/米字格/回字格/九宫格/方格/横线格/拼音田字格")
    trace: Optional[bool] = Field(True, description="是否描红（浅灰范字）")
    font_path: Optional[str] = Field(None, description="本机字体路径或名称")
    style: Optional[str] = Field("trace", description="trace描红 | stroke笔顺分解 | copy范字临摹 | blank空白练字")
    dedup: Optional[bool] = Field(False, description="是否去除重复汉字")
    sort_by_strokes: Optional[bool] = Field(False, description="是否按笔画数由少到多排序")
    color: Optional[str] = Field("red", description="格线颜色: red|green|black|blue")
    copy_reps: Optional[int] = Field(5, description="范字临摹模式下每字练习格数")
    ignore_punctuation: Optional[bool] = Field(True, description="是否自动过滤标点符号（不生成标点格）")
    font_color: Optional[str] = Field("#18181a", description="字体颜色 HEX")
    font_size_scale: Optional[float] = Field(0.85, ge=0.5, le=0.95, description="字号大小比例 (0.5 ~ 0.95，限定在田字格内)")
    publisher: Optional[str] = Field("pep", description="教材出版社: pep|bnu|sujiao|jiajiao")
    semester: Optional[str] = Field("term2", description="学期: term1|term2")
    poem_title: Optional[str] = Field(None, description="诗词标题（如《悯农》）")
    poem_author: Optional[str] = Field(None, description="朝代与作者（如 [唐] 李绅）")
    layout_mode: Optional[str] = Field("normal", description="排版模式: normal|poem_5|poem_7|poem_copy")
    layout_format: Optional[str] = Field("free", description="排版格式: free(自由连续) | dual_char(双字临摹·第1/6列示范) | single_char(单字整行) | word_group(词语临摹)")
    fill_page: Optional[str] = Field("none", description="A4整页填满: none(不填满) | repeat(循环练习铺满整页) | blank(空白格补齐整页)")
    bg_style: Optional[str] = Field("none", description="背景风格: none|spring_willow|green_mountain|ink_paper")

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
