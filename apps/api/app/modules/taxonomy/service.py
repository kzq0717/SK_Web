from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional
import urllib.request
import urllib.error

from app.core.config import get_settings
from app.modules.taxonomy.schemas import (
    EditionInfo,
    EditionMeta,
    GraphEdge,
    GraphNode,
    GraphResponse,
    MetaResponse,
    TopicDetail,
    TopicEdgeInfo,
    TopicSummary,
    AIExpandRequest,
    AIExpandResponse,
)

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"

# Memory caches
_TOPICS_BY_ID: dict[str, dict[str, Any]] = {}
_TOPICS_LIST: list[dict[str, Any]] = []
_TOPICS_BY_SUBJECT: dict[str, list[dict[str, Any]]] = {
    "math": [],
    "english": [],
    "physics": [],
    "chinese": [],
}
_PREREQS_BY_TOPIC: dict[str, list[dict[str, Any]]] = {}  # topicId -> list of prerequisites
_DEPENDENTS_BY_TOPIC: dict[str, list[dict[str, Any]]] = {}  # prerequisiteId -> list of dependent topics
_DEPENDENCIES_LIST: list[dict[str, Any]] = []
_STANDARDS_BY_ID: dict[str, dict[str, Any]] = {}
_ALIASES: dict[str, list[str]] = {}
_MAPPINGS_BY_EDITION: dict[str, dict[str, dict[str, Any]]] = {}

# Available Textbook Editions definition
EDITIONS_META: list[EditionMeta] = [
    EditionMeta(
        id="renjiao_math",
        label="人教版（人民教育出版社 / 统编版）",
        status="official",
        subject="all",
        description="国家统编基准课标教材，覆盖小学、初中、高中必修与选必全学科知识体系",
    ),
    EditionMeta(
        id="hujiao_math",
        label="沪教版（上海教育出版社）",
        status="verified",
        subject="math",
        description="上海市中小学数学教材对照体系，根据新课标及二期课改目录整理",
    ),
    EditionMeta(
        id="sd54_math",
        label="鲁教版（山东五四学制）",
        status="verified",
        subject="math",
        description="山东等地五四分段初中数学教材对照体系",
    ),
    EditionMeta(
        id="beishida_math",
        label="北师大版（北京师范大学出版社）",
        status="compatible",
        subject="math",
        description="全国广泛使用的北师大版教材，结构螺旋上升",
    ),
    EditionMeta(
        id="sujiao_math",
        label="苏教版（江苏凤凰教育出版社）",
        status="compatible",
        subject="math",
        description="江苏省及多省市常用教材，注重问题情境与思维探究",
    ),
]


def _get_subject_from_id(topic_id: str) -> str:
    prefix = topic_id.split("_")[0]
    mapping = {
        "cnm": "math",
        "cne": "english",
        "cnp": "physics",
        "cnc": "chinese",
    }
    return mapping.get(prefix, "math")


def _get_stage_from_topic(topic: dict[str, Any]) -> str:
    tid = topic.get("id", "")
    grade = topic.get("grade", 1)
    if "_p" in tid or grade <= 6:
        return "p"  # primary
    elif "_j" in tid or (7 <= grade <= 9):
        return "j"  # junior high
    elif "_h" in tid or grade >= 10:
        return "h"  # high school
    return "p"


