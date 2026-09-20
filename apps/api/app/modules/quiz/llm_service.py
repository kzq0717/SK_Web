"""
大模型 AI 智能查询与字帖生词生成服务
功能：
  1. 兼容 OpenAI 标准 API 规范（支持 DeepSeek, Qwen 通义千问, OpenAI, Kimi, 本地 Ollama 等）。
  2. 智能离线知识库兜底（在未配置 API Key 或网络离线时，基于小学语文教学大纲与语义规则秒级响应）。
"""

from __future__ import annotations

import json
import re
import urllib.request
import urllib.error
from typing import Any
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.modules.quiz.textbooks import get_textbook_vocab


class AIQueryRequest(BaseModel):
    query: str = Field(..., description="自然语言查询，如：二年级描写春天的四字词语 / 含有三点水旁的生字")
    grade: str | None = Field("g2", description="年级代码 (g1~g6)")
    publisher: str | None = Field("pep", description="出版社代码 (pep, bnu, sujiao, jiajiao)")
    semester: str | None = Field("term2", description="学期 (term1, term2)")
    api_key: str | None = Field(None, description="前端自定义 API Key（可选）")
    base_url: str | None = Field(None, description="前端自定义 Base URL（可选）")
    model: str | None = Field(None, description="前端自定义模型名称（可选）")


class AIQueryResponse(BaseModel):
    title: str = Field(..., description="生成主题标题")
    content: str = Field(..., description="字帖纯文本内容（空格或标点隔开）")
    words: list[str] = Field(default_factory=list, description="拆分后的词语/字列表")
    explanation: str = Field(..., description="教学解析与出处说明")
    recommended_grid: str = Field("tian", description="推荐格子类型: tian|mi|pinyin|fang")
    recommended_style: str = Field("trace", description="推荐练习模式: trace|copy|stroke")
    is_fallback: bool = Field(False, description="是否由本地离线词库生成")


SYSTEM_PROMPT = """你是一位精通中国小学语文教育（教育部统编人教版等主流教材）的资深教研与书法专家。
用户会向你提供搜索需求，例如需要某种主题、年级、偏旁部首、古诗名句或常考易错字的练习内容。
你的任务是根据用户的需求，生成最适合小学生在田字格/米字格中临摹练字的词语或字句。

请务必严格以 JSON 格式输出，不要包含任何 markdown 代码块标记以外的文字，格式如下：
{
  "title": "主题标题（如：二年级春日优美四字词语）",
  "content": "供字帖练习的纯汉字内容，每个词之间用一个空格隔开，不要包含复杂的奇怪字符（例如：春回大地 万物复苏 柳绿花红 莺歌燕舞）",
  "words": ["春回大地", "万物复苏", "柳绿花红", "莺歌燕舞"],
  "explanation": "简要说明这些词语的教学意义、寓意或出处，1~2句话即可。",
  "recommended_grid": "tian", // 推荐格子: tian(田字格), mi(米字格), pinyin(拼音田字格)
  "recommended_style": "trace" // 推荐模式: trace(描红), copy(临摹), stroke(笔顺)
}
"""


