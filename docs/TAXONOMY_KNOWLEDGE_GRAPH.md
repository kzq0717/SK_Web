# 知识图谱与认知诊断体系技术文档（Taxonomy & Knowledge Graph）

本文档详细说明如何将开源项目 **[cn-math-taxonomy](https://github.com/xiaoyang111222/cn-math-taxonomy)** 完整集成进 SK Platform 平台，以及如何实现全站任意位置即插即用的知识图谱溯源、多教材版本映射和大模型（LLM）智能深度拓展延伸。

---

## 1. 架构总览

系统采用“数据底座统一 + 拓扑有向图引擎 + 多教材动态映射 + 大模型智能教研 + 前端多端触达”的分层架构：

```mermaid
flowchart TD
    subgraph Data ["1. 数据底座 (apps/api/app/modules/taxonomy/data)"]
        D1["2,325 个核心知识点 (topics.json)"]
        D2["3,604 条先修依赖边 (dependencies.json)"]
        D3["新课标内容条目 (cn-curriculum-standards.json)"]
        D4["教材版本对照表 (mappings/*.json)"]
    end

    subgraph Service ["2. 核心后端服务 (FastAPI /api/taxonomy)"]
        S1["拓扑遍历与子图提取 (BFS/DFS 向上/向下多层回溯)"]
        S2["多教材版本动态映射解析器 (Edition Resolver)"]
        S3["大模型深度拓展延伸引擎 (/ai-expand 结合 OpenAI / 本地引擎)"]
    end

    subgraph Client ["3. 前端交互与触达 (React 19 + Cytoscape + Dagre)"]
        C1["独立全景探索页 (/knowledge 三栏布局)"]
        C2["全局通用弹窗 (KnowledgeModal 任意页面一键呼出)"]
        C3["即插即用徽章 (KnowledgeBadge 题目/解题/解析无缝嵌入)"]
        C4["AI 拓展延伸面板 (概念精讲/断层诊断/避坑秘籍/变式出题)"]
    end

    Data --> Service
    Service --> Client
```

---

## 2. 数据体系与学科规模

平台完整内置并索引了 `cn-math-taxonomy` 的跨学科知识图谱数据：

| 学科 | ID 前缀 | 覆盖学段 | 知识点数量 | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| **数学** | `cnm_` | 小学（1-6年级）、初中（7-9年级）、高中必修与选必（10-14） | **839** | 覆盖数与代数、图形与几何、统计与概率、综合与实践全领域 |
| **语文** | `cnc_` | 小学统编版（1-6年级） | **493** | 拼音、识字写字、词句、阅读理解、古诗文积累等 |
| **英语** | `cne_` | 小学 PEP（3-6）、初中 Go for it（7-9）、高中必修与选必 | **724** | 语音、词汇、语法、日常表达、读写全维度 |
| **物理** | `cnp_` | 初中（八九年级）、高中（必修与选必） | **269** | 声、光、热、力、电、磁及物理实验 |
| **合计** | - | **小初高全学段** | **2,325** | **3,604 条先修依赖边** |

### 先修依赖边类型（Strength）
- **硬先修（`hard`）**：强依赖。不掌握前置节点，无法理解后续知识点（如：完全平方公式 $\to$ 配方法）。在图谱中渲染为**实线加粗箭头**。
- **软先修（`soft`）**：辅助依赖。对后续学习有类比、简化或背景支撑作用。在图谱中渲染为**虚线箭头**。

---

## 3. 多教材版本适配架构（Edition Mapping）

不同地区与学校使用的教材版本（如人教版、沪教版、苏教版、北师大版等）在章节编排顺序与年级分布上存在差异。平台实现了**动态教材适配器（Edition Resolver）**：

### 1. 基准版本与非人教映射
- **人教版（`renjiao_math`，默认基准）**：国家统编课标教材，所有知识点的主体 `grade`、`semester`、`chapter` 均为官方标准目录。
- **沪教版（`hujiao_math`）**：内置上海教育出版社对齐目录（如一年级上册“第3单元 10以内的数”）。
- **鲁教版 / 五四制（`sd54_math`）**：山东等地五四学制初中数学对照体系。
- **北师大版（`beishida_math`）**：北京师范大学出版社教材映射体系。
- **苏教版（`sujiao_math`）**：江苏教育出版社探究体系。

### 2. 映射逻辑与平滑降级
```python
# 核心解析逻辑伪代码
def resolve_edition_info(topic, edition_id):
    if edition_id == "renjiao_math":
        return EditionInfo(is_mapped=True, chapter=topic["chapter"], ...)
    
    mapping = mappings[edition_id].get(topic["id"])
    if mapping:
        return EditionInfo(is_mapped=True, chapter=f"{mapping.unit} {mapping.chapter}", ...)
    
    # 平滑降级回退为人教版参考，并带友好提示，节点绝不丢失
    return EditionInfo(
        is_mapped=False, 
        chapter=f"{topic['chapter']} (人教版参考)", 
        note="该知识点在此版本中的章节正在校对中，已平滑回退为人教版参考目录"
    )
```

---

## 4. 大模型（LLM）深度拓展延伸

当用户在图谱中选中任意知识点时，可一键触发基于大模型的深度教研辅导：

### 拓展任务分类（`expand_type`）
1. **🌟 概念直观精讲（`intuitive_explain`）**：
   - 概念解决的核心痛点。
   - 通俗生活比喻与物理/几何直观映射。
   - 新课标掌握标准解读。
2. **🧭 溯源诊断急救（`prerequisite_analysis`）**：
   - 提取上游所有前置知识（Prerequisites），定位学生卡壳根源。
   - 提取下游进阶知识（Downstream），指出当前知识点对高年级考试的关键支撑作用。
3. **⚠️ 常考避坑秘籍（`exam_pitfalls`）**：
   - 学生最容易丢分的 3 大高频陷阱（定义域约束、符号变换、分类讨论遗漏等）。
   - 考场审题三看与快速验算法。
4. **📝 变式练习出题（`practice_generator`）**：
   - 自动生成 3 道阶梯变式题（第一关：基础过关题；第二关：进阶提升题；第三关：综合冲刺题）。
   - 附带标准参考答案与分步推理过程。
5. **💬 自由向 AI 导师提问（`custom`）**：
   - 用户可针对该知识点输入任意个性化疑问进行多轮交互探讨。

### 运行机制与优雅兜底
- **在线大模型**：通过统一协议调用用户或系统配置的模型（DeepSeek、OpenAI、Ollama 等）。
- **本地智能教研引擎**：未配置 API Key 或无网络时，自动切换为高质量的本地教研引擎，实现秒级响应与确定性知识输出。

---

## 5. 前端全站即插即用集成方案

### 1. 全局上下文与弹窗
在应用顶层（[`App.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/App.tsx)）注入 `KnowledgeProvider` 与 `KnowledgeModal`：

```tsx
import { KnowledgeProvider, useKnowledgeGraph } from './context/KnowledgeContext'
import KnowledgeModal from './components/knowledge/KnowledgeModal'

// 在任意组件中调用
const { openKnowledge } = useKnowledgeGraph()
openKnowledge('cnm_221') // 传入知识点 ID，即可在任何页面呼出弹窗
```

### 2. 即插即用徽章组件（`KnowledgeBadge`）
```tsx
import KnowledgeBadge from '../components/knowledge/KnowledgeBadge'

<KnowledgeBadge topicId="cnm_221" topicName="配方法" stage="j" domain="数与代数" />
```

### 3. 跨业务模块联动
- **题目练习（[`QuizPage.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/pages/QuizPage.tsx)）**：在数学口算/应用题分类旁提供「🌐 知识图谱溯源」按钮，点击立即呈现对应知识点先修地基。
- **智能解题（[`SolverPage.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/pages/SolverPage.tsx)）**：在作业分步批改与考点精析下方，提供关联知识点溯源入口，方便家长和学生直观排查薄弱环节。
- **独立探索页（[`KnowledgePage.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/pages/KnowledgePage.tsx)）**：挂载于 `/knowledge`，提供三栏交互布局（左栏跨学科检索与教材切换、中栏 Cytoscape 可视化画布、右栏详情与大模型拓展延伸）。
  - **学科切换无缝重置**：切换数学、语文、英语、物理时，自动清空旧学科状态并重置图谱和教材版本。
  - **双向深层拓扑控制**：支持「⬆️ 向上追溯（前置地基）」与「⬇️ 向下延伸（后续进阶）」独立 0~5 层及全部层级自由调节，默认双向各回溯/延伸 1 层，轻量聚焦。
  - **节点右侧非遮挡 AI 标注框（[`NodeAICallout.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/components/knowledge/NodeAICallout.tsx)）**：左键单击任意节点时，在节点右侧弹出轻量标注卡片，绝不遮挡当前节点与背景拓扑；切换节点或点击画布空白处自动关闭；卡片内置概念比喻、断层诊断、考试避坑、出题测验与自由提问输入框。
  - **节点智能右键菜单（[`NodeContextMenu.tsx`](file:///d:/Project/Web/SK_Web/apps/web/src/components/knowledge/NodeContextMenu.tsx)）**：右键任意节点唤出快捷菜单，支持「🤖 AI 提问解答」、「⬆️ 向上追溯（默认1层）」、「⬇️ 向下追溯（默认1层）」、「🎯 设为图谱核心」与「📋 复制名称」，单手敏捷操作。

---

## 6. 后端 API 接口规范

| 接口 | 方法 | 参数 | 作用 |
| :--- | :--- | :--- | :--- |
| `/api/taxonomy/meta` | `GET` | 无 | 获取全局学科、教材版本列表、领域分类及规模统计 |
| `/api/taxonomy/topics` | `GET` | `subject`, `stage`, `grade`, `domain`, `keyword`, `edition`, `limit` | 检索知识点目录列表（包含当前教材映射后的章节名称） |
| `/api/taxonomy/topic/{id}` | `GET` | `edition` | 获取单知识点详情（含先修后置关联、课标出处、诊断例题、版本映射） |
| `/api/taxonomy/graph/{id}` | `GET` | `up_depth`, `down_depth`, `edition` | 提取以该知识点为核心的有向子图拓扑（返回节点和有向边数据） |
| `/api/taxonomy/ai-expand` | `POST` | `topic_id`, `edition`, `expand_type`, `custom_prompt`, `api_key`... | 借助大模型进行深度概念精讲、先修溯源、避坑点及变式出题 |

---

## 7. 部署与维护

1. **静态数据更新**：若要补充新版本教材映射（如冀教版、浙教版），只需在 [`apps/api/app/modules/taxonomy/data/mappings/`](file:///d:/Project/Web/SK_Web/apps/api/app/modules/taxonomy/data/mappings/) 目录下添加对应 JSON 文件，重启服务后即可自动热加载。
2. **打包与构建**：
   ```powershell
   # 前端构建验证
   cd apps/web
   npm run build
   ```
   构建产物已完整包含 Cytoscape 图形引擎与知识图谱页面。
