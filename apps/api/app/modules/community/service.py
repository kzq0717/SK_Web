from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.community.models import (
    CommunityCategory,
    CommunityPost,
    CommunityComment,
    CommunityPostLike,
)
from app.modules.community.schemas import (
    AuthorInfo,
    CategoryOut,
    CommentOut,
    PostCreate,
    PostListResponse,
    PostOut,
)

DEFAULT_CATEGORIES = [
    {
        "code": "motivation",
        "name": "学习动力与自驱力",
        "icon": "🔥",
        "description": "专注力培养、自驱力唤醒与防拖延实战技巧",
        "sort_order": 1,
    },
    {
        "code": "experience",
        "name": "伴学心得与习惯",
        "icon": "💡",
        "description": "每天10分钟习惯养成、亲子沟通与科学伴学法",
        "sort_order": 2,
    },
    {
        "code": "resources",
        "name": "字帖好物与好卷",
        "icon": "📚",
        "description": "自制打印字帖推荐、必读好书与重点口算卷共享",
        "sort_order": 3,
    },
    {
        "code": "homework_help",
        "name": "错题答疑与求助",
        "icon": "❓",
        "description": "疑难算术、古诗成语辨析与家庭作业互助解答",
        "sort_order": 4,
    },
    {
        "code": "general",
        "name": "家长茶话会",
        "icon": "☕",
        "description": "育儿心路、吐槽减压、自由交流闲聊",
        "sort_order": 5,
    },
]