def _local_offline_query(
    query: str,
    grade: str = "g2",
    publisher: str = "pep",
    semester: str = "term2",
) -> AIQueryResponse:
    """本地智能离线规则与知识库兜底"""
    q = query.strip().lower()

    # 1. 偏旁部首识别
    radicals = {
        ("三点水", "氵", "水字旁"): {
            "title": "三点水（氵）常用生字与词语",
            "content": "江 河 湖 海 浪 潮 湿 润 洁 清 淘 溪 渐 池 汪 汗 滴 游 洒 波 浪 漫 渡",
            "words": ["江河", "湖海", "浪潮", "湿润", "清洁", "淘气", "溪流", "渐进", "水池", "游泳"],
            "explanation": "“氵”多与水或液体有关。精选小学各年级高频出现的三点水部首生字。",
            "grid": "tian",
            "style": "stroke" if "笔画" in q or "笔顺" in q else "trace",
        },
        ("木字旁", "木"): {
            "title": "木字旁（木）生字精选",
            "content": "树 林 森 枝 桐 枫 松 柏 杉 桂 桃 杏 桥 杆 根 材 村 棋 架 校 样",
            "words": ["树林", "森林", "梧桐", "枫树", "松柏", "桃杏", "木桥", "旗杆", "村庄", "学校"],
            "explanation": "“木”字旁生字多与树木、植物或木制品相关，适合练习左右结构穿插避让。",
            "grid": "mi",
            "style": "trace",
        },
        ("提手旁", "扌"): {
            "title": "提手旁（扌）动作生字与词语",
            "content": "打 拍 拔 提 抓 挂 扫 掉 推 抱 拼 挡 探 播 摘 拓 接 摆 擦 握",
            "words": ["打球", "拍手", "拔河", "提包", "扫地", "推动", "拥抱", "探望", "摘花", "摆动"],
            "explanation": "提手旁大多表示手的动作，左右结构左窄右宽，练习时注意提笔的倾斜角度。",
            "grid": "tian",
            "style": "trace",
        },
        ("草字头", "艹"): {
            "title": "草字头（艹）植物花卉生字",
            "content": "花 草 苗 芽 苞 苍 芳 芬 荷 菊 莲 蓬 苦 药 莫 茶 荷 荡 荒 荣",
            "words": ["花草", "树苗", "发芽", "苍翠", "芳香", "芬芳", "荷花", "菊花", "莲蓬", "茶叶"],
            "explanation": "草字头多与花草植物有关，上下结构上扁下长，注意横画长短与竖画平衡。",
            "grid": "mi",
            "style": "trace",
        },
    }
    for keys, item in radicals.items():
        if any(k in q for k in keys):
            return AIQueryResponse(
                title=item["title"],
                content=item["content"],
                words=item["words"],
                explanation=item["explanation"] + "（由本地智能教学词库精选提供）",
                recommended_grid=item["grid"],
                recommended_style=item["style"],
                is_fallback=True,
            )

    # 2. 季节与自然景物
    seasons = {
        ("春", "春天", "春日", "春季"): {
            "title": "描写春天的经典四字词语",
            "content": "春回大地 万物复苏 柳绿花红 莺歌燕舞 冰雪融化 泉水叮咚 百花齐放 百鸟争鸣",
            "words": ["春回大地", "万物复苏", "柳绿花红", "莺歌燕舞", "冰雪融化", "泉水叮咚", "百花齐放", "百鸟争鸣"],
            "explanation": "小学低年级课文《春晓》《村居》拓展的经典春景成语，词句对仗优美，适合整词临摹。",
            "grid": "mi",
        },
        ("夏", "夏天", "夏日"): {
            "title": "描写夏天的经典词语",
            "content": "烈日当空 绿树成荫 骄阳似火 蝉鸣阵阵 荷香扑鼻 繁星闪烁 倾盆大雨 电闪雷鸣",
            "words": ["烈日当空", "绿树成荫", "骄阳似火", "蝉鸣阵阵", "荷香扑鼻", "繁星闪烁", "倾盆大雨", "电闪雷鸣"],
            "explanation": "生动展现炎夏骄阳、荷花与骤雨景色的经典词语，强化词汇积累与字形端正。",
            "grid": "tian",
        },
        ("秋", "秋天", "秋季"): {
            "title": "描写秋天的优美词语",
            "content": "秋高气爽 天高云淡 一叶知秋 金桂飘香 果实累累 叠翠流金 春华秋实 五谷丰登",
            "words": ["秋高气爽", "天高云淡", "一叶知秋", "金桂飘香", "果实累累", "叠翠流金", "春华秋实", "五谷丰登"],
            "explanation": "小学统编教材秋天单元重点积累词汇，表现硕果累累与天高云淡的金秋景象。",
            "grid": "mi",
        },
        ("冬", "冬天", "雪"): {
            "title": "描写冬天的优美词语",
            "content": "白雪皑皑 冰天雪地 寒冬腊月 银装素裹 滴水成冰 风雪交加 漫天飞雪 粉妆玉砌",
            "words": ["白雪皑皑", "冰天雪地", "寒冬腊月", "银装素裹", "滴水成冰", "风雪交加", "漫天飞雪", "粉妆玉砌"],
            "explanation": "表现冬日风雪、冰冻与雪景的生动词语，书写时注意雨字头与折笔的力度。",
            "grid": "tian",
        },
    }
    for keys, item in seasons.items():
        if any(k in q for k in keys):
            return AIQueryResponse(
                title=item["title"],
                content=item["content"],
                words=item["words"],
                explanation=item["explanation"] + "（由本地智能教学词库精选提供）",
                recommended_grid=item["grid"],
                recommended_style="trace",
                is_fallback=True,
            )

    # 3. 易错字 / 形近字
    if any(k in q for k in ["易错", "形近", "辨析", "纠错"]):
        words = ["辩护", "分辨", "辫子", "花瓣", "拨动", "拔草", "已经", "自己", "日历", "厉害", "晴朗", "眼睛"]
        return AIQueryResponse(
            title="小学阶段高频形近字与易错字精选",
            content="辩 辨 辫 瓣 拨 拔 己 已 历 厉 晴 睛 幕 暮 墓 慕 篮 蓝 状 壮",
            words=words,
            explanation="对比练习极易混淆的形近字（如辩/辨/辫/瓣、拨/拔），通过田字格结构对比加深记忆。",
            recommended_grid="mi",
            recommended_style="copy",
            is_fallback=True,
        )

    # 4. 寓言成语 / 经典典故
    if any(k in q for k in ["成语", "寓言", "故事"]):
        words = ["守株待兔", "亡羊补牢", "揠苗助长", "坐井观天", "狐假虎威", "自相矛盾", "画蛇添足", "掩耳盗铃"]
        return AIQueryResponse(
            title="小学语文经典寓言故事成语",
            content="守株待兔 亡羊补牢 揠苗助长 坐井观天 狐假虎威 自相矛盾 画蛇添足 掩耳盗铃",
            words=words,
            explanation="选自小学统编语文教材寓言单元的核心成语，既明白做人道理，又练就工整字体。",
            recommended_grid="tian",
            recommended_style="trace",
            is_fallback=True,
        )

    # 5. 古诗词诗句（李白、杜甫、思乡、送别、月亮）
    if any(k in q for k in ["诗", "李白", "杜甫", "中秋", "月", "思乡", "送别"]):
        return AIQueryResponse(
            title="经典古诗名句临摹精选",
            content="床前明月光 疑是地上霜 举头望明月 低头思故乡 白日依山尽 黄河入海流 欲穷千里目 更上一层楼",
            words=["床前明月光", "疑是地上霜", "举头望明月", "低头思故乡", "白日依山尽", "黄河入海流", "欲穷千里目", "更上一层楼"],
            explanation="精选小学必背经典五言名句，适宜五言古诗书法排版或田字格临写。",
            recommended_grid="mi",
            recommended_style="trace",
            is_fallback=True,
        )

    # 6. 默认：根据请求中的年级和学期直接从权威教材词库中提取必识字
    textbook = get_textbook_vocab(publisher=publisher, grade=grade, semester=semester)
    sample_chars = textbook["recognize_chars"][:30] if textbook["recognize_chars"] else list("天地人你我他日月水火山石田禾")
    sample_content = " ".join(["".join(sample_chars[i:i+4]) for i in range(0, len(sample_chars), 4)])

    return AIQueryResponse(
        title=f"{textbook['title']} 必识字精选",
        content=sample_content,
        words=["".join(sample_chars[i:i+4]) for i in range(0, len(sample_chars), 4)],
        explanation=f"为您自动检索并匹配了【{textbook['title']}】的核心必识字，适合当前学期同步巩固练习。（配置大模型 API Key 可开启全自由灵感问答）",
        recommended_grid="tian",
        recommended_style="trace",
        is_fallback=True,
    )


