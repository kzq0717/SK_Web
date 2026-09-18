from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class QuizSet(Base):
    """一次生成的练习卷（题目集）。"""

    __tablename__ = "quiz_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    set_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    subject: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    grade: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    skill_code: Mapped[str] = mapped_column(String(64), nullable=False)
    skill_label: Mapped[str] = mapped_column(String(128), nullable=False)

    title: Mapped[str] = mapped_column(String(256), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0)
    seed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 打印相关
    columns: Mapped[int] = mapped_column(Integer, default=2)  # A4 分栏
    show_blank_line: Mapped[bool] = mapped_column(Boolean, default=True)
    # True=显示题号；False=不显示序号（默认不需要序号）
    show_seq: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QuizItem(Base):
    """单道题目 + 答案（写入数据库便于复查与再打印）。"""

    __tablename__ = "quiz_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    set_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    seq: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based order
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(String(256), nullable=False)
    analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    difficulty: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