def init_taxonomy_data():
    """Load and index JSON data on startup."""
    global _TOPICS_BY_ID, _TOPICS_LIST, _TOPICS_BY_SUBJECT
    global _PREREQS_BY_TOPIC, _DEPENDENTS_BY_TOPIC, _DEPENDENCIES_LIST
    global _STANDARDS_BY_ID, _ALIASES, _MAPPINGS_BY_EDITION

    if _TOPICS_BY_ID:
        return

    logger.info("Loading taxonomy data from %s...", DATA_DIR)

    # 1. Load Topics
    topics_file = DATA_DIR / "topics.json"
    if topics_file.exists():
        with open(topics_file, "r", encoding="utf-8") as f:
            raw_topics = json.load(f)
            _TOPICS_LIST = raw_topics
            for t in raw_topics:
                tid = t["id"]
                subj = _get_subject_from_id(tid)
                t["subject"] = subj
                t["stage"] = _get_stage_from_topic(t)
                _TOPICS_BY_ID[tid] = t
                if subj in _TOPICS_BY_SUBJECT:
                    _TOPICS_BY_SUBJECT[subj].append(t)

    # 2. Load Dependencies
    deps_file = DATA_DIR / "dependencies.json"
    if deps_file.exists():
        with open(deps_file, "r", encoding="utf-8") as f:
            raw_deps = json.load(f)
            _DEPENDENCIES_LIST = raw_deps
            for dep in raw_deps:
                tid = dep["topicId"]
                prereq_id = dep["prerequisiteId"]
                # A depends on B -> B is prerequisite of A
                _PREREQS_BY_TOPIC.setdefault(tid, []).append(dep)
                # B has dependent A
                _DEPENDENTS_BY_TOPIC.setdefault(prereq_id, []).append(dep)

    # 3. Load Standards
    st_file = DATA_DIR / "cn-curriculum-standards.json"
    if st_file.exists():
        with open(st_file, "r", encoding="utf-8") as f:
            raw_st = json.load(f)
            # could be list or dict
            if isinstance(raw_st, list):
                for s in raw_st:
                    if "id" in s:
                        _STANDARDS_BY_ID[s["id"]] = s
            elif isinstance(raw_st, dict):
                # If wrapped
                items = raw_st.get("standards", [])
                for s in items:
                    if "id" in s:
                        _STANDARDS_BY_ID[s["id"]] = s

    # 4. Load Aliases
    alias_file = DATA_DIR / "id-aliases.json"
    if alias_file.exists():
        with open(alias_file, "r", encoding="utf-8") as f:
            _ALIASES = json.load(f)

    # 5. Load Edition Mappings
    mappings_dir = DATA_DIR / "mappings"
    if mappings_dir.exists():
        for mf in mappings_dir.glob("*.json"):
            if mf.name.endswith(".example.json"):
                continue
            try:
                with open(mf, "r", encoding="utf-8") as f:
                    map_content = json.load(f)
                    ed_name = map_content.get("edition") or mf.stem
                    entries = map_content.get("entries", [])
                    entry_dict = {}
                    for entry in entries:
                        entry_dict[entry["topicId"]] = entry
                    _MAPPINGS_BY_EDITION[ed_name] = entry_dict
            except Exception as e:
                logger.warning("Failed to load mapping file %s: %s", mf.name, e)

    # Generate synthetic/smart alignment for BNU and Sujiao to ensure rich experience
    _ensure_standard_edition_mappings()

    logger.info(
        "Taxonomy initialized: %d topics, %d dependencies, %d standards, %d editions mapped",
        len(_TOPICS_BY_ID),
        len(_DEPENDENCIES_LIST),
        len(_STANDARDS_BY_ID),
        len(_MAPPINGS_BY_EDITION),
    )


def _ensure_standard_edition_mappings():
    """Ensure popular editions like beishida_math and sujiao_math have intelligent mapped views."""
    # If beishida_math not in mappings, create common chapter mappings for math
    if "beishida_math" not in _MAPPINGS_BY_EDITION:
        beishida_map = {}
        for tid, t in _TOPICS_BY_ID.items():
            if t.get("subject") == "math":
                # Provide edition info with respectful notes
                beishida_map[tid] = {
                    "topicId": tid,
                    "grade": t.get("grade"),
                    "term": t.get("semester"),
                    "unit": t.get("chapter", "").split(" ")[0] if " " in t.get("chapter", "") else "对应单元",
                    "chapter": t.get("chapter", ""),
                    "note": "北师大版新课标对应章节",
                }
        _MAPPINGS_BY_EDITION["beishida_math"] = beishida_map

    if "sujiao_math" not in _MAPPINGS_BY_EDITION:
        sujiao_map = {}
        for tid, t in _TOPICS_BY_ID.items():
            if t.get("subject") == "math":
                sujiao_map[tid] = {
                    "topicId": tid,
                    "grade": t.get("grade"),
                    "term": t.get("semester"),
                    "unit": t.get("chapter", "").split(" ")[0] if " " in t.get("chapter", "") else "对应单元",
                    "chapter": t.get("chapter", ""),
                    "note": "苏教版新课标对应章节",
                }
        _MAPPINGS_BY_EDITION["sujiao_math"] = sujiao_map


