from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.router import get_token_user_id
from app.modules.auth import service as auth_service
from app.modules.community import service
from app.modules.community.schemas import (
    CategoryOut,
    CommentCreate,
    CommentOut,
    PostCreate,
    PostListResponse,
    PostOut,
)

router = APIRouter(prefix="/community", tags=["community"])


def get_optional_user_id(authorization: str | None = Header(None)) -> Optional[str]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1]
    return auth_service.decode_access_token(token)


@router.get("/categories", response_model=list[CategoryOut])
def get_categories(db: Session = Depends(get_db)):
    """获取家长社区板块分类及帖子统计"""
    return service.get_categories(db)


@router.get("/posts", response_model=PostListResponse)
def list_posts(
    category: Optional[str] = Query(None, description="分类代码，如 motivation/experience"),
    sort: str = Query("latest", description="排序: latest | hot | essence"),
    q: Optional[str] = Query(None, description="搜索关键词"),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Session = Depends(get_db),
):
    """获取社区帖子列表"""
    return service.list_posts(
        db,
        category_code=category,
        sort_by=sort,
        search=q,
        current_user_id=user_id,
        limit=limit,
        offset=offset,
    )


@router.get("/posts/{post_id}", response_model=PostOut)
def get_post(
    post_id: str,
    user_id: Optional[str] = Depends(get_optional_user_id),
    db: Session = Depends(get_db),
):
    """获取帖子详情"""
    p = service.get_post_detail(db, post_id, user_id)
    if not p:
        raise HTTPException(status_code=404, detail="帖子不存在")
    return p


@router.post("/posts", response_model=PostOut)
def create_post(
    body: PostCreate,
    user_id: str = Depends(get_token_user_id),
    db: Session = Depends(get_db),
):
    """发布新讨论或心得分享 (需登录)"""
    try:
        return service.create_post(db, user_id, body)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/posts/{post_id}/comments", response_model=list[CommentOut])
def get_comments(post_id: str, db: Session = Depends(get_db)):
    """获取帖子评论列表"""
    return service.list_comments(db, post_id)


@router.post("/posts/{post_id}/comments", response_model=CommentOut)
def add_comment(
    post_id: str,
    body: CommentCreate,
    user_id: str = Depends(get_token_user_id),
    db: Session = Depends(get_db),
):
    """发表评论 (需登录)"""
    try:
        return service.create_comment(db, user_id, post_id, body.content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/posts/{post_id}/like")
def toggle_like(
    post_id: str,
    user_id: str = Depends(get_token_user_id),
    db: Session = Depends(get_db),
):
    """点赞 / 取消点赞帖子 (需登录)"""
    try:
        liked = service.toggle_like(db, user_id, post_id)
        return {"success": True, "liked": liked}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
