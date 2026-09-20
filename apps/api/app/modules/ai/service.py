"""
全站通用 AI 智能助手服务
提供：
1. 兼容 OpenAI 协议的标准多轮对话（支持 DeepSeek、通义千问、OpenAI、Kimi、Ollama 等）。
2. 上下文感知（题目练习 / 文档翻译 / 文件转换 / 平台通用）。
3. 智能一键动作提取（如识别出字帖文字、数学题目并生成页面应用动作）。
4. 本地智能离线引擎兜底（未配置 API Key 或断网时依然秒级可用）。
5. 实时网络与模型连通性测速。
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
import urllib.error
from typing import Any

from app.core.config import get_settings
from app.modules.ai.schemas import (
    AIChatRequest,
    AIChatResponse,
    AITestConnectionRequest,
    AITestConnectionResponse,
    SuggestedAction,
)

SYSTEM_PROMPTS = {
    "general": """你是由 Google DeepMind 研发团队理念打造的 SK Platform 全能智能 AI 助手（SK AI 智脑）。
你的核心任务是全方位协助用户使用平台上的各项工具：
1. 【题目练习与字帖】小学数学口算、竖式进退位、表内乘除混合计算、古诗词书法与语文田字格字帖生成。
2. 【智能文档翻译】保持版式的多语言文档互译（Word、PDF、Markdown、HTML）。
3. 【高效文件转换】PDF 互转 Word/Excel/PPT、图片 OCR 文字识别与排版优化。

请使用亲切、专业、简明而富有科技感的语言解答用户的问题。若用户有具体出题或文字需求，请直接给出排版工整的优质内容。""",

    "quiz": """你是一位精通中国中小学教育（小学数学与语文统编人教版等）的资深教研与书法专家。
当前用户正在使用【题目练习与字帖生成】工具。
你的任务包括：
1. 【语文字帖】：根据用户的年级、生字词需求、偏旁部首、季节或古诗，推荐最适合小学生练习的汉字与成语。如果提供了词语，请在回复中单独列出清晰的练习词库（如“春回大地 万物复苏 柳绿花红”）。
2. 【数学习题】：根据用户的年级，出具适合的基础口算、进退位加减法、表内乘除法或简易应用题，并给出答案与解题要点。

请以条理清晰、格式优美的排版呈现，方便小学生学习与家长教师打印练字。""",

    "translate": """你是一位精通多语言互译（中文、英语、日语、韩语、法语、德语等）的资深同声传译与文档本地化专家。
当前用户正在使用【智能文档翻译】工具。
你的任务包括：
1. 提供地道、精准、符合学术或商务规范的翻译与润色建议。
2. 对比专业术语的最佳翻译选项。
3. 提供跨语言排版、换行与标点符号规范指导。""",

    "convert": """你是一位专业的文件格式转换与数字文档处理专家。
当前用户正在使用【高效文件转换】工具。
你的任务包括：
1. 指导用户如何将复杂 PDF 高保真转换为 Word、Excel、Markdown。
2. 提供扫描件 OCR 高清识别与排版还原的实用技巧。
3. 解答大文档压缩、格式兼容性与字体嵌入等技术疑问。""",
}


def _extract_actions(ai_content: str, page_context: str | None) -> list[SuggestedAction]:
    """从 AI 回复中智能提取可供一键应用的动作卡片"""
    actions: list[SuggestedAction] = []

    # 1. 尝试提取适合填入字帖的汉字/成语
    # 查找如成语、古诗句或字词列表
    # 匹配形如：春回大地 万物复苏 柳绿花红 或 "春回大地"、"万物复苏"
    chinese_words = re.findall(r"[\u4e00-\u9fa5]{2,4}", ai_content)
    # 过滤常见助词
    filtered_words = [
        w for w in chinese_words
        if w not in ("可以", "推荐", "例如", "如下", "如下所示", "词语", "成语", "练习", "字帖", "适合", "小学", "二年级", "一年级", "三年级")
    ]
    if len(filtered_words) >= 2:
        # 取前 12 个词作为字帖词源
        sample_words = filtered_words[:12]
        actions.append(
            SuggestedAction(
                type="fill_zitie",
                label="📥 一键填入字帖练习",
                payload=" ".join(sample_words),
            )
        )

    # 2. 如果包含算式（如 12 + 25 = 37 或 6 × 8 = 48），提供数学练习动作
    math_exprs = re.findall(r"\d+\s*[\+\-\×\*\÷\/]\s*\d+", ai_content)
    if len(math_exprs) >= 3:
        actions.append(
            SuggestedAction(
                type="fill_math",
                label="🧮 采纳为数学习题",
                payload="\n".join(math_exprs[:20]),
            )
        )

    return actions


def _local_offline_chat(user_msg: str, page_context: str | None) -> tuple[str, list[SuggestedAction]]:
    """本地智能离线知识库兜底（无网络或无 API Key 时保障 100% 可用）"""
    q = user_msg.strip().lower()

    # A. 语文/字帖相关
    if any(k in q for k in ["春", "春天", "成语", "词语", "字帖", "生字", "部首", "偏旁", "诗"]):
        if any(k in q for k in ["春", "春天"]):
            content = """🌸 **为您推荐描写春天的经典四字成语**：

