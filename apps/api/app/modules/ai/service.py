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
    HomeworkSolveRequest,
    HomeworkSolveResponse,
    ProblemItem,
    ProblemRefineRequest,
    ProblemRefineResponse,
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

    "solver": """你是一位精通全学科（中小学数学、语文、英语、物理、化学）教学与解题的顶级金牌导师。
当前用户正在使用【智能解题】工作台。
你的任务包括：
1. 协助解答试卷作业中的疑难题目，提供多种解法（如代数法、几何辅助线、特殊值法）。
2. 针对错题提供针对性剖析，帮助学生举一反三，掌握底层思维模型。
3. 提供全键盘工作流（空格切题、/追问等）的高效使用指引。""",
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

💡 如需转换文件，可在顶部导航切换至「实用工具 ➔ 文件转换」快速上传处理！"""
        return content, []

    # E. 家长辅导急救舱 · 情绪降温与科学育儿
    if any(k in q for k in ["发火", "降温", "急救", "生气", "暴躁", "吼", "情绪"]):
        content = """🩺 **【家长辅导急救指南 · 先给大脑降降温】**

亲爱的家长朋友，请先放下手中的笔，**做 3 次缓慢深呼吸（吸气 4 秒，呼气 6 秒）**。

💡 **请告诉自己一个脑科学真相**：
孩子的理性脑（前额叶皮层）通常要到 20 多岁才发育完全！当孩子“反复卡壳”或“神游”时，他并不是故意挑战您的耐心，而是其神经突触尚未建立通路。

🗣️ **请把嘴边快要爆发的指责，替换成这 3 句“降温沟通金句”**：
1. **换下指令为结盟（建立心理安全感）**：  
   ❌ 别说：“你怎么讲了三遍还不会？！”  
   ✅ 改说：“**这道题陷阱很多，步骤有点绕，连爸爸/妈妈第一次看都容易掉坑。我们先不急着算，吃个水果休息 3 分钟，待会儿当成侦探破案再来！**”
2. **退一步拆解（降低认知负荷）**：  
   ❌ 别说：“你到底有没有在听？重新读一遍！”  
   ✅ 改说：“**我们把题目拆成两半，你负责找第一句里的线索，第二步我们一起合作，好不好？**”
3. **接纳挫败感（同理心赋能）**：  
   ❌ 别说：“这么简单的题哭什么哭！”  
   ✅ 改说：“**我看到你刚才很努力在算了，题目确实挺刁钻。没关系，做题就是来发现漏洞的，解决一个我们就厉害一个！**”

❤️ **请坚信**：保护孩子对求知的渴望与亲子信任，远比今晚这一张练习卷的得失更重要！"""
        return content, []

    if any(k in q for k in ["磨蹭", "拖拉", "分心", "走神", "注意力", "玩橡皮"]):
        content = """🧸 **【孩子写作业磨蹭拖拉 · 科学破局法】**

孩子磨蹭往往不是因为“懒”，而是任务模糊或心理负担过重导致的**“启动阻力”**。

🚀 **立竿见影的 3 个“微小启动技巧”**：
1. **「两分钟微小启动法则」**：
   - 告诉孩子：“今晚我们不需要把所有作业一口气做完。你只需要坐下来写完这 1 行生字（或 2 道口算），就可以站起来自由活动 1 分钟。”
   - 一旦克服最初的静止摩擦力，大脑就会进入“心流”，孩子通常会主动写下去。
2. **「可视化倒计时 · 争夺控制感」**：
   - 准备一个沙漏或物理计时器，设定“专注 15 分钟 + 自由伸展 3 分钟”。
   - 让孩子自己按下开始键，变“被大人催促”为“挑战时间沙漏”。
3. **「书桌极简法」**：
   - 桌面只留当前正在写的一门作业和一支铅笔，收走所有印章、多余橡皮、零食玩具，视觉干扰减半，专注力自然加倍！"""
        return content, []

    if any(k in q for k in ["生活比喻", "比喻", "具象", "讲三遍", "听不懂", "放空"]):
        content = """💡 **【抽象难题秒变好懂 · 生活具象化比喻法】**

当孩子两眼放空、眼神迷茫时，说明抽象的数字/概念超出了他的现实经验。**换成他最熟悉的生活道具，往往一点就通！**

🍰 **常用生活具象比喻转换库**：
- **分数与除法 ➔ 切披萨 / 分蛋糕**：
  “一个大披萨切成 8 块，你吃了一块，就是 1/8！如果 4 只小松鼠要平分 12 颗松果，每只松鼠能抱走几个？”
