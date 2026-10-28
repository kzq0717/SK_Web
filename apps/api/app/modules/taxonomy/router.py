from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.modules.taxonomy.schemas import (
    GraphResponse,
    MetaResponse,
    TopicDetail,
    TopicSummary,
    AIExpandRequest,
    AIExpandResponse,
)
from app.modules.taxonomy.service import (
    get_meta,
    get_subgraph,
    get_topic_detail,
    list_topics,
    expand_knowledge_point,
)

router = APIRouter(prefix="/taxonomy", tags=["taxonomy"])


@router.get("/meta", response_model=MetaResponse)
def get_taxonomy_meta():
    """获取知识图谱与教材体系全局元数据（学科、教材版本、领域列表、统计数据）"""
    return get_meta()


@router.get("/topics", response_model=list[TopicSummary])
def get_topics(
    subject: str = Query("math", description="学科: math | english | physics | chinese"),
    stage: Optional[str] = Query(None, description="学段: p (小学) | j (初中) | h (高中) | all"),
    grade: Optional[int] = Query(None, description="年级 (1-14)"),
    domain: Optional[str] = Query(None, description="领域分类"),
    keyword: Optional[str] = Query(None, description="搜索关键词（名称/章节/编号）"),
    edition: str = Query("renjiao_math", description="教材版本 (如 renjiao_math, hujiao_math, sd54_math 等)"),
    limit: int = Query(1500, description="最大返回数量"),
):
    """根据学科、教材版本、年级与领域检索知识点列表"""
    return list_topics(
        subject=subject if isinstance(subject, str) else "math",
        stage=stage if isinstance(stage, str) or stage is None else None,
        grade=grade if isinstance(grade, int) or grade is None else None,
        domain=domain if isinstance(domain, str) or domain is None else None,
        keyword=keyword if isinstance(keyword, str) or keyword is None else None,
        edition=edition if isinstance(edition, str) else "renjiao_math",
        limit=limit if isinstance(limit, int) else 1500,
    )


@router.get("/topic/{topic_id}", response_model=TopicDetail)
def get_topic_by_id(
    topic_id: str,
    edition: str = Query("renjiao_math", description="教材版本"),
):
    """获取单知识点完整详情（含教材版本适配信息、先修后置图谱关联、掌握标准与课标对齐）"""
    detail = get_topic_detail(topic_id, edition=edition if isinstance(edition, str) else "renjiao_math")
    if not detail:
        raise HTTPException(status_code=404, detail=f"Knowledge topic '{topic_id}' not found")
    return detail


@router.get("/graph/{topic_id}", response_model=GraphResponse)
def get_topic_graph(
    topic_id: str,
    up_depth: int = Query(2, ge=0, le=99, description="向上回溯先修层级 (0-99层)"),
    down_depth: int = Query(1, ge=0, le=99, description="向下探索应用层级 (0-99层)"),
    edition: str = Query("renjiao_math", description="教材版本"),
):
    """获取以指定知识点为核心的局部知识图谱（返回 Cytoscape / 交互组件直接可用的节点与连线拓扑）"""
    return get_subgraph(
        topic_id=topic_id,
        up_depth=up_depth if isinstance(up_depth, int) else 2,
        down_depth=down_depth if isinstance(down_depth, int) else 1,
        edition=edition if isinstance(edition, str) else "renjiao_math",
    )


@router.post("/ai-expand", response_model=AIExpandResponse)
def ai_expand(req: AIExpandRequest):
    """借助大模型对指定知识图谱知识点进行深度拓展延伸（概念直观理解、前置断层诊断、考点避坑、变式出题与自由追问）"""
    try:
        return expand_knowledge_point(req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
