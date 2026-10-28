from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class EditionInfo(BaseModel):
    edition_id: str
    edition_label: str
    grade: Optional[int] = None
    term: Optional[str] = None
    unit: Optional[str] = None
    chapter: Optional[str] = None
    is_mapped: bool = False
    note: Optional[str] = None


class TopicSummary(BaseModel):
    id: str
    name: str
    subject: str
    stage: str  # p (primary), j (junior), h (high)
    grade: int
    semester: str
    chapter: str
    domain: str
    type: Optional[str] = None
    prerequisite_count: int = 0
    dependent_count: int = 0
    edition_info: Optional[EditionInfo] = None


class TopicEdgeInfo(BaseModel):
    topic: TopicSummary
    strength: str  # hard | soft
    reason: Optional[str] = None


class TopicDetail(BaseModel):
    id: str
    name: str
    subject: str
    stage: str
    grade: int
    semester: str
    chapter: str
    domain: str
    type: Optional[str] = None
    description: Optional[str] = None
    mastery_criteria: list[str] = Field(default_factory=list)
    diagnostic_question: Optional[dict[str, Any]] = None
    standards: list[dict[str, Any]] = Field(default_factory=list)
    root_reason: Optional[str] = None
    prerequisites: list[TopicEdgeInfo] = Field(default_factory=list)
    dependents: list[TopicEdgeInfo] = Field(default_factory=list)
    edition_info: EditionInfo


class GraphNode(BaseModel):
    id: str
    name: str
    subject: str
    stage: str
    grade: int
    semester: str
    domain: str
    chapter: str
    is_current: bool = False
    edition_chapter: Optional[str] = None


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    strength: str  # hard | soft
    reason: Optional[str] = None


class GraphResponse(BaseModel):
    center_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    total_nodes: int
    total_edges: int


class AIExpandRequest(BaseModel):
    topic_id: str
    edition: str = "renjiao_math"
    expand_type: str = Field(
        "intuitive_explain",
        description="拓展类型: intuitive_explain | prerequisite_analysis | exam_pitfalls | practice_generator | custom",
    )
    custom_prompt: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    temperature: float = 0.5


class AIExpandResponse(BaseModel):
    topic_id: str
    topic_name: str
    expand_type: str
    content: str
    model_used: str
    is_fallback: bool


class EditionMeta(BaseModel):
    id: str
    label: str
    status: str
    subject: str
    description: str


class MetaResponse(BaseModel):
    subjects: list[dict[str, str]]
    editions: list[EditionMeta]
    domains_by_subject: dict[str, list[str]]
    total_topics: int
    total_dependencies: int