def init_community_data(db: Session) -> None:
    """初始化板块与精选种子帖子，确保社区开箱即用且氛围浓厚"""
    # 1. 初始化分类
    existing_codes = set(db.execute(select(CommunityCategory.code)).scalars().all())
    for cat in DEFAULT_CATEGORIES:
        if cat["code"] not in existing_codes:
            db.add(CommunityCategory(**cat))
    db.commit()

    # 2. 若帖子表为空，创建高价值种子讨论
    posts_count = db.execute(select(func.count(CommunityPost.id))).scalar() or 0
    if posts_count == 0:
        # 创建种子作者
        author1 = User(
            user_id="USR_SEED_01",
            nickname="辰辰妈妈",
            phone="13800008888",
            avatar_url="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_01",
            role_tag="二年级家长",
            bio="专注激发孩子内驱力，陪伴孩子快乐学习成长 🌱",
        )
        author2 = User(
            user_id="USR_SEED_02",
            nickname="林老师",
            phone="13800006666",
            avatar_url="https://api.dicebear.com/7.x/bottts/svg?seed=USR_SEED_02",
            role_tag="特级语文教师",
            bio="二十年小学语文一线教研经验，书法与古诗词爱好者 📜",
        )
        author3 = User(
            user_id="USR_SEED_03",
            nickname="浩浩爸爸",
            phone="13900009999",
            avatar_url="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_03",
            role_tag="一年级家长",
            bio="理科老爸，倡导趣味数学与逻辑思维训练 🧮",
        )
        db.add_all([author1, author2, author3])
        db.commit()

        # 精选帖子 1: 学习动力与番茄钟
        p1 = CommunityPost(
            post_id="PST_SEED_01",
            user_id=author1.user_id,
            category_code="motivation",
            title="【精选干货】从写作业拖拉到主动打卡：我是如何用「10分钟口算番茄钟」改变二年级儿子的",
            content="""以前每天晚上陪孩子写作业，简直是鸡飞狗跳。孩子磨蹭、咬笔头、上厕所，一张简单的口算卷子能耗上一个半小时。

后来我和几位资深老师请教，做了一次彻底的**「微习惯变革」**，分享给大家3个核心法则：

### 1. 拆解大任务为“无痛小挑战”
不要一次性扔给孩子一张大卷子，而是利用本平台的**题目练习工具**，每次只生成 **15~20 道精选口算**。告诉孩子：“就做 5 分钟，做完立即休息吃水果”。孩子的心理抗拒一下子减少了 80%！

### 2. 引入可视化计时沙漏与积分卡
买一个 10 分钟彩色小沙漏，让孩子亲眼看到时间的流逝。如果能在沙漏漏完前准确完成，奖励一枚“思维星星”。积攒 10 枚可以兑换周末一次博物馆或户外露营。

### 3. 先做拿手的，建立即时正反馈
低年级孩子注意力容易涣散，先从最基础的加减法热身，一旦体验到“全对”的成就感，大脑分泌多巴胺，再进入生字练字或应用题就顺畅多了！

大家平时陪孩子写作业有什么破局好招吗？欢迎一起交流！""",
            summary="解决孩子写作业磨蹭拖延的三大法则：拆解微任务、可视化计时沙漏与即时正反馈机制实战分享。",
            tags="学习动力,专注力训练,口算打卡,低年级",
            likes_count=36,
            comments_count=8,
            views_count=320,
            is_pinned=True,
            is_essence=True,
        )

        # 精选帖子 2: 字帖分享
        p2 = CommunityPost(
            post_id="PST_SEED_02",
            user_id=author2.user_id,
            category_code="resources",
            title="【字帖分享】整理的人教版二年级下册重点必写生字楷体田字格字帖，附配套练习",
            content="""各位家长好！很多家长反馈孩子写字结构不稳，字迹偏大或偏小。

我根据教育部统编版二年级教材，整理了一份**《春季重点生字与高频词语字帖》**：
- 包含词语：春眠不觉晓、处处闻啼鸟、柳绿花红、万物复苏、莺歌燕舞
- 排版推荐：米字格 / 田字格，配规范楷体，开启描红引导。

大家可以直接点击下方的 **「📥 一键导入字帖练习」**，系统会自动把这套精选词库装载到本站的字帖生成器中，可以直接连打或导出 PDF！""",
            summary="一线名师整理的二年级重点生字田字格字帖，支持一键载入平台练习打印。",
            tags="语文字帖,名师推荐,课本生字,楷体练字",
            linked_quiz_id="DEMO_ZITIE_SPRING",
            linked_quiz_title="人教版二年级春季重点生字练字帖",
            likes_count=52,
            comments_count=12,
            views_count=480,
            is_pinned=False,
            is_essence=True,
        )

        # 精选帖子 3: 错题求助
        p3 = CommunityPost(
            post_id="PST_SEED_03",
            user_id=author3.user_id,
            category_code="homework_help",
            title="【错题探讨】二年级进位加法与退位减法，孩子老是忘了进位标记，大家有啥口诀？",
            content="""我家小男孩现在做百以内加减混合运算，竖式算得挺快，但是一遇到连续进位（比如 38 + 47），经常在个位算出 15 后，十位数直接算成 3+4=7，忘记把进上来的 1 加上去。

大家有什么形象生动的打油诗或者小比喻，能让小男生牢牢记住“进位的小红帽”吗？在线蹲一个好方法！""",
            summary="孩子算进退位竖式经常忘记标记和累计进位，求助各位有经验的家长与老师。",
            tags="数学口算,竖式进位,错题突破,求助答疑",
            likes_count=18,
            comments_count=15,
            views_count=210,
            is_pinned=False,
            is_essence=False,
        )

        db.add_all([p1, p2, p3])
        db.commit()

        # 增加几条温馨评论
        c1 = CommunityComment(
            comment_id="CMT_SEED_01",
            post_id=p3.post_id,
            user_id=author2.user_id,
            content="浩浩爸爸好！我们在教学中常用一个小口诀：『个位满十向前进，头上戴顶小红帽；十位相加别眼花，小红帽子要算到』。让孩子用红笔在十位右下角点一个小红点，视觉刺激很管用！",
            likes_count=12,
        )
        c2 = CommunityComment(
            comment_id="CMT_SEED_02",
            post_id=p1.post_id,
            user_id=author3.user_id,
            content="太有共鸣了！我们之前也是一坐两小时，用沙漏法试了两天，孩子觉得像玩通关游戏一样，做完特别有成就感！",
            likes_count=7,
        )
        db.add_all([c1, c2])
        db.commit()