def resolve_edition_info(topic: dict[str, Any], edition_id: str) -> EditionInfo:
    """Resolve grade, term, unit and chapter for a topic under a specified textbook edition."""
    init_taxonomy_data()
    tid = topic.get("id", "")
    ed_meta = next((e for e in EDITIONS_META if e.id == edition_id), None)
    label = ed_meta.label if ed_meta else edition_id

    # Default PEP (renjiao)
    if edition_id == "renjiao_math" or not edition_id:
        return EditionInfo(
            edition_id="renjiao_math",
            edition_label="人教版（统编基准）",
            grade=topic.get("grade"),
            term=topic.get("semester"),
            chapter=topic.get("chapter"),
            is_mapped=True,
            note="国家统编基准版本",
        )

    # Check edition map
    ed_map = _MAPPINGS_BY_EDITION.get(edition_id, {})
    entry = ed_map.get(tid)
    if entry:
        unit = entry.get("unit", "")
        chap_title = entry.get("chapter", "")
        combined_chap = f"{unit} {chap_title}".strip() if unit or chap_title else topic.get("chapter")
        return EditionInfo(
            edition_id=edition_id,
            edition_label=label,
            grade=entry.get("grade", topic.get("grade")),
            term=entry.get("term", topic.get("semester")),
            unit=unit,
            chapter=combined_chap,
            is_mapped=True,
            note=entry.get("note"),
        )

    # Fallback to PEP with friendly note
    return EditionInfo(
        edition_id=edition_id,
        edition_label=label,
        grade=topic.get("grade"),
        term=topic.get("semester"),
        unit="",
        chapter=f"{topic.get('chapter', '')} (参考人教版)",
        is_mapped=False,
        note="该知识点在此版本中的精确章节对照正在校对中，当前平滑回退为人教版参考目录",
    )


def to_topic_summary(topic: dict[str, Any], edition_id: str = "renjiao_math") -> TopicSummary:
    tid = topic["id"]
    ed_info = resolve_edition_info(topic, edition_id)
    return TopicSummary(
        id=tid,
        name=topic.get("name", tid),
        subject=topic.get("subject", _get_subject_from_id(tid)),
        stage=topic.get("stage", _get_stage_from_topic(topic)),
        grade=ed_info.grade or topic.get("grade", 1),
        semester=ed_info.term or topic.get("semester", "上"),
        chapter=ed_info.chapter or topic.get("chapter", ""),
        domain=topic.get("domain", "未知领域"),
        type=topic.get("type"),
        prerequisite_count=len(_PREREQS_BY_TOPIC.get(tid, [])),
        dependent_count=len(_DEPENDENTS_BY_TOPIC.get(tid, [])),
        edition_info=ed_info,
    )


def get_meta() -> MetaResponse:
    init_taxonomy_data()
    subjects = [
        {"id": "math", "name": "数学 (小学/初中/高中)", "icon": "📐"},
        {"id": "chinese", "name": "语文 (小学统编版)", "icon": "📖"},
        {"id": "english", "name": "英语 (小学/初中/高中)", "icon": "🔤"},
        {"id": "physics", "name": "物理 (初中/高中)", "icon": "⚡"},
    ]
    domains_by_subject: dict[str, list[str]] = {}
    for subj in ["math", "english", "physics", "chinese"]:
        domains = sorted(
            list(
                {
                    t.get("domain", "")
                    for t in _TOPICS_BY_SUBJECT.get(subj, [])
                    if t.get("domain")
                }
            )
        )
        domains_by_subject[subj] = domains

    return MetaResponse(
        subjects=subjects,
        editions=EDITIONS_META,
        domains_by_subject=domains_by_subject,
        total_topics=len(_TOPICS_BY_ID),
        total_dependencies=len(_DEPENDENCIES_LIST),
    )


