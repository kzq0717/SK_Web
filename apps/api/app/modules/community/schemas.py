from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CategoryOut(BaseModel):
    code: str
    name: str
    icon: str
    description: str
    posts_count: int = 0


class AuthorInfo(BaseModel):
    user_id: str
    nickname: str
    avatar_url: str
    role_tag: str


class CommentOut(BaseModel):
    comment_id: str
    post_id: str
    content: str
    likes_count: int
    created_at: datetime
    author: AuthorInfo


class CommentCreate(BaseModel):
    content: str = Field(..., min_length=2, max_length=1000, description="评论内容")


class PostOut(BaseModel):
    post_id: str
    category_code: str
    category_name: str
    title: str
    content: str
    summary: str
    tags: list[str]
    linked_quiz_id: Optional[str] = None
    linked_quiz_title: Optional[str] = None
    likes_count: int
    comments_count: int
    views_count: int
    is_pinned: bool
    is_essence: bool
    created_at: datetime
    author: AuthorInfo
    is_liked_by_me: bool = False


class PostCreate(BaseModel):
    category_code: str = Field(..., description="分类板块代码")
    title: str = Field(..., min_length=4, max_length=120, description="帖子标题")
    content: str = Field(..., min_length=10, description="正文内容")
    tags: Optional[list[str]] = Field(default_factory=list, description="标签列表")
    linked_quiz_id: Optional[str] = Field(None, description="附带分享的字帖或题目集ID")
    linked_quiz_title: Optional[str] = Field(None, description="附带分享的字帖或题目集名称")


class PostListResponse(BaseModel):
    total: int
    items: list[PostOut]