def get_categories(db: Session) -> list[CategoryOut]:
    cats = db.execute(select(CommunityCategory).order_by(CommunityCategory.sort_order)).scalars().all()
    # 统计每个板块的帖子数
    counts = dict(
        db.execute(
            select(CommunityPost.category_code, func.count(CommunityPost.id)).group_by(CommunityPost.category_code)
        ).all()
    )

    return [
        CategoryOut(
            code=c.code,
            name=c.name,
            icon=c.icon,
            description=c.description,
            posts_count=counts.get(c.code, 0),
        )
        for c in cats
    ]


def _build_author_info(u: User | None) -> AuthorInfo:
    if not u:
        return AuthorInfo(
            user_id="USR_UNKNOWN",
            nickname="伴学家长",
            avatar_url="https://api.dicebear.com/7.x/bottts/svg?seed=guest",
            role_tag="热心家长",
        )
    return AuthorInfo(
        user_id=u.user_id,
        nickname=u.nickname,
        avatar_url=u.avatar_url or f"https://api.dicebear.com/7.x/adventurer/svg?seed={u.user_id}",
        role_tag=u.role_tag,
    )


def list_posts(
    db: Session,
    category_code: str | None = None,
    sort_by: str = "latest",  # latest | hot | essence
    search: str | None = None,
    current_user_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> PostListResponse:
    # 保证种子数据存在
    init_community_data(db)

    stmt = select(CommunityPost)
    if category_code and category_code != "all":
        stmt = stmt.where(CommunityPost.category_code == category_code)

    if search:
        kw = f"%{search.strip()}%"
        stmt = stmt.where(or_(CommunityPost.title.like(kw), CommunityPost.content.like(kw)))

    if sort_by == "hot":
        stmt = stmt.order_by(desc(CommunityPost.likes_count + CommunityPost.comments_count * 2))
    elif sort_by == "essence":
        stmt = stmt.where(CommunityPost.is_essence == True).order_by(desc(CommunityPost.created_at))
    else:
        # 优先置顶，再按时间倒序
        stmt = stmt.order_by(desc(CommunityPost.is_pinned), desc(CommunityPost.created_at))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar() or 0
    posts = db.execute(stmt.offset(offset).limit(limit)).scalars().all()

    # 预加载作者
    user_ids = list(set(p.user_id for p in posts))
    user_map = {}
    if user_ids:
        users = db.execute(select(User).where(User.user_id.in_(user_ids))).scalars().all()
        user_map = {u.user_id: u for u in users}

    # 预加载分类
    cat_map = {c.code: c.name for c in db.execute(select(CommunityCategory)).scalars().all()}

    # 预加载当前用户的点赞状态
    liked_post_ids = set()
    if current_user_id:
        p_ids = [p.post_id for p in posts]
        if p_ids:
            liked_post_ids = set(
                db.execute(
                    select(CommunityPostLike.post_id).where(
                        CommunityPostLike.user_id == current_user_id,
                        CommunityPostLike.post_id.in_(p_ids),
                    )
                ).scalars().all()
            )

    items = []
    for p in posts:
        tags_list = [t.strip() for t in (p.tags or "").split(",") if t.strip()]
        items.append(
            PostOut(
                post_id=p.post_id,
                category_code=p.category_code,
                category_name=cat_map.get(p.category_code, "综合交流"),
                title=p.title,
                content=p.content,
                summary=p.summary or (p.content[:100] + "..."),
                tags=tags_list,
                linked_quiz_id=p.linked_quiz_id,
                linked_quiz_title=p.linked_quiz_title,
                likes_count=p.likes_count,
                comments_count=p.comments_count,
                views_count=p.views_count,
                is_pinned=p.is_pinned,
                is_essence=p.is_essence,
                created_at=p.created_at,
                author=_build_author_info(user_map.get(p.user_id)),
                is_liked_by_me=p.post_id in liked_post_ids,
            )
        )

    return PostListResponse(total=total, items=items)


def get_post_detail(db: Session, post_id: str, current_user_id: str | None = None) -> Optional[PostOut]:
    stmt = select(CommunityPost).where(CommunityPost.post_id == post_id)
    p = db.execute(stmt).scalars().first()
    if not p:
        return None

    # 增加浏览量
    p.views_count += 1
    db.commit()

    user = db.execute(select(User).where(User.user_id == p.user_id)).scalars().first()
    cat = db.get(CommunityCategory, p.category_code)

    is_liked = False
    if current_user_id:
        is_liked = bool(
            db.execute(
                select(CommunityPostLike).where(
                    CommunityPostLike.post_id == post_id,
                    CommunityPostLike.user_id == current_user_id,
                )
            ).scalars().first()
        )

    tags_list = [t.strip() for t in (p.tags or "").split(",") if t.strip()]
    return PostOut(
        post_id=p.post_id,
        category_code=p.category_code,
        category_name=cat.name if cat else "综合交流",
        title=p.title,
        content=p.content,
        summary=p.summary or (p.content[:100] + "..."),
        tags=tags_list,
        linked_quiz_id=p.linked_quiz_id,
        linked_quiz_title=p.linked_quiz_title,
        likes_count=p.likes_count,
        comments_count=p.comments_count,
        views_count=p.views_count,
        is_pinned=p.is_pinned,
        is_essence=p.is_essence,
        created_at=p.created_at,
        author=_build_author_info(user),
        is_liked_by_me=is_liked,
    )


def create_post(db: Session, user_id: str, data: PostCreate) -> PostOut:
    post_id = "PST_" + uuid.uuid4().hex[:14].upper()
    tags_str = ",".join(data.tags or [])
    summary = data.content[:140].replace("\n", " ").strip()

    post = CommunityPost(
        post_id=post_id,
        user_id=user_id,
        category_code=data.category_code,
        title=data.title.strip(),
        content=data.content.strip(),
        summary=summary,
        tags=tags_str,
        linked_quiz_id=data.linked_quiz_id,
        linked_quiz_title=data.linked_quiz_title,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    return get_post_detail(db, post_id, user_id)  # type: ignore


def list_comments(db: Session, post_id: str) -> list[CommentOut]:
    stmt = (
        select(CommunityComment)
        .where(CommunityComment.post_id == post_id)
        .order_by(CommunityComment.created_at.asc())
    )
    comments = db.execute(stmt).scalars().all()
    user_ids = list(set(c.user_id for c in comments))
    user_map = {}
    if user_ids:
        users = db.execute(select(User).where(User.user_id.in_(user_ids))).scalars().all()
        user_map = {u.user_id: u for u in users}

    return [
        CommentOut(
            comment_id=c.comment_id,
            post_id=c.post_id,
            content=c.content,
            likes_count=c.likes_count,
            created_at=c.created_at,
            author=_build_author_info(user_map.get(c.user_id)),
        )
        for c in comments
    ]


def create_comment(db: Session, user_id: str, post_id: str, content: str) -> CommentOut:
    post = db.execute(select(CommunityPost).where(CommunityPost.post_id == post_id)).scalars().first()
    if not post:
        raise ValueError("帖子不存在")

    comment_id = "CMT_" + uuid.uuid4().hex[:14].upper()
    comment = CommunityComment(
        comment_id=comment_id,
        post_id=post_id,
        user_id=user_id,
        content=content.strip(),
    )
    db.add(comment)
    post.comments_count += 1
    db.commit()
    db.refresh(comment)

    user = db.execute(select(User).where(User.user_id == user_id)).scalars().first()
    return CommentOut(
        comment_id=comment.comment_id,
        post_id=comment.post_id,
        content=comment.content,
        likes_count=comment.likes_count,
        created_at=comment.created_at,
        author=_build_author_info(user),
    )


def toggle_like(db: Session, user_id: str, post_id: str) -> bool:
    post = db.execute(select(CommunityPost).where(CommunityPost.post_id == post_id)).scalars().first()
    if not post:
        raise ValueError("帖子不存在")

    stmt = select(CommunityPostLike).where(
        CommunityPostLike.post_id == post_id,
        CommunityPostLike.user_id == user_id,
    )
    like = db.execute(stmt).scalars().first()
    if like:
        db.delete(like)
        post.likes_count = max(0, post.likes_count - 1)
        db.commit()
        return False
    else:
        new_like = CommunityPostLike(post_id=post_id, user_id=user_id)
        db.add(new_like)
        post.likes_count += 1
        db.commit()
        return True
