from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class AIChatMessage(BaseModel):
    role: str = Field(..., description="角色: user | assistant | system")
    content: str = Field(..., description="消息文本内容")


class SuggestedAction(BaseModel):
    type: str = Field(..., description="动作类型: fill_zitie | fill_math | copy | custom")
    label: str = Field(..., description="按钮文字，如: 一键填入字帖")
    payload: str = Field(..., description="执行动作附带的数据")


class AIChatRequest(BaseModel):
    messages: list[AIChatMessage] = Field(..., description="多轮对话历史消息列表")
    page_context: Optional[str] = Field(None, description="当前页面上下文: quiz | translate | convert | general")
    api_key: Optional[str] = Field(None, description="前端自定义 API Key（可选）")
    base_url: Optional[str] = Field(None, description="前端自定义 Base URL（可选）")
    model: Optional[str] = Field(None, description="前端自定义模型名称（可选）")
    temperature: float = Field(0.7, ge=0.0, le=2.0, description="采样温度")


class AIChatResponse(BaseModel):
    content: str = Field(..., description="AI 回复的文本内容")
    suggested_actions: list[SuggestedAction] = Field(default_factory=list, description="可供一键应用的快捷操作列表")
    is_fallback: bool = Field(False, description="是否由本地智能离线引擎生成")
    model_used: str = Field("local-smart-engine", description="实际使用的模型名称")


class AITestConnectionRequest(BaseModel):
    api_key: str = Field(..., description="API Key")
    base_url: str = Field(..., description="Base URL (例如 https://api.deepseek.com/v1)")
    model: str = Field(..., description="模型名称 (例如 deepseek-chat)")


class AITestConnectionResponse(BaseModel):
    success: bool = Field(..., description="连接是否成功")
    latency_ms: int = Field(0, description="响应耗时 (毫秒)")
    message: str = Field(..., description="详细状态说明")
    model: str = Field(..., description="响应模型名称")