def query_llm_for_quiz(req: AIQueryRequest) -> AIQueryResponse:
    """调用大模型（OpenAI/DeepSeek/Qwen 等标准接口）或回退到本地智能引擎"""
    settings = get_settings()

    api_key = (req.api_key or getattr(settings, "LLM_API_KEY", "") or "").strip()
    base_url = (req.base_url or getattr(settings, "LLM_BASE_URL", "https://api.deepseek.com/v1") or "").strip()
    model = (req.model or getattr(settings, "LLM_MODEL", "deepseek-chat") or "").strip()

    # 若未配置 API Key，直接使用高质量本地智能离线引擎
    if not api_key:
        return _local_offline_query(
            query=req.query,
            grade=req.grade or "g2",
            publisher=req.publisher or "pep",
            semester=req.semester or "term2",
        )

    # 规范化 base_url
    if not base_url.endswith("/"):
        base_url += "/"
    url = base_url + "chat/completions"

    prompt_user = f"""【年级】：{req.grade or '二年级'}
【教材版本】：{req.publisher or '人教版统编教材'}
【用户需求】：{req.query}

请提取或生成最适合练字的一组汉字/词语，严格输出为指定 JSON 格式。"""

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_user},
        ],
        "temperature": 0.7,
        "max_tokens": 1000,
    }

    try:
        req_data = json.dumps(payload).encode("utf-8")
        req_obj = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(req_obj, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            res_json = json.loads(body)

        content_str = res_json["choices"][0]["message"]["content"].strip()

        # 尝试提取 JSON（处理可能包裹的 ```json 代码块）
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content_str, re.DOTALL)
        if m:
            content_str = m.group(1)
        elif content_str.startswith("{") and content_str.endswith("}"):
            pass
        else:
            # 查找最外层的 { ... }
            start = content_str.find("{")
            end = content_str.rfind("}")
            if start != -1 and end != -1:
                content_str = content_str[start : end + 1]

        data = json.loads(content_str)
        return AIQueryResponse(
            title=data.get("title", f"AI 生成: {req.query}"),
            content=data.get("content", req.query),
            words=data.get("words", []),
            explanation=data.get("explanation", "由大模型针对小学语文书写训练特别生成。"),
            recommended_grid=data.get("recommended_grid", "tian"),
            recommended_style=data.get("recommended_style", "trace"),
            is_fallback=False,
        )

    except Exception as e:
        # 网络超时、API Key 无效或解析失败时，无缝平滑回退到本地智能引擎
        fallback_res = _local_offline_query(
            query=req.query,
            grade=req.grade or "g2",
            publisher=req.publisher or "pep",
            semester=req.semester or "term2",
        )
        fallback_res.explanation += f"（注：在线大模型调用未成功 [{e}]，已自动无缝切换为本地智能词库）"
        return fallback_res
