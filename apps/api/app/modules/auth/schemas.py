from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class UserOut(BaseModel):
    user_id: str
    username: Optional[str] = None
    nickname: str
    avatar_url: str
    phone: Optional[str] = None
    email: Optional[str] = None
    role_tag: str
    bio: str
    created_at: datetime


class AuthResponse(BaseModel):
    token: str = Field(..., description="鉴权 Token (Bearer JWT)")
    user: UserOut


class SendCodeRequest(BaseModel):
    target: str = Field(..., description="手机号或邮箱地址")
    code_type: str = Field("sms", description="'sms' 或 'email'")


class SendCodeResponse(BaseModel):
    success: bool
    message: str
    demo_code: Optional[str] = Field(None, description="开发测试环境返回的验证码，便于免真实短信即测即通")


class LoginCodeRequest(BaseModel):
    target: str = Field(..., description="手机号或邮箱")
    code: str = Field(..., description="6位数字验证码")
    code_type: str = Field("sms", description="'sms' 或 'email'")


class LoginPasswordRequest(BaseModel):
    account: str = Field(..., description="手机号 / 邮箱 / 用户名")
    password: str = Field(..., description="登录密码")


class RegisterRequest(BaseModel):
    account: str = Field(..., description="手机号或邮箱")
    password: str = Field(..., description="设置密码 (至少6位)")
    nickname: Optional[str] = Field(None, description="家长昵称")
    role_tag: Optional[str] = Field("二年级家长", description="年级身份标签")


class WeChatQRCodeResponse(BaseModel):
    ticket: str = Field(..., description="用于轮询状态的凭据")
    qrcode_data: str = Field(..., description="二维码内容或模拟数据")
    expires_in: int = Field(180, description="有效秒数")


class WeChatCheckResponse(BaseModel):
    status: str = Field(..., description="'pending' | 'scanned' | 'confirmed' | 'expired'")
    token: Optional[str] = None
    user: Optional[UserOut] = None


class QuickDemoRequest(BaseModel):
    demo_role: Optional[str] = Field("二年级家长", description="快捷体验角色")