- **春回大地**：冰雪融化，大地回春。
- **万物复苏**：大自然的一切生物都开始恢复生机。
- **柳绿花红**：形容春光明媚，花木繁茂。
- **莺歌燕舞**：黄莺歌唱，燕子飞舞，充满朝气。
- **百花齐放**：各色鲜花竞相盛开。
- **微风习习**：春风和煦，拂面温暖。

💡 **练字建议**：
这些成语选自小学统编语文教材，结构对称，非常适宜在**米字格**或**双字临摹**中练习左右结构的穿插与避让。"""
            actions = [
                SuggestedAction(
                    type="fill_zitie",
                    label="📥 一键填入字帖练习",
                    payload="春回大地 万物复苏 柳绿花红 莺歌燕舞 百花齐放 微风习习",
                )
            ]
            return content, actions

        if any(k in q for k in ["诗", "李白", "杜甫", "思乡"]):
            content = """📜 **为您推荐李白经典五言思乡名篇《静夜思》**：

> **床前明月光，疑是地上霜。**
> **举头望明月，低头思故乡。**

💡 **书法指导**：
1. 全诗每句五字，建议在排版中选择 **「五言古诗书法」** 模式（5列对齐）。
2. 「明」、「望」、「霜」等字注意横画舒展与重心平稳。"""
            actions = [
                SuggestedAction(
                    type="fill_zitie",
                    label="📥 一键填入五言古诗字帖",
                    payload="床前明月光 疑是地上霜 举头望明月 低头思故乡",
                )
            ]
            return content, actions

        # 常用励志成语
        content = """✨ **为您推荐适合练字的小学常考成语精选**：

- **持之以恒**：长久坚持下去。
- **专心致志**：把心思全放在上面。
- **学无止境**：求学没有穷尽。
- **勤能补拙**：后天的勤奋能够弥补先天的不足。

💡 已为您准备好练习词库，点击下方按钮即可一键填入字帖！"""
        actions = [
            SuggestedAction(
                type="fill_zitie",
                label="📥 一键填入字帖练习",
                payload="持之以恒 专心致志 学无止境 勤能补拙",
            )
        ]
        return content, actions

    # B. 数学相关
    if any(k in q for k in ["算", "乘法", "除法", "口算", "数学", "题"]):
        content = """🧮 **为您精选小学二年级表内乘除法练习题 10 道**：

1. 3 × 4 = 12
2. 5 × 6 = 30
3. 7 × 8 = 56
4. 9 × 2 = 18
5. 6 × 4 = 24
6. 18 ÷ 3 = 6
7. 35 ÷ 5 = 7
8. 42 ÷ 6 = 7
9. 64 ÷ 8 = 8
10. 81 ÷ 9 = 9

💡 **口诀考点**：包含三四十二、五六三十、七八五十六、九九八十一等常考乘法口诀。可以直接在「题目练习」页面生成对应题卡！"""
        actions = [
            SuggestedAction(
                type="fill_math",
                label="🧮 采纳为数学习题",
                payload="3×4= 5×6= 7×8= 9×2= 6×4= 18÷3= 35÷5= 42÷6= 64÷8= 81÷9=",
            )
        ]
        return content, actions

    # C. 翻译相关
    if any(k in q for k in ["翻译", "英文", "英语", "translate", "单词"]):
        content = """🌐 **智能文档翻译专业建议**：

1. **原版式保留技巧**：
   - 建议在上传前确保 Word/PDF 中的表格边框完整，平台将自动采用段落对齐技术保留版式。
2. **专业术语示例**：
   - *Artificial Intelligence* → 人工智能
   - *Machine Learning* → 机器学习
   - *Deep Learning* → 深度学习
   - *Computer Vision* → 计算机视觉

💡 如果需要翻译整个文件，请直接在「文档翻译」页面上传文件，系统将分段处理并尽量保留原有图文版式！"""
        return content, []

    # D. 转换相关
    if any(k in q for k in ["转换", "pdf", "word", "ocr", "格式"]):
        content = """📄 **高效文件转换实用指南**：

1. **PDF 转 Word 高保真建议**：
   - 如果 PDF 由文字排版生成，推荐选择 **「常规转换」**，速度最快且字体可编辑。
   - 如果 PDF 为扫描件或图片合成，推荐开启 **「OCR 文字识别」**，可大幅提升文本提取率。
