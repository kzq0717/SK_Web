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


class ProblemItem(BaseModel):
    id: str = Field(..., description="题目唯一标识或编号，如 '1', '2'")
    index: int = Field(1, description="题号序号")
    subject: str = Field("math", description="学科: math | chinese | english | physics | chemistry | general")
    question: str = Field(..., description="原题重述与题目文本")
    answer: str = Field(..., description="标准或权威解答/得数")
    steps: list[str] = Field(default_factory=list, description="详细分步推导过程")
    analysis: str = Field("", description="思路点拨与考点解析")
    key_points: list[str] = Field(default_factory=list, description="核心考点与易错防坑提醒")
    can_export_zitie: bool = Field(False, description="是否包含生字词，可生成字帖")
    can_export_math: bool = Field(False, description="是否包含算术题，可生成口算卷")
    export_payload: Optional[str] = Field(None, description="用于生成字帖的生字或生成口算卷的类别提示")


class HomeworkSolveRequest(BaseModel):
    images: list[str] = Field(default_factory=list, description="Base64 Data URI 图片列表 (如 'data:image/jpeg;base64,...')")
    text_prompt: Optional[str] = Field(None, description="补充文字说明或题目纯文本")
    style: str = Field("detailed_step", description="解题风格: quick_check (快速批改) | detailed_step (名师精讲) | heuristic (启发辅导) | custom")
    custom_prompt: Optional[str] = Field(None, description="用户自定义 Prompt (当 style=custom 时生效)")
    api_key: Optional[str] = Field(None, description="自定义 API Key")
    base_url: Optional[str] = Field(None, description="自定义 Base URL")
    model: Optional[str] = Field(None, description="自定义多模态视觉模型名称")
    temperature: float = Field(0.2, ge=0.0, le=2.0, description="采样温度，做题推理宜低温度")


class HomeworkSolveResponse(BaseModel):
    problems: list[ProblemItem] = Field(default_factory=list, description="解析出的结构化题目列表")
    total_count: int = Field(0, description="识别出的题目总数")
    summary: str = Field("", description="整卷总体概述或解题评价")
    is_fallback: bool = Field(False, description="是否由本地智能离线引擎生成")
    model_used: str = Field("local-smart-solver", description="使用的模型名称")


class ProblemRefineRequest(BaseModel):
    problem: ProblemItem = Field(..., description="当前题目完整信息")
    user_query: str = Field(..., description="用户的追问诉求，例如 '换一种方程解法' 或 '第2步没懂'")
    history: list[AIChatMessage] = Field(default_factory=list, description="针对该题的历史追问上下文")
    api_key: Optional[str] = Field(None)
    base_url: Optional[str] = Field(None)
    model: Optional[str] = Field(None)


class ProblemRefineResponse(BaseModel):
    reply: str = Field(..., description="AI 针对追问的详细解答")
    updated_steps: Optional[list[str]] = Field(None, description="如果用户要求重写解题步骤，则更新后的步骤")
    is_fallback: bool = Field(False)
    model_used: str = Field("local-smart-solver")