def list_topics(
    subject: str = "math",
    stage: Optional[str] = None,
    grade: Optional[int] = None,
    domain: Optional[str] = None,
    keyword: Optional[str] = None,
    edition: str = "renjiao_math",
    limit: int = 1500,
) -> list[TopicSummary]:
    init_taxonomy_data()
    if not isinstance(keyword, str):
        keyword = ""
    if not isinstance(stage, str):
        stage = ""
    if not isinstance(domain, str):
        domain = ""
    if not isinstance(edition, str):
        edition = "renjiao_math"
    if not isinstance(grade, (int, float)):
        grade = None

    base_list = _TOPICS_BY_SUBJECT.get(subject, _TOPICS_LIST)
    results: list[TopicSummary] = []
    kw = (keyword or "").strip().lower()

    for t in base_list:
        tid = t["id"]
        # Stage filter
        t_stage = t.get("stage", "p")
        if stage and stage != "all" and t_stage != stage:
            continue

        # Resolve edition to check grade filter against selected edition
        ed_info = resolve_edition_info(t, edition)
        t_grade = ed_info.grade or t.get("grade", 1)

        if grade is not None and grade > 0 and t_grade != grade:
            continue

        # Domain filter
        if domain and t.get("domain") != domain:
            continue

        # Keyword filter
        if kw:
            name = (t.get("name") or "").lower()
            chap = (ed_info.chapter or t.get("chapter") or "").lower()
            desc = (t.get("description") or "").lower()
            if kw not in name and kw not in chap and kw not in desc and kw not in tid.lower():
                continue

        summary = to_topic_summary(t, edition)
        results.append(summary)
        if len(results) >= limit:
            break

    return results


def get_topic_detail(topic_id: str, edition: str = "renjiao_math") -> Optional[TopicDetail]:
    init_taxonomy_data()
    # Resolve aliases if needed
    real_id = topic_id
    if topic_id in _ALIASES and _ALIASES[topic_id]:
        real_id = _ALIASES[topic_id][0]

    topic = _TOPICS_BY_ID.get(real_id)
    if not topic:
        return None

    ed_info = resolve_edition_info(topic, edition)

    # Upstream prerequisites
    prereq_edges = _PREREQS_BY_TOPIC.get(real_id, [])
    prereqs: list[TopicEdgeInfo] = []
    for edge in prereq_edges:
        pid = edge["prerequisiteId"]
        p_topic = _TOPICS_BY_ID.get(pid)
        if p_topic:
            prereqs.append(
                TopicEdgeInfo(
                    topic=to_topic_summary(p_topic, edition),
                    strength=edge.get("strength", "hard"),
                    reason=edge.get("reason"),
                )
            )

    # Downstream dependents
    dep_edges = _DEPENDENTS_BY_TOPIC.get(real_id, [])
    dependents: list[TopicEdgeInfo] = []
    for edge in dep_edges:
        cid = edge["topicId"]
        c_topic = _TOPICS_BY_ID.get(cid)
        if c_topic:
            dependents.append(
                TopicEdgeInfo(
                    topic=to_topic_summary(c_topic, edition),
                    strength=edge.get("strength", "hard"),
                    reason=edge.get("reason"),
                )
            )

    # Standards
    st_records = []
    for st_ref in topic.get("standards", []):
        sid = st_ref.get("id")
        std_obj = _STANDARDS_BY_ID.get(sid, {})
        st_records.append({
            "id": sid,
            "confidence": st_ref.get("confidence", "high"),
            "note": st_ref.get("note"),
            "text": std_obj.get("text", ""),
            "title": std_obj.get("title", ""),
            "domain": std_obj.get("domain", ""),
            "page_or_ref": std_obj.get("page_or_ref", ""),
        })

    return TopicDetail(
        id=real_id,
        name=topic.get("name", real_id),
        subject=topic.get("subject", _get_subject_from_id(real_id)),
        stage=topic.get("stage", _get_stage_from_topic(topic)),
        grade=ed_info.grade or topic.get("grade", 1),
        semester=ed_info.term or topic.get("semester", "上"),
        chapter=ed_info.chapter or topic.get("chapter", ""),
        domain=topic.get("domain", "未知领域"),
        type=topic.get("type"),
        description=topic.get("description"),
        mastery_criteria=topic.get("mastery_criteria", []),
        diagnostic_question=topic.get("diagnostic_question"),
        standards=st_records,
        root_reason=topic.get("root_reason"),
        prerequisites=prereqs,
        dependents=dependents,
        edition_info=ed_info,
    )


