from __future__ import annotations

import base64
import hashlib
import hmac
import json
import random
import secrets
import time
import uuid
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.auth.models import User, AuthVerificationCode, WeChatScanSession
from app.modules.auth.schemas import (
    UserOut,
    AuthResponse,
    SendCodeResponse,
    WeChatQRCodeResponse,
    WeChatCheckResponse,
)

AUTH_SECRET = "sk_platform_auth_jwt_secret_key_2026"


# ---------------------------------------------------------------------------
# 密码加盐与验证
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    salt = "sk_salt_9981"
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def verify_password(password: str, hashed: str) -> bool:
    return hmac.compare_digest(hash_password(password), hashed)


# ---------------------------------------------------------------------------
# 简单安全的 JWT Token 编解码 (HMAC-SHA256，无外部依赖)
# ---------------------------------------------------------------------------
def create_access_token(user_id: str, expires_delta_days: int = 7) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    exp = int(time.time()) + expires_delta_days * 86400
    payload = {"sub": user_id, "exp": exp, "iat": int(time.time())}

    def b64url(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")

    header_b64 = b64url(json.dumps(header).encode("utf-8"))
    payload_b64 = b64url(json.dumps(payload).encode("utf-8"))
    sig_raw = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(AUTH_SECRET.encode("utf-8"), sig_raw, hashlib.sha256).digest()
    sig_b64 = b64url(signature)

    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode_access_token(token: str) -> Optional[str]:
    parts = token.strip().split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts

    def b64decode(s: str) -> bytes:
        rem = len(s) % 4
        if rem > 0:
            s += "=" * (4 - rem)
        return base64.urlsafe_b64decode(s.encode("utf-8"))

    try:
        sig_raw = f"{header_b64}.{payload_b64}".encode("utf-8")
        expected_sig = hmac.new(AUTH_SECRET.encode("utf-8"), sig_raw, hashlib.sha256).digest()
        provided_sig = b64decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        payload_json = json.loads(b64decode(payload_b64).decode("utf-8"))
        if payload_json.get("exp", 0) < time.time():
            return None
        return payload_json.get("sub")
    except Exception:
        return None


def to_user_out(u: User) -> UserOut:
    return UserOut(
        user_id=u.user_id,
        username=u.username,
        nickname=u.nickname,
        avatar_url=u.avatar_url or "https://api.dicebear.com/7.x/bottts/svg?seed=" + u.user_id,
        phone=u.phone,
        email=u.email,
        role_tag=u.role_tag,
        bio=u.bio,
        created_at=u.created_at,
    )


# ---------------------------------------------------------------------------
# 验证码业务
# ---------------------------------------------------------------------------
def send_verification_code(db: Session, target: str, code_type: str = "sms") -> SendCodeResponse:
    target = target.strip()
    code = f"{random.randint(100000, 999999)}"
    expires_at = datetime.utcnow() + timedelta(minutes=5)

    record = AuthVerificationCode(
        target=target,
        code=code,
        code_type=code_type,
        expires_at=expires_at,
        used=False,
    )
    db.add(record)
    db.commit()

    type_name = "短信" if code_type == "sms" else "邮箱"
    # 在控制台打印，方便开发即测即通
    print(f"[{type_name}验证码] 接收对象: {target} | 验证码: {code} (5分钟有效)")

    return SendCodeResponse(
        success=True,
        message=f"{type_name}验证码已发送，5分钟内有效",
        demo_code=code,
    )


def verify_code(db: Session, target: str, code: str) -> bool:
    target = target.strip()
    code = code.strip()
    stmt = (
        select(AuthVerificationCode)
        .where(
            AuthVerificationCode.target == target,
            AuthVerificationCode.code == code,
            AuthVerificationCode.used == False,
            AuthVerificationCode.expires_at > datetime.utcnow(),
        )
        .order_by(AuthVerificationCode.id.desc())
    )
    record = db.execute(stmt).scalars().first()
    if record:
        record.used = True
        db.commit()
        return True
    return False


# ---------------------------------------------------------------------------
# 登录 / 注册业务
# ---------------------------------------------------------------------------
def login_or_register_by_code(db: Session, target: str, code: str, code_type: str) -> AuthResponse:
    if not verify_code(db, target, code):
        raise ValueError("验证码错误或已过期，请重新获取")

    is_email = "@" in target
    stmt = select(User).where(User.email == target if is_email else User.phone == target)
    user = db.execute(stmt).scalars().first()

    if not user:
        # 自动注册新用户
        user_id = "USR" + uuid.uuid4().hex[:12].upper()
        default_nick = f"家长_{target[-4:]}" if len(target) >= 4 else "伴学家长"
        avatar = f"https://api.dicebear.com/7.x/adventurer/svg?seed={user_id}"
        user = User(
            user_id=user_id,
            nickname=default_nick,
            avatar_url=avatar,
            phone=target if not is_email else None,
            email=target if is_email else None,
            role_tag="二年级家长",
            bio="陪伴孩子共同进步，记录成长足迹 🌱",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_access_token(user.user_id)
    return AuthResponse(token=token, user=to_user_out(user))


def login_by_password(db: Session, account: str, password: str) -> AuthResponse:
    account = account.strip()
    stmt = select(User).where(
        or_(User.username == account, User.phone == account, User.email == account)
    )
    user = db.execute(stmt).scalars().first()

    if not user or not user.password_hash or not verify_password(password, user.password_hash):
        raise ValueError("账号或密码不正确，请核对后重试")

    token = create_access_token(user.user_id)
    return AuthResponse(token=token, user=to_user_out(user))


def register_account(db: Session, account: str, password: str, nickname: str | None, role_tag: str | None) -> AuthResponse:
    account = account.strip()
    if len(password) < 6:
        raise ValueError("密码长度至少为 6 位")

    is_email = "@" in account
    stmt = select(User).where(
        or_(User.username == account, User.phone == account, User.email == account)
    )
    if db.execute(stmt).scalars().first():
        raise ValueError("该手机号/邮箱或账号已被注册，请直接登录")

    user_id = "USR" + uuid.uuid4().hex[:12].upper()
    user = User(
        user_id=user_id,
        username=account if not is_email and not account.isdigit() else None,
        phone=account if account.isdigit() else None,
        email=account if is_email else None,
        password_hash=hash_password(password),
        nickname=nickname or f"伴学家长_{account[-4:]}",
        avatar_url=f"https://api.dicebear.com/7.x/adventurer/svg?seed={user_id}",
        role_tag=role_tag or "二年级家长",
        bio="陪伴孩子自驱学习每一天 🌱",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.user_id)
    return AuthResponse(token=token, user=to_user_out(user))


# ---------------------------------------------------------------------------
# 微信扫码业务 (WeChat QR Code)
# ---------------------------------------------------------------------------
def create_wechat_qrcode(db: Session) -> WeChatQRCodeResponse:
    ticket = "WX_" + uuid.uuid4().hex[:16]
    expires_at = datetime.utcnow() + timedelta(minutes=3)

    session = WeChatScanSession(
        ticket=ticket,
        status="pending",
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()

    return WeChatQRCodeResponse(
        ticket=ticket,
        qrcode_data=f"https://open.weixin.qq.com/connect/oauth2/authorize?appid=wx_demo_sk&ticket={ticket}",
        expires_in=180,
    )


def check_wechat_scan(db: Session, ticket: str) -> WeChatCheckResponse:
    session = db.get(WeChatScanSession, ticket)
    if not session:
        return WeChatCheckResponse(status="expired")
    if session.expires_at < datetime.utcnow():
        return WeChatCheckResponse(status="expired")

    if session.status == "confirmed" and session.user_id:
        stmt = select(User).where(User.user_id == session.user_id)
        u = db.execute(stmt).scalars().first()
        if u:
            token = create_access_token(u.user_id)
            return WeChatCheckResponse(
                status="confirmed",
                token=token,
                user=to_user_out(u),
            )

    return WeChatCheckResponse(status=session.status)


def mock_wechat_scan_confirm(db: Session, ticket: str, nickname: str = "微信家长用户") -> bool:
    """开发测试与演示环境：一键模拟微信扫码成功"""
    session = db.get(WeChatScanSession, ticket)
    if not session or session.expires_at < datetime.utcnow():
        return False

    # 查找或创建一个模拟微信用户
    openid = "wx_oid_" + ticket[-8:]
    stmt = select(User).where(User.wechat_openid == openid)
    user = db.execute(stmt).scalars().first()
    if not user:
        user_id = "USR" + uuid.uuid4().hex[:12].upper()
        user = User(
            user_id=user_id,
            nickname=nickname,
            wechat_openid=openid,
            avatar_url=f"https://api.dicebear.com/7.x/bottts/svg?seed={openid}",
            role_tag="一年级家长",
            bio="微信扫码授权用户 · 快乐伴学 🌱",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    session.status = "confirmed"
    session.user_id = user.user_id
    db.commit()
    return True


# ---------------------------------------------------------------------------
# 一键体验 / 获取当前用户信息
# ---------------------------------------------------------------------------
def quick_demo_login(db: Session, role_tag: str = "二年级家长") -> AuthResponse:
    """一键以示例家长身份登录"""
    demo_phone = "13800008888" if "二" in role_tag else "13900009999"
    stmt = select(User).where(User.phone == demo_phone)
    user = db.execute(stmt).scalars().first()

    if not user:
        user_id = "USR_DEMO_" + ("G2" if "二" in role_tag else "G1")
        nick = "辰辰妈妈" if "二" in role_tag else "浩浩爸爸"
        user = User(
            user_id=user_id,
            nickname=nick,
            phone=demo_phone,
            role_tag=role_tag,
            avatar_url=f"https://api.dicebear.com/7.x/adventurer/svg?seed={user_id}",
            bio="专注激发孩子内驱力，陪伴孩子快乐学习成长 🌱",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_access_token(user.user_id)
    return AuthResponse(token=token, user=to_user_out(user))


def get_current_user(db: Session, token: str) -> Optional[UserOut]:
    user_id = decode_access_token(token)
    if not user_id:
        return None
    stmt = select(User).where(User.user_id == user_id)
    user = db.execute(stmt).scalars().first()
    return to_user_out(user) if user else None
