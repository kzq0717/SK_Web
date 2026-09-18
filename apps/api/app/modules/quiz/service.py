from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.modules.quiz.catalog import resolve_skill, GRADES
from app.modules.quiz.generators import generate_items
from app.modules.quiz.models import QuizItem, QuizSet


def _new_set_id() -> str:
    return "QZ" + uuid.uuid4().hex[:16].upper()


def _grade_label(code: str) -> str:
    for g in GRADES:
        if g["code"] == code:
            return g["label"]
    return code


def create_quiz_set(
    db: Session,
    *,
    subject: str,
    grade: str,
    skill_code: str,
    count: int,
    columns: int = 2,
    seed: Optional[int] = None,
    title: Optional[str] = None,
    content: Optional[str] = None,
    grid_type: Optional[str] = "tian",
    trace: bool = True,
    font_path: Optional[str] = None,
    style: Optional[str] = "trace",
) -> QuizSet:
    skill = resolve_skill(subject, skill_code)
    if not skill:
        raise ValueError(f"不支持的题型: {subject}/{skill_code}")
    if grade not in skill.get("grades", []):
        raise ValueError(f"题型「{skill['label']}」不适用于该年级")

    params = dict(skill.get("params") or {})
    if skill["generator_key"] == "chinese_zitie":
        params["content"] = content or ""
        params["grid_type"] = (grid_type or "tian").strip()
        params["trace"] = bool(trace)
        params["font_path"] = font_path or ""
        params["style"] = (style or "trace").strip()
        # count ignored; driven by content length
        count = max(1, len([c for c in (content or "") if not c.isspace()]) or 1)

    items_data = generate_items(
        skill["generator_key"],
        params,
        count,
        seed=seed,
    )
    set_id = _new_set_id()
    if skill["generator_key"] == "chinese_zitie":
        final_title = title or f"{_grade_label(grade)} · 字帖练习"
    else:
        final_title = title or f"{_grade_label(grade)} · {skill['label']}练习"

    qset = QuizSet(
        set_id=set_id,
        subject=subject,
        grade=grade,
        skill_code=skill_code,
        skill_label=skill["label"],
        title=final_title,
        count=len(items_data),
        seed=seed,
        columns=columns,
        created_at=datetime.utcnow(),
    )
    db.add(qset)

    for i, it in enumerate(items_data, start=1):
        db.add(
            QuizItem(
                set_id=set_id,
                seq=i,
                prompt=it["prompt"],
                answer=it["answer"],
                analysis=it.get("analysis"),
                difficulty=it.get("difficulty"),
            )
        )
    db.commit()
    db.refresh(qset)
    return qset


def get_set(db: Session, set_id: str) -> Optional[QuizSet]:
    return db.query(QuizSet).filter(QuizSet.set_id == set_id).first()


def list_items(db: Session, set_id: str) -> list[QuizItem]:
    return (
        db.query(QuizItem)
        .filter(QuizItem.set_id == set_id)
        .order_by(QuizItem.seq.asc())
        .all()
    )


def list_sets(db: Session, limit: int = 30) -> list[QuizSet]:
    return (
        db.query(QuizSet)
        .order_by(QuizSet.created_at.desc())
        .limit(limit)
        .all()
    )
