import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import {
  fetchCategories,
  fetchPosts,
  fetchPostDetail,
  createPost,
  fetchComments,
  createComment,
  toggleLikePost,
  CategoryOut,
  PostOut,
  CommentOut,
} from '../api/community'
import './CommunityPage.css'

export default function CommunityPage() {
  const navigate = useNavigate()
  const { isLoggedIn, openLoginModal } = useAuth()

  // 状态管理
  const [categories, setCategories] = useState<CategoryOut[]>([])
  const [selectedCat, setSelectedCat] = useState<string>('all')
  const [sortBy, setSortBy] = useState<string>('latest')
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [posts, setPosts] = useState<PostOut[]>([])
  const [loading, setLoading] = useState(false)
  const [toastMsg, setToastMsg] = useState('')

  // 详情弹窗
  const [activePost, setActivePost] = useState<PostOut | null>(null)
  const [comments, setComments] = useState<CommentOut[]>([])
  const [commentInput, setCommentInput] = useState('')
  const [commentSubmitting, setCommentSubmitting] = useState(false)

  // 发布帖子弹窗
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [newCat, setNewCat] = useState('motivation')
  const [newTitle, setNewTitle] = useState('')
  const [newTags, setNewTags] = useState('')
  const [newContent, setNewContent] = useState('')
  const [newLinkedResource, setNewLinkedResource] = useState('')
  const [publishing, setPublishing] = useState(false)

  const showToast = (msg: string) => {
    setToastMsg(msg)
    setTimeout(() => setToastMsg(''), 3000)
  }

  // 加载板块分类
  useEffect(() => {
    fetchCategories()
      .then(setCategories)
      .catch(() => {})
  }, [])

  // 加载帖子列表
  const loadPosts = () => {
    setLoading(true)
    fetchPosts({
      category: selectedCat,
      sort: sortBy,
      q: searchQuery || undefined,
    })
      .then((res) => setPosts(res.items))
      .catch(() => showToast('加载帖子列表失败'))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadPosts()
  }, [selectedCat, sortBy])

  // 打开帖子详情
  const handleOpenDetail = (postId: string) => {
    fetchPostDetail(postId)
      .then((p) => {
        setActivePost(p)
        // 加载评论
        fetchComments(postId).then(setComments).catch(() => {})
      })
      .catch(() => showToast('获取帖子详情失败'))
  }

  // 点赞 / 取消点赞
  const handleLike = async (e: React.MouseEvent, postId: string) => {
    e.stopPropagation()
    if (!isLoggedIn) {
      openLoginModal()
      showToast('请先登录后再进行点赞')
      return
    }
    try {
      const res = await toggleLikePost(postId)
      setPosts((prev) =>
        prev.map((p) => {
          if (p.post_id === postId) {
            return {
              ...p,
              is_liked_by_me: res.liked,
              likes_count: res.liked ? p.likes_count + 1 : Math.max(0, p.likes_count - 1),
            }
          }
          return p
        }),
      )
      if (activePost && activePost.post_id === postId) {
        setActivePost((prev) =>
          prev
            ? {
                ...prev,
                is_liked_by_me: res.liked,
                likes_count: res.liked ? prev.likes_count + 1 : Math.max(0, prev.likes_count - 1),
              }
            : null,
        )
      }
      showToast(res.liked ? '❤️ 点赞成功' : '已取消点赞')
    } catch {
      showToast('点赞操作失败')
    }
  }

  // 提交评论
  const handleAddComment = async () => {
    if (!isLoggedIn) {
      openLoginModal()
      showToast('请先登录后再发表评论')
      return
    }
    if (!activePost || !commentInput.trim()) return

    setCommentSubmitting(true)
    try {
      const c = await createComment(activePost.post_id, commentInput.trim())
      setComments((prev) => [...prev, c])
      setCommentInput('')
      // 增加主列表评论数
      setPosts((prev) =>
        prev.map((p) => (p.post_id === activePost.post_id ? { ...p, comments_count: p.comments_count + 1 } : p)),
      )
      showToast('💬 评论发表成功！')
    } catch (e: any) {
      showToast(e?.response?.data?.detail || '评论失败')
    } finally {
      setCommentSubmitting(false)
    }
  }

  // 发布新帖子
  const handleCreatePost = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!isLoggedIn) {
      openLoginModal()
      return
    }
    if (!newTitle.trim() || !newContent.trim()) {
      showToast('请完整填写标题和正文')
      return
    }

    setPublishing(true)
    try {
      const tagList = newTags
        .split(/[,， ]+/)
        .map((t) => t.trim())
        .filter(Boolean)
      const res = await createPost({
        category_code: newCat,
        title: newTitle.trim(),
        content: newContent.trim(),
        tags: tagList,
        linked_quiz_title: newLinkedResource.trim() || undefined,
        linked_quiz_id: newLinkedResource.trim() ? 'CUSTOM_ZITIE' : undefined,
      })

      setPosts((prev) => [res, ...prev])
      setCreateModalOpen(false)
      setNewTitle('')
      setNewContent('')
      setNewTags('')
      setNewLinkedResource('')
      showToast('🎉 心得分享发布成功！')
    } catch (e: any) {
      showToast(e?.response?.data?.detail || '发布失败')
    } finally {
      setPublishing(false)
    }
  }

  return (
    <div className="community-page">
      {/* 顶部宣传 Banner */}
      <section className="community-banner">
        <div className="banner-title-wrap">
          <span className="banner-icon">💬</span>
          <div>
            <div className="banner-title">
              家长伴学互助社区
              <span className="banner-badge">PARENT FORUM</span>
            </div>
            <div className="banner-sub">
              教育不是注满一桶水，而是点燃一把火 · 交流专注力培养、自驱力唤醒、自制字帖与重点试卷共享
            </div>
          </div>
        </div>

        <button
          type="button"
          className="btn-publish-post"
          onClick={() => {
            if (!isLoggedIn) {
              openLoginModal()
              showToast('请先登录后再发表心得')
            } else {
              setCreateModalOpen(true)
            }
          }}
        >
          ✏️ 分享心得 / 提问求助
        </button>
      </section>

      {/* 分类筛选与搜索工具条 */}
      <section className="community-filter-bar">
        <div className="cat-pill-group">
          <button
            type="button"
            className={`cat-pill ${selectedCat === 'all' ? 'active' : ''}`}
            onClick={() => setSelectedCat('all')}
          >
            🌟 全部讨论
          </button>
          {categories.map((c) => (
            <button
              key={c.code}
              type="button"
              className={`cat-pill ${selectedCat === c.code ? 'active' : ''}`}
              onClick={() => setSelectedCat(c.code)}
            >
              <span>{c.icon}</span>
              <span>{c.name}</span>
            </button>
          ))}
        </div>

        <div className="filter-right-group">
          <div className="sort-select-box">
            <button
              type="button"
              className={`sort-tab-btn ${sortBy === 'latest' ? 'active' : ''}`}
              onClick={() => setSortBy('latest')}
            >
              最新发布
            </button>
            <button
              type="button"
              className={`sort-tab-btn ${sortBy === 'hot' ? 'active' : ''}`}
              onClick={() => setSortBy('hot')}
            >
              最多互动
            </button>
            <button
              type="button"
              className={`sort-tab-btn ${sortBy === 'essence' ? 'active' : ''}`}
              onClick={() => setSortBy('essence')}
            >
              精华推荐
            </button>
          </div>

          <input
            type="text"
            className="community-search-input"
            placeholder="搜索讨论内容…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                loadPosts()
              }
            }}
          />
        </div>
      </section>

      {/* 主体布局：帖子流 + 侧边栏 */}
      <div className="community-layout">
        {/* 左栏：帖子流 */}
        <div className="posts-stream">
          {loading && (
            <div style={{ textAlign: 'center', padding: '60px', color: '#94a3b8' }}>
              正在加载社区讨论...
            </div>
          )}

          {!loading && posts.length === 0 && (
            <div style={{ textAlign: 'center', padding: '60px', color: '#64748b' }}>
              暂无匹配讨论，快来成为第一个分享心得的家长吧！
            </div>
          )}

          {!loading &&
            posts.map((p) => (
              <article
                key={p.post_id}
                className="post-card"
                onClick={() => handleOpenDetail(p.post_id)}
              >
                <div className="post-header">
                  <div className="post-author-box">
                    <img src={p.author.avatar_url} alt={p.author.nickname} className="post-author-avatar" />
                    <div>
                      <div className="post-author-name">{p.author.nickname}</div>
                      <span className="post-author-tag">🏷️ {p.author.role_tag}</span>
                    </div>
                  </div>
                  <span className="post-meta-time">
                    {new Date(p.created_at).toLocaleDateString('zh-CN')}
                  </span>
                </div>

                <div className="post-title-row">
                  {p.is_pinned && <span className="badge-pinned">📌 置顶</span>}
                  {p.is_essence && <span className="badge-essence">🏆 精华</span>}
                  <h3 className="post-title">{p.title}</h3>
                </div>

                <p className="post-summary">{p.summary}</p>

                {/* 若附带了字帖或题目集资源，显示一键导入练习小卡片 */}
                {p.linked_quiz_title && (
                  <div
                    className="post-linked-resource"
                    onClick={(e) => {
                      e.stopPropagation()
                      showToast('✨ 正在为您导入练习并在字帖工具中打开...')
                      setTimeout(() => navigate('/quiz'), 400)
                    }}
                  >
                    <div className="resource-desc">
                      <span>📥 附带练习：</span>
                      <strong style={{ color: '#fff' }}>{p.linked_quiz_title}</strong>
                    </div>
                    <button type="button" className="btn-import-quiz">
                      一键导入并打印 🖨️
                    </button>
                  </div>
                )}

                <div className="post-footer">
                  <div className="post-tags-list">
                    <span className="post-tag-pill" style={{ color: 'var(--neon)' }}>
                      #{p.category_name}
                    </span>
                    {p.tags.map((t) => (
                      <span key={t} className="post-tag-pill">
                        #{t}
                      </span>
                    ))}
                  </div>

                  <div className="post-stats-group">
                    <button
                      type="button"
                      className={`stat-action-btn ${p.is_liked_by_me ? 'liked' : ''}`}
                      onClick={(e) => handleLike(e, p.post_id)}
                    >
                      {p.is_liked_by_me ? '❤️' : '🤍'} {p.likes_count}
                    </button>
                    <span>💬 {p.comments_count}</span>
                    <span>👁️ {p.views_count}</span>
                  </div>
                </div>
              </article>
            ))}
        </div>

        {/* 右栏：侧边栏推荐 */}
        <aside className="community-sidebar">
          {/* 社区活跃达人榜 */}
          <div className="side-widget">
            <div className="side-widget-title">
              <span>🏆 社区伴学榜样</span>
            </div>
            <div className="expert-list">
              <div className="expert-item">
                <img
                  src="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_01"
                  alt="辰辰妈妈"
                  className="expert-avatar"
                />
                <div>
                  <div className="expert-name">辰辰妈妈</div>
                  <div className="expert-bio">二年级家长 · 专注力打卡践行者</div>
                </div>
              </div>
              <div className="expert-item">
                <img
                  src="https://api.dicebear.com/7.x/bottts/svg?seed=USR_SEED_02"
                  alt="林老师"
                  className="expert-avatar"
                />
                <div>
                  <div className="expert-name">林老师</div>
                  <div className="expert-bio">特级语文教师 · 二十年一线教研</div>
                </div>
              </div>
              <div className="expert-item">
                <img
                  src="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_03"
                  alt="浩浩爸爸"
                  className="expert-avatar"
                />
                <div>
                  <div className="expert-name">浩浩爸爸</div>
                  <div className="expert-bio">一年级家长 · 趣味口算思维训练</div>
                </div>
              </div>
            </div>
          </div>

          {/* 每日科学伴学小贴士 */}
          <div className="side-widget">
            <div className="side-widget-title">
              <span>💡 今日伴学小贴士</span>
            </div>
            <div className="tip-box">
              “低年级孩子注意力集中时间通常为 15~20 分钟。比起一次性要求完成整张大试卷，将作业切分成 2~3 个短平快的小目标，并配以具体及时的肯定，能更快唤醒孩子的学习自驱力。”
            </div>
          </div>

          {/* 社区公约 */}
          <div className="side-widget" style={{ fontSize: '12px', color: '#64748b', lineHeight: 1.6 }}>
            <div className="side-widget-title" style={{ fontSize: '13px' }}>
              <span>📜 社区交流公约</span>
            </div>
            <p>1. 友好交流，分享真实的陪伴心得；</p>
            <p>2. 鼓励原创自制字帖、精选习题与解题技巧；</p>
            <p>3. 保护未成年人隐私，请勿上传真实姓名与个人敏感信息。</p>
          </div>
        </aside>
      </div>

      {/* 帖子详情弹窗 */}
      {activePost && (
        <div className="post-detail-backdrop" onClick={() => setActivePost(null)}>
          <div className="post-detail-dialog" onClick={(e) => e.stopPropagation()}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '18px 28px',
                borderBottom: '1px solid rgba(255,255,255,0.08)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <span className="post-tag-pill" style={{ color: 'var(--neon)' }}>
                  {activePost.category_name}
                </span>
                <span style={{ fontSize: '12px', color: '#64748b' }}>
                  {new Date(activePost.created_at).toLocaleString('zh-CN')}
                </span>
              </div>
              <button
                type="button"
                className="auth-close-btn"
                style={{ position: 'static' }}
                onClick={() => setActivePost(null)}
              >
                ✕
              </button>
            </div>

            <div className="post-detail-body">
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <img
                  src={activePost.author.avatar_url}
                  alt={activePost.author.nickname}
                  className="post-author-avatar"
                />
                <div>
                  <div style={{ fontSize: '15px', fontWeight: 600, color: '#fff' }}>
                    {activePost.author.nickname}
                  </div>
                  <span className="post-author-tag">🏷️ {activePost.author.role_tag}</span>
                </div>
              </div>

              <h2 style={{ fontSize: '20px', fontWeight: 700, color: '#fff', lineHeight: 1.4 }}>
                {activePost.title}
              </h2>

              <div className="post-detail-content">{activePost.content}</div>

              {activePost.linked_quiz_title && (
                <div
                  className="post-linked-resource"
                  onClick={() => {
                    showToast('✨ 正在为您导入练习并在字帖工具中打开...')
                    setTimeout(() => navigate('/quiz'), 400)
                  }}
                >
                  <div className="resource-desc">
                    <span>📥 附带练习：</span>
                    <strong style={{ color: '#fff' }}>{activePost.linked_quiz_title}</strong>
                  </div>
                  <button type="button" className="btn-import-quiz">
                    一键导入并打印 🖨️
                  </button>
                </div>
              )}

              {/* 点赞按钮 */}
              <div style={{ display: 'flex', justifyContent: 'center', margin: '10px 0' }}>
                <button
                  type="button"
                  className={`btn-tool ${activePost.is_liked_by_me ? 'primary' : ''}`}
                  style={{ borderRadius: '30px', padding: '8px 24px' }}
                  onClick={(e) => handleLike(e, activePost.post_id)}
                >
                  {activePost.is_liked_by_me ? '❤️ 已点赞' : '🤍 给心得点赞'} ({activePost.likes_count})
                </button>
              </div>

              {/* 评论区 */}
              <div className="comments-section">
                <h4 style={{ fontSize: '15px', fontWeight: 600, color: '#fff' }}>
                  💬 互动评论 ({comments.length})
                </h4>

                <div className="comment-input-wrap">
                  <textarea
                    className="comment-textarea"
                    placeholder={isLoggedIn ? '发表您的伴学看法或心得…' : '请先登录后参与评论讨论…'}
                    value={commentInput}
                    onChange={(e) => setCommentInput(e.target.value)}
                    disabled={!isLoggedIn}
                  />
                  <button
                    type="button"
                    className="btn-comment-submit"
                    onClick={handleAddComment}
                    disabled={commentSubmitting}
                  >
                    {isLoggedIn ? (commentSubmitting ? '发送中…' : '发表评论') : '点击登录'}
                  </button>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {comments.map((c) => (
                    <div key={c.comment_id} className="comment-item">
                      <div className="comment-author-row">
                        <div className="comment-author-info">
                          <img
                            src={c.author.avatar_url}
                            alt={c.author.nickname}
                            className="comment-author-avatar"
                          />
                          <span style={{ fontSize: '13px', fontWeight: 600, color: '#fff' }}>
                            {c.author.nickname}
                          </span>
                          <span className="post-author-tag" style={{ fontSize: '10px' }}>
                            {c.author.role_tag}
                          </span>
                        </div>
                        <span style={{ fontSize: '11px', color: '#64748b' }}>
                          {new Date(c.created_at).toLocaleDateString('zh-CN')}
                        </span>
                      </div>
                      <div className="comment-text">{c.content}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 发布新帖子弹窗 */}
      {createModalOpen && (
        <div className="post-detail-backdrop" onClick={() => setCreateModalOpen(false)}>
          <div className="post-detail-dialog" onClick={(e) => e.stopPropagation()}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '18px 24px',
                borderBottom: '1px solid rgba(255,255,255,0.08)',
              }}
            >
              <h3 style={{ fontSize: '17px', fontWeight: 700, color: '#fff' }}>✏️ 分享伴学心得 / 提问</h3>
              <button
                type="button"
                className="auth-close-btn"
                style={{ position: 'static' }}
                onClick={() => setCreateModalOpen(false)}
              >
                ✕
              </button>
            </div>

            <form
              className="post-detail-body"
              style={{ gap: '14px' }}
              onSubmit={handleCreatePost}
            >
              <div>
                <label className="auth-label">选择讨论板块</label>
                <select
                  className="auth-input"
                  style={{ marginTop: '4px' }}
                  value={newCat}
                  onChange={(e) => setNewCat(e.target.value)}
                >
                  {categories.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.icon} {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="auth-label">帖子标题</label>
                <input
                  type="text"
                  className="auth-input"
                  style={{ marginTop: '4px' }}
                  placeholder="简洁有吸引力的标题（如：二年级口算打卡实战经验分享）"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  maxLength={100}
                />
              </div>

              <div>
                <label className="auth-label">分类标签 (以逗号隔开)</label>
                <input
                  type="text"
                  className="auth-input"
                  style={{ marginTop: '4px' }}
                  placeholder="例: 专注力, 口算习惯, 错题集"
                  value={newTags}
                  onChange={(e) => setNewTags(e.target.value)}
                />
              </div>

              <div>
                <label className="auth-label">附带推荐的字帖或题目集 (选填)</label>
                <input
                  type="text"
                  className="auth-input"
                  style={{ marginTop: '4px' }}
                  placeholder="例: 人教版二年级下册必识字字帖"
                  value={newLinkedResource}
                  onChange={(e) => setNewLinkedResource(e.target.value)}
                />
              </div>

              <div>
                <label className="auth-label">分享心得正文内容</label>
                <textarea
                  className="auth-input"
                  style={{ marginTop: '4px', height: '160px', resize: 'vertical' }}
                  placeholder="写下您的经验心得、给其他家长的避坑建议、或遇到的具体疑难问题…"
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '10px' }}>
                <button
                  type="button"
                  className="btn-tool"
                  onClick={() => setCreateModalOpen(false)}
                >
                  取消
                </button>
                <button
                  type="submit"
                  className="btn-publish-post"
                  style={{ borderRadius: '8px', padding: '10px 20px' }}
                  disabled={publishing}
                >
                  {publishing ? '发布中…' : '立即公开发布'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 提示消息 */}
      {toastMsg && (
        <div
          style={{
            position: 'fixed',
            bottom: '24px',
            left: '50%',
            transform: 'translateX(-50%)',
            background: 'rgba(15, 23, 42, 0.92)',
            border: '1px solid var(--neon)',
            boxShadow: '0 8px 30px rgba(0, 240, 255, 0.35)',
            color: '#fff',
            padding: '10px 20px',
            borderRadius: '30px',
            fontSize: '13px',
            fontWeight: 600,
            zIndex: 99999,
          }}
        >
          {toastMsg}
        </div>
      )}
    </div>
  )
}
