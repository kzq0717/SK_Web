from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.modules.ai.schemas import (
    AIChatRequest,
    AIChatResponse,
    AITestConnectionRequest,
    AITestConnectionResponse,
)
from app.modules.ai.service import chat_with_llm, test_connection

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/chat", response_model=AIChatResponse)
def chat(body: AIChatRequest):
    """全站通用 AI 智能助手多轮问答接口"""
    try:
        return chat_with_llm(body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/test-connection", response_model=AITestConnectionResponse)
def ping(body: AITestConnectionRequest):
    """测试指定大模型 API Key / Base URL / 模型的连通性与响应延迟"""
    return test_connection(body)
