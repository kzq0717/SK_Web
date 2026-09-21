from __future__ import annotations

from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class User(Base):
    """用户主表 (支持手机、邮箱、微信等多渠道绑定与登录)"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    nickname: Mapped[str] = mapped_column(String(64), nullable=False, default="热心家长")
    avatar_url: Mapped[str] = mapped_column(String(512), default="")
    phone: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True, nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True, nullable=True)
    wechat_openid: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    role_tag: Mapped[str] = mapped_column(String(64), default="二年级家长")
    bio: Mapped[str] = mapped_column(String(256), default="陪伴孩子健康成长每一天 🌱")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuthVerificationCode(Base):
    """手机/邮箱动态验证码记录表"""

    __tablename__ = "auth_verification_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target: Mapped[str] = mapped_column(String(128), index=True, nullable=False)  # 手机号或邮箱
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    code_type: Mapped[str] = mapped_column(String(32), default="sms")  # 'sms' | 'email'
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WeChatScanSession(Base):
    """微信扫码会话记录"""

    __tablename__ = "wechat_scan_sessions"

    ticket: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending | scanned | confirmed | expired
    user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
