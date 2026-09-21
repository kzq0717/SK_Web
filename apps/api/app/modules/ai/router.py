from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.modules.ai.schemas import (
    AIChatRequest,
    AIChatResponse,
    AITestConnectionRequest,
    AITestConnectionResponse,
    HomeworkSolveRequest,
    HomeworkSolveResponse,
    ProblemRefineRequest,
    ProblemRefineResponse,
)
from app.modules.ai.service import (
    chat_with_llm,
    test_connection,
    solve_homework,
    refine_problem,
)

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


@router.post("/solve-homework", response_model=HomeworkSolveResponse)
def solve(body: HomeworkSolveRequest):
    """多模态视觉切题与作业分步解答接口"""
    try:
        return solve_homework(body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/refine-problem", response_model=ProblemRefineResponse)
def refine(body: ProblemRefineRequest):
    """针对单道题目的智能追问与交互改进接口"""
    try:
        return refine_problem(body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