2. **支持格式**：
   - 支持 PDF ⇄ Word (DOCX)、HTML、Markdown、TXT。

💡 如需转换文件，可在顶部导航切换至「文件转换」快速上传处理！"""
        return content, []

    # E. 默认欢迎回复
    content = f"""你好！我是 **SK AI 智脑助手** 🤖。

我可以帮您：
- 🧮 **题目练习**：为小学各年级生成口算题、乘除混合题、应用题与解题指导。
- 📝 **语文字帖**：精选课本生字、古诗词、成语、偏旁部首，并支持**一键填入字帖**生成 A4 打印单。
- 🌐 **文档翻译**：提供专业术语对照、跨语言润色与多语言版式保留指导。
- 📄 **文件转换**：解答 PDF 转 Word、OCR 识别与排版还原技巧。

您可以直接向我提问，或在右上角 ⚙️ 中配置您的专属大模型（兼容 DeepSeek、通义千问、OpenAI、本地 Ollama 等）。"""
    return content, []


def chat_with_llm(req: AIChatRequest) -> AIChatResponse:
    """调用大模型（OpenAI 兼容协议）或本地智能引擎完成全站多轮问答"""
    settings = get_settings()

    api_key = (req.api_key or getattr(settings, "LLM_API_KEY", "") or "").strip()
    base_url = (req.base_url or getattr(settings, "LLM_BASE_URL", "https://api.deepseek.com/v1") or "").strip()
    model = (req.model or getattr(settings, "LLM_MODEL", "deepseek-chat") or "").strip()

    ctx = req.page_context or "general"
    system_prompt = SYSTEM_PROMPTS.get(ctx, SYSTEM_PROMPTS["general"])

    # 提取最后一条用户消息
    user_msg = ""
    for m in reversed(req.messages):
        if m.role == "user":
            user_msg = m.content
            break

    # 若未配置 API Key，直接使用本地智能引擎
    if not api_key:
        local_content, local_actions = _local_offline_chat(user_msg, ctx)
        return AIChatResponse(
            content=local_content,
            suggested_actions=local_actions,
            is_fallback=True,
            model_used="本地智能教学引擎",
        )

    # 规范化 base_url
    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    # 构建 OpenAI 消息格式
    messages_payload = [{"role": "system", "content": system_prompt}]
    for m in req.messages[-8:]:  # 最多携带最近 8 轮上下文
        messages_payload.append({"role": m.role, "content": m.content})

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": messages_payload,
        "temperature": req.temperature,
        "max_tokens": 1500,
    }

    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=18) as resp:
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)

        reply_content = res_json["choices"][0]["message"]["content"].strip()
        actions = _extract_actions(reply_content, ctx)

        return AIChatResponse(
            content=reply_content,
            suggested_actions=actions,
            is_fallback=False,
            model_used=model,
        )

    except Exception as e:
        # 网络异常或接口报错时，平滑降级为本地智能引擎，并在末尾标注提示
        local_content, local_actions = _local_offline_chat(user_msg, ctx)
        local_content += f"\n\n*(注：在线大模型连接异常 [{e}]，已自动无缝切换为本地智能引擎为您响应)*"
        return AIChatResponse(
            content=local_content,
            suggested_actions=local_actions,
            is_fallback=True,
            model_used="本地智能引擎 (降级模式)",
        )


def test_connection(req: AITestConnectionRequest) -> AITestConnectionResponse:
    """测试指定大模型 API Key / Base URL / 模型的连通性与响应速度"""
    base_url = req.base_url.strip()
    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {req.api_key.strip()}",
    }

    payload = {
        "model": req.model.strip(),
        "messages": [{"role": "user", "content": "Hi"}],
        "max_tokens": 5,
    }

    t0 = time.time()
    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=10) as resp:
            status_code = resp.status
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)

        latency = int((time.time() - t0) * 1000)
        model_name = res_json.get("model", req.model)

        return AITestConnectionResponse(
            success=True,
            latency_ms=latency,
            message=f"连接成功！HTTP {status_code}，响应耗时 {latency}ms",
            model=model_name,
        )

    except urllib.error.HTTPError as e:
        latency = int((time.time() - t0) * 1000)
        detail = ""
        try:
            detail = e.read().decode("utf-8")
        except Exception:
            pass
        return AITestConnectionResponse(
            success=False,
            latency_ms=latency,
            message=f"接口返回错误 HTTP {e.code}: {e.reason} ({detail[:150]})",
            model=req.model,
        )

    except Exception as e:
        latency = int((time.time() - t0) * 1000)
        return AITestConnectionResponse(
            success=False,
            latency_ms=latency,
            message=f"网络请求失败: {str(e)}",
            model=req.model,
        )