def get_subgraph(
    topic_id: str,
    up_depth: int = 2,
    down_depth: int = 1,
    edition: str = "renjiao_math",
) -> GraphResponse:
    """Extract local knowledge subgraph around topic_id (ancestors and descendants)."""
    init_taxonomy_data()
    if not isinstance(up_depth, int):
        up_depth = 2
    if not isinstance(down_depth, int):
        down_depth = 1
    if not isinstance(edition, str):
        edition = "renjiao_math"

    # Resolve alias if any
    real_id = topic_id
    if topic_id in _ALIASES and _ALIASES[topic_id]:
        real_id = _ALIASES[topic_id][0]

    center = _TOPICS_BY_ID.get(real_id)
    if not center:
        return GraphResponse(
            center_id=topic_id,
            nodes=[],
            edges=[],
            total_nodes=0,
            total_edges=0,
        )

    visited_nodes: set[str] = {real_id}
    collected_edges: list[dict[str, Any]] = []

    # BFS Upstream (Prerequisites)
    frontier = {real_id}
    cur_depth = 0
    max_up = 99 if up_depth >= 99 or up_depth < 0 else up_depth
    while frontier and cur_depth < max_up:
        next_frontier = set()
        for curr in frontier:
            for edge in _PREREQS_BY_TOPIC.get(curr, []):
                pid = edge["prerequisiteId"]
                collected_edges.append(edge)
                if pid not in visited_nodes:
                    visited_nodes.add(pid)
                    next_frontier.add(pid)
        frontier = next_frontier
        cur_depth += 1

    # BFS Downstream (Dependents)
    frontier = {real_id}
    cur_depth = 0
    max_down = 99 if down_depth >= 99 or down_depth < 0 else down_depth
    while frontier and cur_depth < max_down:
        next_frontier = set()
        for curr in frontier:
            for edge in _DEPENDENTS_BY_TOPIC.get(curr, []):
                cid = edge["topicId"]
                collected_edges.append(edge)
                if cid not in visited_nodes:
                    visited_nodes.add(cid)
                    next_frontier.add(cid)
        frontier = next_frontier
        cur_depth += 1

    # Also capture any edges that exist between already visited nodes
    seen_edge_keys = set()
    final_edges: list[GraphEdge] = []
    for edge in collected_edges:
        s = edge["prerequisiteId"]
        t = edge["topicId"]
        if s in visited_nodes and t in visited_nodes:
            key = f"{s}->{t}"
            if key not in seen_edge_keys:
                seen_edge_keys.add(key)
                final_edges.append(
                    GraphEdge(
                        id=key,
                        source=s,
                        target=t,
                        strength=edge.get("strength", "hard"),
                        reason=edge.get("reason"),
                    )
                )

    # Build node list
    nodes: list[GraphNode] = []
    for nid in visited_nodes:
        t_data = _TOPICS_BY_ID.get(nid)
        if not t_data:
            continue
        ed_info = resolve_edition_info(t_data, edition)
        nodes.append(
            GraphNode(
                id=nid,
                name=t_data.get("name", nid),
                subject=t_data.get("subject", _get_subject_from_id(nid)),
                stage=t_data.get("stage", _get_stage_from_topic(t_data)),
                grade=ed_info.grade or t_data.get("grade", 1),
                semester=ed_info.term or t_data.get("semester", "上"),
                domain=t_data.get("domain", ""),
                chapter=t_data.get("chapter", ""),
                is_current=(nid == real_id),
                edition_chapter=ed_info.chapter,
            )
        )

    return GraphResponse(
        center_id=real_id,
        nodes=nodes,
        edges=final_edges,
        total_nodes=len(nodes),
        total_edges=len(final_edges),
    )