- **正负数与数轴 ➔ 电梯楼层 / 存钱与借钱**：
  “1楼是地面大厅，-1楼是地下停车场；存了 5 块钱是 +5，如果找同学借了 2 块钱买橡皮就是 -2！”
- **周长与面积 ➔ 篱笆与铺草皮**：
  “给小兔子的菜园围一圈栅栏需要多少木头，这叫‘周长’；在菜园里面铺满绿油油的草坪需要多少草皮，这叫‘面积’！”

🎯 **行动建议**：随手拿手边的水果、积木摆一摆，或者用笔画个可爱的小草图，孩子的“顿悟时刻”就会随之到来！"""
        return content, []

    if any(k in q for k in ["怎么夸", "夸奖", "表扬", "成长型思维", "夸聪明", "内驱力"]):
        content = """🌟 **【拒绝“你真聪明”！5 句塑造“成长型思维”的高段位夸奖】**

斯坦福大学心理学教授德韦克研究表明：夸“聪明”会让孩子害怕失败、逃避挑战；**夸“努力、策略与专注”**才能赋予孩子强大的内驱力！

🏅 **请用这 5 句替代苍白的“你真聪明”**：
1. **夸高度专注与投入**：  
   “我注意到刚才这整整 15 分钟，你一次头都没抬，完全沉浸在解题里，这种专注力太帅了！”
2. **夸抗挫力与坚韧**：  
   “这道题前面试了两种方法都没做对，但你不仅没发脾气，还耐心地试了第三种，你的毅力真的让人敬佩！”
3. **夸解题策略与思路**：  
   “你是怎么想到把这个大图形拆成两个三角形的？这个思路很有创意！”
4. **夸细节把控与精益求精**：  
   “今天字帖上的‘横平竖直’比昨天平稳多了，每一笔都稳稳落在田字格中心！”
5. **夸自主规划与微习惯**：  
   “今天不用爸爸/妈妈提醒，自己就准时打开了书桌台灯，这就是长大的自律标志！”"""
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


# ---------------------------------------------------------------------------
# 智能解题 (AI Homework Solver) 专用业务逻辑
# ---------------------------------------------------------------------------

HOMEWORK_STYLE_PROMPTS = {
    "quick_check": """你是一位高效准确的作业批改专家。
你的任务是：快速识别图片/文本中的所有作业题目，并给出简明的题号、原题还原与正确答案，无需冗长的分步推导。主要用于家长或老师极速核对作业。
请严格输出标准 JSON 格式。""",

    "detailed_step": """你是一位精通各学科教学的特级教师与奥数名师。
你的任务是：仔细审阅试卷或练习册图片/文字中的每一道题目，进行高保真还原与极其详尽、条理分明的分步逻辑推导。
包含：
1. 原题重述（支持数学 LaTeX 符号，如 \\frac, \\times, \\sqrt 等）。
2. 权威标准答案。
3. 详尽步骤推导（分步说明为什么这么做）。
4. 考点分析与解题关键。
5. 易错点与避坑警示。
请严格输出标准 JSON 格式。""",

    "heuristic": """你是一位擅长苏格拉底式启发教学的金牌导师。
