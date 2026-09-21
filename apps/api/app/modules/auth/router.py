from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.schemas import (
    AuthResponse,
    LoginCodeRequest,
    LoginPasswordRequest,
    RegisterRequest,
    SendCodeRequest,
    SendCodeResponse,
    UserOut,
    WeChatCheckResponse,
    WeChatQRCodeResponse,
    QuickDemoRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def get_token_user_id(authorization: str | None = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="请先登录后再进行此操作")
    token = authorization.split(" ", 1)[1]
    user_id = service.decode_access_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="登录凭证已失效，请重新登录")
    return user_id


@router.post("/send-code", response_model=SendCodeResponse)
def send_code(body: SendCodeRequest, db: Session = Depends(get_db)):
    """发送手机/邮箱动态验证码"""
    return service.send_verification_code(db, body.target, body.code_type)


@router.post("/login-code", response_model=AuthResponse)
def login_code(body: LoginCodeRequest, db: Session = Depends(get_db)):
    """手机号/邮箱动态验证码登录 (新用户自动建号)"""
    try:
        return service.login_or_register_by_code(db, body.target, body.code, body.code_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/login-password", response_model=AuthResponse)
def login_password(body: LoginPasswordRequest, db: Session = Depends(get_db)):
    """账号/手机/邮箱 + 密码登录"""
    try:
        return service.login_by_password(db, body.account, body.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/register", response_model=AuthResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    """新用户注册"""
    try:
        return service.register_account(
            db,
            body.account,
            body.password,
            body.nickname,
            body.role_tag,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/wechat-qrcode", response_model=WeChatQRCodeResponse)
def wechat_qrcode(db: Session = Depends(get_db)):
    """获取微信扫码授权凭证与二维码数据"""
    return service.create_wechat_qrcode(db)


@router.get("/wechat-check", response_model=WeChatCheckResponse)
def wechat_check(ticket: str, db: Session = Depends(get_db)):
    """轮询微信扫码状态"""
    return service.check_wechat_scan(db, ticket)


@router.post("/wechat-mock-confirm")
def wechat_mock_confirm(ticket: str, nickname: str = "微信扫码家长", db: Session = Depends(get_db)):
    """开发测试与演示用途：一键模拟微信扫码成功"""
    ok = service.mock_wechat_scan_confirm(db, ticket, nickname)
    if not ok:
        raise HTTPException(status_code=400, detail="会话已过期或无效")
    return {"success": True, "message": "已模拟微信扫码授权成功"}


@router.post("/quick-demo", response_model=AuthResponse)
def quick_demo(body: QuickDemoRequest, db: Session = Depends(get_db)):
    """一键以示例家长身份快捷登录"""
    return service.quick_demo_login(db, body.demo_role or "二年级家长")


@router.get("/me", response_model=UserOut)
def me(authorization: str | None = Header(None), db: Session = Depends(get_db)):
    """获取当前登录用户信息"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录")
    token = authorization.split(" ", 1)[1]
    u = service.get_current_user(db, token)
    if not u:
        raise HTTPException(status_code=401, detail="登录已过期")
    return u