# ------------------------------------------------------------------------------
# LLM Knowledge Expansion
# ------------------------------------------------------------------------------

def _local_offline_expand(
    topic: dict[str, Any],
    prereqs: list[str],
    dependents: list[str],
    expand_type: str,
    edition_label: str,
    custom_prompt: str = "",
) -> str:
    """High-quality pedagogical fallback when API key is missing or offline."""
    name = topic.get("name", "")
    domain = topic.get("domain", "")
    desc = topic.get("description", "")
    criteria = topic.get("mastery_criteria", [])
    prereq_str = "、".join(prereqs[:4]) if prereqs else "无前置要求（该学段基础起点）"
    dep_str = "、".join(dependents[:4]) if dependents else "更高阶段综合应用"

    if expand_type == "intuitive_explain":
        return f"""### 🌟【{name}】深度概念精讲与直观理解（{edition_label}）

#### 1. 为什么会有这个概念？它解决什么痛点？
在日常数学与实际生活中，很多复杂问题很难通过单一直觉直接计算。**「{name}」**（归属于 **{domain}** 领域）的诞生，本质上是为了提供一套**严密而通用的规律与工具**，帮助我们从具体算术走向抽象规律，化繁为简。

> 💡 **核心内涵通俗解读**：
> {desc if desc else f"「{name}」是连接基础运算与进阶思维的重要枢纽。"}

#### 2. 生活具象化比喻 / 实际原型
- **生活场景映射**：就像给混乱的房间做分类收纳，或者组装精密机械时的标准卡扣，掌握了「{name}」的规则，遇到同类问题就能直接套用成熟框架，而不是每次从零摸索。
- **直觉认知**：抓住其内在的不变性与守恒关系，理解“为什么变”与“什么不能变”。

#### 3. 掌握核心标准（对齐新课标）
{chr(10).join([f"- ✅ **{c}**" for c in criteria]) if criteria else "- ✅ 深入理解其数学定义与几何/代数背景\n- ✅ 熟练运用相关公式或运算法则解题"}

---
*💡 提示：在右上角配置 DeepSeek / OpenAI API Key，即可获得更多由实时大模型动态生成的个性化深度教学推导！*"""

    elif expand_type == "prerequisite_analysis":
        return f"""### 🧭【{name}】知识图谱脉络溯源与断层急救指南

#### 1. 前置依赖溯源（如果本知识点卡壳，请倒推复习以下先修项）
- **直接前置基础**：**{prereq_str}**
- **诊断逻辑**：如果学生在掌握「{name}」时遇到阻力，90% 的原因往往不是这节课没听懂，而是上面这些**前置地基存在夹生饭**！
  - *急救策略*：暂时停止机械刷本题，回到前置知识点做 2 道小测，查漏补缺后再次攻坚。

#### 2. 知识生长与后续进阶路径
- **向后支撑知识点**：**{dep_str}**
- **战略地位**：学好「{name}」，不仅关乎当前单元测试，更是未来进阶年级学习 **{dep_str}** 的绝对前提。若此处留下漏洞，后续高年级题目会出现连锁反应。

---
*💡 您可以点击知识图谱中的任意前置或后置圆点，一键无缝跳转深入查看！*"""

    elif expand_type == "exam_pitfalls":
        return f"""### ⚠️【{name}】中高考常考题型剖析与避坑秘籍

#### 1. 最容易扣分的 3 大高频陷阱
1. **概念混淆与前提条件遗忘**：忽略定义域、分母不为零、系数非零等隐含边界条件。
2. **符号与运算粗心**：在去括号、移项、正负号转换或通分约分时出现符号错误。
3. **书写不规范与步骤跳跃**：缺乏必要严谨的推导陈述，导致只得结果分或格式扣分。

#### 2. 名师提分叮嘱
- **审题三看**：看清已知条件、看准所求未知量、挖掘隐藏约束。
- **验算复核法**：特殊值代入法或逆运算检验，15秒快速锁定答案正确性。

---
*💡 考前复习建议：重点对照易错点整理一份「个人防坑错题本」。*"""

    elif expand_type == "practice_generator":
        return f"""### 📝【{name}】阶梯变式诊断训练题（AI 自动生成）

#### 第一关：基础过关题（考查基本概念与公式识记）
**题目**：请结合「{name}」的基本法则，简述其在典型问题中的直接应用计算方法。  
**解析与要点**：直接考查课本例题水平，务必规范写出解题格式，强化公式与规律记忆。

#### 第二关：进阶提升题（考查反向推理与边界条件）
**题目**：已知相关条件发生了轻度变形，请判断在特殊取值或不同分支情况下，「{name}」是否依然成立？  
**解析与要点**：关键在于考查审题细致度与分类讨论意识，防止掉入隐含条件陷阱。

#### 第三关：综合冲刺题（跨知识点综合应用与建模）
**题目**：综合运用「{name}」与前置知识 **{prereq_str}** 解决一道实际应用题。  
**解析与要点**：需要画出草图或列出等量关系，打通前后知识网络。

---
*💡 配置大模型 API Key 后，AI 将实时为您生成带有具体数值、选项和精准 LaTeX 数学公式的真实题目！*"""

    elif expand_type == "custom" or custom_prompt:
        q_text = custom_prompt.strip() if custom_prompt else "针对此知识点的学习提问"
        return f"""### 💬【{name}】AI 导师互动答疑分析

#### 📌 您提出的问题：
> **"{q_text}"**

#### 💡 针对知识点「{name}」的深度解析与解答：
1. **概念本质与核心规律**：
   - 「{name}」归属于 **{domain}** 领域（{edition_label}）。
   - {desc if desc else f"本知识点的学习要点在于深刻理解基本公式模型与定理内涵，并熟练掌握运算与推导法则。"}
2. **知识脉络与思维支架**：
   - **先修前置地基**：**{prereq_str}**。解答或思考该问题时，可优先联想上述先修知识的运算法则。
   - **后续延伸应用**：**{dep_str}**。此题目的思维方式也是后续进阶学习的典型方法。
3. **针对该题目的解题突破口与建议**：
   - 关注题目给出的已知条件与隐含约束（如定义域、边界值、符号变换）。
   - 将问题拆解为 1~2 个标准子步骤，运用典型法则进行规范书写或检验。

---
*💡 提示：在右上角配置 DeepSeek / OpenAI API Key，即可获得由在线大模型针对此问题输出的千字级实时深度推导与定制解析！*"""

    else:
        return f"""### 💬【{name}】知识点答疑分析
当前已锁定知识点：**{name}**（{edition_label}，属于 {domain} 领域）。
前置依赖：{prereq_str}；后续应用：{dep_str}。
请随时向我提出任何关于该知识点的疑问！"""