你的任务是：识别作业中的题目，为学生提供思路引导与启发。
注意：不要直接抛出最终计算数值或答案，而是给出审题突破口、已知量与未知量的转化逻辑、以及关键提问，引导学生自主独立得出答案。
请严格输出标准 JSON 格式。""",

    "custom": """你是一位全能作业辅导名师。请根据用户设定的自定义要求进行题目识别与解答，并严格输出标准 JSON 格式。""",
}

HOMEWORK_JSON_SCHEMA_INSTRUCTION = """
输出格式要求：请必须输出且仅输出一个合法的 JSON 对象，不要用多余的文字包裹，格式如下：
{
  "summary": "整张作业涵盖3道数学题，考查了乘除法与分数计算，整体难度中等。",
  "problems": [
    {
      "id": "1",
      "index": 1,
      "subject": "math",
      "question": "计算：(18 + 24) ÷ 7 × 4",
      "answer": "24",
      "steps": [
        "第一步：先算小括号内的加法：18 + 24 = 42",
        "第二步：按照从左往右同级运算顺序计算除法：42 ÷ 7 = 6",
        "第三步：计算最后的乘法：6 × 4 = 24"
      ],
      "analysis": "考查含有小括号的混合四则运算顺序规则。",
      "key_points": ["小括号内优先计算", "同级乘除从左往右计算"],
      "can_export_zitie": false,
      "can_export_math": true,
      "export_payload": "混合四则运算"
    }
  ]
}
"""


def _local_offline_homework(style: str, text_prompt: str | None) -> tuple[str, list[ProblemItem]]:
    """本地高保真离线智能解题数据生成器（断网/未配 Vision Key 时的顺畅演示与兜底）"""
    summary = "系统已为您智能模拟并识别出 4 道典型学科题目（涵盖混合运算、应用题、古诗成语辨析与几何面积），支持全键盘翻题与追问体验。"

    problems = [
        ProblemItem(
            id="1",
            index=1,
            subject="math",
            question="计算下列各题：(36 + 18) ÷ 9 × 5 - 12",
            answer="18",
            steps=[
                "第一步（小括号优先）：计算小括号内部加法 36 + 18 = 54",
                "第二步（从左往右）：计算除法 54 ÷ 9 = 6",
                "第三步（乘除优先）：计算乘法 6 × 5 = 30",
                "第四步（最后加减）：计算减法 30 - 12 = 18",
            ],
            analysis="本题重点考查四则混合运算顺序：括号最优先，乘除先于加减，同级从左往右。",
            key_points=["括号优先原则", "乘除先于加减", "细心计算防止进退位口算错误"],
            can_export_math=True,
            can_export_zitie=False,
            export_payload="加减乘除四则混合运算",
        ),
        ProblemItem(
            id="2",
            index=2,
            subject="math",
            question="应用题：书店运来故事书 240 本，运来的科技书比故事书的 2 倍少 30 本。科技书有多少本？两种书一共多少本？",
            answer="科技书 450 本；两书共计 690 本。",
            steps=[
                "第一步（求科技书本数）：根据“比故事书的2倍少30本”，可列式：240 × 2 - 30",
                "240 × 2 = 480，480 - 30 = 450（本）",
                "第二步（求总本数）：将故事书与科技书相加：240 + 450 = 690（本）",
                "答：运来科技书 450 本，两种书一共 690 本。",
            ],
            analysis="倍数应用题中的“倍多倍少”模型，找准标准量（故事书240本），再根据倍数关系列式。",
            key_points=["审清“少30本”是用减法", "分步计算不易出错", "注意最终问题有两个问项"],
            can_export_math=True,
            can_export_zitie=False,
            export_payload="倍数与加减综合应用题",
        ),
        ProblemItem(
            id="3",
            index=3,
            subject="chinese",
            question="填空与成语运用：请补全下列描写春天的经典成语与名句：\n1. 春回（ ），万物（ ）。\n2. （ ）知时节，当春乃发生。",
            answer="1. 春回大地，万物复苏；2. 好雨知时节。",
            steps=[
                "第一空对应成语“春回大地”，形容严冬过去，春光重临大地。",
                "第二空对应成语“万物复苏”，形容春回大地后万物复活生长的欣欣向荣景象。",
                "名句出自唐代诗人杜甫的《春夜喜雨》首联：“好雨知时节，当春乃发生。随风潜入夜，润物细无声。”",
            ],
            analysis="考查小学语文重点词汇积累与唐代杜甫经典五言律诗默写。",
            key_points=["注意“复苏”的“苏”字草字头写法", "注意“好雨”在诗中的拟人化修辞表达"],
            can_export_math=False,
            can_export_zitie=True,
            export_payload="春回大地 万物复苏 好雨知时节 随风潜入夜 润物细无声",
        ),
        ProblemItem(
            id="4",
            index=4,
            subject="math",
            question="平面几何题：已知一个长方形花坛的长是 12 米，宽是 8 米。若在花坛四周修一条宽 1 米的小路，求这条小路的面积是多少平方米？",
            answer="44 平方米",
            steps=[
                "第一步（求内花坛面积）：内花坛面积 S_内 = 12 × 8 = 96（平方米）",
                "第二步（求外长方形长宽）：小路宽 1 米，四周各加 1 米，因此外长方形长为 12 + 1 × 2 = 14（米），外长方形宽为 8 + 1 × 2 = 10（米）",
                "第三步（求外长方形面积）：外长方形总面积 S_外 = 14 × 10 = 140（平方米）",
                "第四步（求小路面积）：小路面积等于大长方形减去内花坛面积：S_路 = S_外 - S_内 = 140 - 96 = 44（平方米）",
            ],
            analysis="典型的环形路面积问题，采用大图形面积减去小图形面积的“割补/差额法”。",
            key_points=["四周修路时，长和宽都需要加上小路宽度的2倍！这是最常见的失分陷阱", "分步列式计算确保严谨"],
            can_export_math=True,
            can_export_zitie=False,
            export_payload="平面图形面积与应用题",
        ),
    ]
    return summary, problems


def _parse_homework_response(content: str) -> tuple[str, list[ProblemItem]]:
    """从大模型原始文本中提取结构化题目列表，自带多层容错解析器"""
    content = content.strip()
    summary = "智能解析完成"
    problems: list[ProblemItem] = []

    # 尝试提取 JSON 代码块或最外层对象
    json_str = ""
    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if json_match:
        json_str = json_match.group(1)
    else:
        brace_start = content.find("{")
        brace_end = content.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            json_str = content[brace_start : brace_end + 1]

    if json_str:
        try:
            parsed = json.loads(json_str)
            if isinstance(parsed, dict):
                summary = parsed.get("summary", summary)
                raw_problems = parsed.get("problems", [])
                for idx, p in enumerate(raw_problems, 1):
                    if not isinstance(p, dict):
                        continue
                    q_text = str(p.get("question", "")).strip() or f"题目 {idx}"
                    ans_text = str(p.get("answer", "")).strip() or "暂无直接答案"
                    steps = [str(s) for s in p.get("steps", []) if str(s).strip()]
                    analysis = str(p.get("analysis", "")).strip()
                    key_pts = [str(k) for k in p.get("key_points", []) if str(k).strip()]
                    subj = str(p.get("subject", "general")).lower()

                    can_zitie = bool(p.get("can_export_zitie", False)) or bool(
                        re.search(r"[\u4e00-\u9fa5]{4,}", q_text) and subj in ("chinese", "general")
                    )
                    can_math = bool(p.get("can_export_math", False)) or bool(
                        re.search(r"[\d\+\-\*\/\=\÷\×]", q_text) and subj in ("math", "physics")
                    )
                    payload = str(p.get("export_payload", ""))

                    problems.append(
                        ProblemItem(
                            id=str(p.get("id", idx)),
                            index=idx,
                            subject=subj,
                            question=q_text,
                            answer=ans_text,
                            steps=steps,
                            analysis=analysis,
                            key_points=key_pts,
                            can_export_zitie=can_zitie,
                            can_export_math=can_math,
                            export_payload=payload or (q_text if can_zitie or can_math else None),
                        )
                    )
        except Exception:
            pass

    # 若 JSON 解析未能得到题目，启动启发式正则切题兜底
    if not problems:
        sections = re.split(r"(?:^|\n)(?:第\s*(\d+)\s*题|[【\[]?(\d+)[】\]]?[\.、\s])", content)
        if len(sections) > 2:
            curr_idx = 1
            i = 1
            while i < len(sections):
                num_str = sections[i] or sections[i + 1] or str(curr_idx)
                body = (sections[i + 2] if i + 2 < len(sections) else "").strip()
                if body:
                    lines = [l.strip() for l in body.split("\n") if l.strip()]
                    q = lines[0] if lines else f"第 {num_str} 题"
                    ans = "请见详细解析"
                    steps = lines[1:] if len(lines) > 1 else lines
                    problems.append(
                        ProblemItem(
                            id=num_str,
                            index=curr_idx,
                            subject="math" if re.search(r"\d", body) else "general",
                            question=q,
                            answer=ans,
                            steps=steps,
                            analysis="已按段落自动归纳解析",
                            key_points=[],
                        )
                    )
                    curr_idx += 1
                i += 3
        else:
            problems.append(
                ProblemItem(
                    id="1",
                    index=1,
                    subject="general",
                    question="作业题目智能识别与综合解析",
                    answer="综合解答详见步骤",
                    steps=[line for line in content.split("\n") if line.strip()],
                    analysis="由 AI 智脑提取整篇题目并整理完成",
                    key_points=["请核对题目原题是否完整"],
                )
            )

    return summary, problems


def solve_homework(req: HomeworkSolveRequest) -> HomeworkSolveResponse:
    """智能作业多模态视觉切题与解题主服务"""
    settings = get_settings()
    api_key = (req.api_key or settings.LLM_API_KEY or "").strip()
    base_url = (req.base_url or settings.LLM_BASE_URL or "https://api.deepseek.com/v1").strip()
    model = (req.model or settings.LLM_MODEL or "deepseek-chat").strip()

    base_sys = HOMEWORK_STYLE_PROMPTS.get(req.style, HOMEWORK_STYLE_PROMPTS["detailed_step"])
    if req.style == "custom" and req.custom_prompt:
        base_sys += f"\n【用户特别解题要求】：{req.custom_prompt.strip()}"
    system_prompt = base_sys + "\n" + HOMEWORK_JSON_SCHEMA_INSTRUCTION

    # 无 API Key 时，直接进入高保真离线智能教学模式
    if not api_key:
        summary, problems = _local_offline_homework(req.style, req.text_prompt)
        return HomeworkSolveResponse(
            problems=problems,
            total_count=len(problems),
            summary=summary,
            is_fallback=True,
            model_used="本地智能教学引擎 (离线展示模式)",
        )

    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    user_prompt = "请仔细识别并解答作业图片/文本中的所有题目。"
    if req.text_prompt:
        user_prompt += f"\n补充说明或题目文字如下：\n{req.text_prompt.strip()}"
    user_prompt += "\n请务必输出标准 JSON 格式。"

    user_content_list: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
    for img in req.images[:5]:
        img_str = img.strip()
        if not img_str:
            continue
        if img_str.startswith("data:") or img_str.startswith("http"):
            user_content_list.append({"type": "image_url", "image_url": {"url": img_str}})
        else:
            user_content_list.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_str}"}})

    final_user_content: Any = user_content_list if req.images else user_prompt

    messages_payload = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": final_user_content},
    ]

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": messages_payload,
        "temperature": req.temperature,
        "max_tokens": 2500,
    }

    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=45) as resp:
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)

        reply_content = res_json["choices"][0]["message"]["content"].strip()
        summary, problems = _parse_homework_response(reply_content)

        return HomeworkSolveResponse(
            problems=problems,
            total_count=len(problems),
            summary=summary,
            is_fallback=False,
            model_used=model,
        )

    except Exception as e:
        summary, problems = _local_offline_homework(req.style, req.text_prompt)
        summary += f" *(注：多模态在线接口调用异常 [{e}]，已自动无缝切换为本地智能离线模式为您呈现)*"
        return HomeworkSolveResponse(
            problems=problems,
            total_count=len(problems),
            summary=summary,
            is_fallback=True,
            model_used="本地智能教学引擎 (降级模式)",
        )


def refine_problem(req: ProblemRefineRequest) -> ProblemRefineResponse:
    """针对单道题目的智能交互追问与改进解答"""
    settings = get_settings()
    api_key = (req.api_key or settings.LLM_API_KEY or "").strip()
    base_url = (req.base_url or settings.LLM_BASE_URL or "https://api.deepseek.com/v1").strip()
    model = (req.model or settings.LLM_MODEL or "deepseek-chat").strip()

    p = req.problem
    system_prompt = f"""你是一位极具耐心和教学经验的名师。学生正在学习这道题目并向你提出追问。
【当前题号】：第 {p.index} 题
【题目学科】：{p.subject}
【原题内容】：{p.question}
【当前答案】：{p.answer}
【当前步骤】：{chr(10).join(p.steps)}
【当前解析】：{p.analysis}

你的任务：以通俗易懂、温和耐心的口吻解答学生的具体疑问（例如“换一种解法”、“展开第2步推导”、“指出失分点”等）。请条理分明地输出解答。若学生要求重推解题步骤，请使用【更新后的步骤】标题清晰列出。"""

    if not api_key:
        local_reply = f"【离线名师解答】：针对您关于第 {p.index} 题的提问「{req.user_query}」：\n\n1. **核心思路点拨**：解决此类问题最关键的是理清题目中的等量关系与已知条件之间的前后依赖关系。\n2. **解题技巧**：如果在第 2 步感觉理解吃力，可以尝试画线段图辅助理解，将抽象的算式转化为具象的长短线段。\n3. **变式解法**：除了上面常规的逐步综合算式法之外，还可以设立未知数 x 列出一元一次方程，解方程往往比逆向推导更不容易出错。"
        return ProblemRefineResponse(
            reply=local_reply,
            is_fallback=True,
            model_used="本地智能教学引擎",
        )

    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    messages_payload = [{"role": "system", "content": system_prompt}]
    for m in req.history[-6:]:
        messages_payload.append({"role": m.role, "content": m.content})
    messages_payload.append({"role": "user", "content": req.user_query.strip()})

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": messages_payload,
        "temperature": 0.4,
        "max_tokens": 1200,
    }

    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=25) as resp:
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)

        reply_content = res_json["choices"][0]["message"]["content"].strip()
        return ProblemRefineResponse(
            reply=reply_content,
            is_fallback=False,
            model_used=model,
        )
    except Exception as e:
        local_reply = f"针对您对第 {p.index} 题的追问「{req.user_query}」，老师建议：仔细对照题目中的已知条件进行逆推。如果步骤较为繁琐，建议先化简已知条件，或利用设未知数列方程的方式来突破难点。(注：在线请求遇到异常 [{e}]，由本地名师为您即时解答)"
        return ProblemRefineResponse(
            reply=local_reply,
            is_fallback=True,
            model_used="本地智能教学引擎 (降级模式)",
        )