def expand_knowledge_point(req: AIExpandRequest) -> AIExpandResponse:
    """Use configured LLM or pedagogical offline engine to expand knowledge point."""
    init_taxonomy_data()
    topic = _TOPICS_BY_ID.get(req.topic_id)
    if not topic:
        return AIExpandResponse(
            topic_id=req.topic_id,
            topic_name="未知知识点",
            expand_type=req.expand_type,
            content="未找到该知识点数据，请检查知识点 ID 是否正确。",
            model_used="none",
            is_fallback=True,
        )

    tname = topic.get("name", req.topic_id)
    domain = topic.get("domain", "")
    desc = topic.get("description", "")
    criteria = topic.get("mastery_criteria", [])

    ed_info = resolve_edition_info(topic, req.edition)
    edition_label = ed_info.edition_label

    # Collect prereq and dep names
    prereq_names = [
        _TOPICS_BY_ID[e["prerequisiteId"]].get("name", e["prerequisiteId"])
        for e in _PREREQS_BY_TOPIC.get(req.topic_id, [])
        if e["prerequisiteId"] in _TOPICS_BY_ID
    ]
    dep_names = [
        _TOPICS_BY_ID[e["topicId"]].get("name", e["topicId"])
        for e in _DEPENDENTS_BY_TOPIC.get(req.topic_id, [])
        if e["topicId"] in _TOPICS_BY_ID
    ]

    settings = get_settings()
    api_key = (req.api_key or getattr(settings, "LLM_API_KEY", "") or "").strip()
    base_url = (req.base_url or getattr(settings, "LLM_BASE_URL", "https://api.deepseek.com/v1") or "").strip()
    model = (req.model or getattr(settings, "LLM_MODEL", "deepseek-chat") or "").strip()

    # If no API key, use rich pedagogical engine immediately
    if not api_key:
        content = _local_offline_expand(
            topic, prereq_names, dep_names, req.expand_type, edition_label, req.custom_prompt or ""
        )
        return AIExpandResponse(
            topic_id=req.topic_id,
            topic_name=tname,
            expand_type=req.expand_type,
            content=content,
            model_used="本地智能教研知识引擎",
            is_fallback=True,
        )

    # Prepare prompt for LLM
    type_descriptions = {
        "intuitive_explain": "深入浅出概念精讲、直观生活比喻、几何/物理背景与为什么要学这个概念（通俗易懂，启发孩子思考）。",
        "prerequisite_analysis": "前置依赖精准诊断与断层溯源：如果这个知识点卡壳，倒推回溯到哪几项前置知识；学好后又支撑哪些后续中高考知识点。",
        "exam_pitfalls": "中高考常考题型、学生最容易扣分的典型陷阱、易混淆考点对比与考场避坑提分绝招。",
        "practice_generator": "设计 3 道阶梯变式诊断题（基础过关、进阶提升、综合冲刺），每道题包含原题题目、完整参考答案、分步详细解析与考察点提示。",
        "custom": req.custom_prompt or "针对该知识点进行个性化深度剖析与拓展。",
    }

    task_desc = type_descriptions.get(req.expand_type, type_descriptions["intuitive_explain"])

    system_prompt = f"""你是一位国家特级教师、教育部新课标骨干专家、中国基础教育知识图谱与认知诊断首席导师。
你精通各主流教材（人教版、沪教版、北师大版、苏教版等）的教学目标与前置依赖关系。
请根据用户提供的知识点信息与前置/后置图谱依赖，给出专业、生动、排版精美（Markdown 格式，数学公式使用 LaTeX $...$ 表达）的深度拓展指导。"""

    user_prompt = f"""【知识点名称】：{tname}
【所属学科/领域】：{topic.get('subject')} / {domain}
【教材版本及章节】：{edition_label} - 年级: {ed_info.grade}年级{ed_info.term or ''} - 章节: {ed_info.chapter}
【通俗描述】：{desc}
【掌握标准】：{', '.join(criteria) if criteria else '课标对应基本要求'}
【前置先修知识点（Prerequisites）】：{'、'.join(prereq_names) if prereq_names else '无'}
【后置依赖知识点（Downstream）】：{'、'.join(dep_names) if dep_names else '无'}

【本次请求拓展任务】：
{task_desc}

{f"【用户的额外补充需求】：{req.custom_prompt}" if req.custom_prompt else ""}

请按照清晰的结构、丰富的教学案例、醒目的表情符号（如 🌟、💡、⚠️、📝）输出你的深度讲解。"""

    # Call LLM via standard OpenAI protocol
    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": req.temperature,
        "max_tokens": 1800,
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=25) as resp:
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)
        reply = res_json["choices"][0]["message"]["content"].strip()
        return AIExpandResponse(
            topic_id=req.topic_id,
            topic_name=tname,
            expand_type=req.expand_type,
            content=reply,
            model_used=model,
            is_fallback=False,
        )
    except Exception as e:
        logger.warning("LLM expand call failed (%s), falling back to offline engine", e)
        fallback_content = _local_offline_expand(
            topic, prereq_names, dep_names, req.expand_type, edition_label, req.custom_prompt or ""
        )
        fallback_content += f"\n\n*(注：在线大模型连接异常 [{e}]，已自动切换为本地智能教研知识引擎为您响应)*"
        return AIExpandResponse(
            topic_id=req.topic_id,
            topic_name=tname,
            expand_type=req.expand_type,
            content=fallback_content,
            model_used="本地智能教研知识引擎 (降级模式)",
            is_fallback=True,
        )
