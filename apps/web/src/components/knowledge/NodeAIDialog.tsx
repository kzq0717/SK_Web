import { useState, useEffect, useRef } from 'react'
import {
  fetchTopicDetail,
  TopicDetail,
  expandTopicWithAI,
  AIExpandResponse,
} from '../../api/taxonomy'
import './NodeAIDialog.css'

interface NodeAIDialogProps {
  topicId: string
  edition?: string
  isOpen: boolean
  onClose: () => void
  onSelectTopic?: (topicId: string) => void
}

interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  modelUsed?: string
  isFallback?: boolean
  isLoading?: boolean
}

export default function NodeAIDialog({
  topicId,
  edition = 'renjiao_math',
  isOpen,
  onClose,
  onSelectTopic,
}: NodeAIDialogProps) {
  const [detail, setDetail] = useState<TopicDetail | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(true)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [inputText, setInputText] = useState('')
  const [sending, setSending] = useState(false)
  const [copySuccessId, setCopySuccessId] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // Scroll to bottom on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  // Focus input when dialog opens
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 150)
    }
  }, [isOpen])

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  // Load detail & init messages when topicId changes
  useEffect(() => {
    if (!topicId || !isOpen) return

    let isMounted = true
    setLoadingDetail(true)

    fetchTopicDetail(topicId, edition)
      .then((data) => {
        if (!isMounted) return
        setDetail(data)
        setLoadingDetail(false)

        const stageLabel =
          data.stage === 'p' ? '小学' : data.stage === 'j' ? '初中' : '高中'
        const chapterLabel = data.edition_info?.chapter || data.chapter || ''

        // Reset conversation with tailored welcome
        setMessages([
          {
            id: 'welcome-' + data.id,
            role: 'assistant',
            content: `👋 **你好！我是【${data.name}】的知识图谱 AI 导师**。\n\n` +
              `* **学段年级**：${stageLabel} · ${data.grade}年级 · ${data.domain}\n` +
              `* **对应教材**：${data.edition_info.edition_label}（${chapterLabel || '对应章节'}）\n` +
              `* **图谱先修**：前置基石 **${data.prerequisites.length}** 项，后续延伸 **${data.dependents.length}** 项。\n\n` +
              `你可以直接在下方输入任何关于该知识点的疑问，或者点击下方的**快捷发问卡片**一键获取深度解析！`,
            timestamp: new Date(),
            modelUsed: '知识图谱智能导师',
          },
        ])
      })
      .catch((err) => {
        console.error('Failed to fetch topic detail for AI dialog', err)
        if (isMounted) setLoadingDetail(false)
      })

    return () => {
      isMounted = false
    }
  }, [topicId, edition, isOpen])

  if (!isOpen) return null

  // Send question to AI
  const handleSendMessage = async (
    textToSend: string,
    expandType: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom' = 'custom'
  ) => {
    const trimmed = textToSend.trim()
    if (!trimmed || sending) return

    const userMsgId = 'user-' + Date.now()
    const aiMsgId = 'ai-' + Date.now()

    // Append user message and loading AI bubble
    setMessages((prev) => [
      ...prev,
      {
        id: userMsgId,
        role: 'user',
        content: trimmed,
        timestamp: new Date(),
      },
      {
        id: aiMsgId,
        role: 'assistant',
        content: '',
        timestamp: new Date(),
        isLoading: true,
      },
    ])

    setInputText('')
    setSending(true)

    try {
      const res: AIExpandResponse = await expandTopicWithAI({
        topic_id: topicId,
        edition,
        expand_type: expandType,
        custom_prompt: trimmed,
      })

      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiMsgId
            ? {
                ...m,
                content: res.content,
                modelUsed: res.is_fallback ? '本地智能教研知识引擎' : res.model_used,
                isFallback: res.is_fallback,
                isLoading: false,
              }
            : m
        )
      )
    } catch (err: any) {
      console.error('AI ask error', err)
      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiMsgId
            ? {
                ...m,
                content: `⚠️ 生成回答时出现异常：${err?.message || '网络连接或服务异常'}，请稍后重试。`,
                isLoading: false,
              }
            : m
        )
      )
    } finally {
      setSending(false)
    }
  }

  // Preset quick ask
  const handleQuickPrompt = (
    title: string,
    prompt: string,
    type: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator'
  ) => {
    handleSendMessage(`【${title}】${prompt}`, type)
  }

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopySuccessId(id)
      setTimeout(() => setCopySuccessId(null), 2000)
    })
  }

  const handleClearHistory = () => {
    if (!detail) return
    const stageLabel =
      detail.stage === 'p' ? '小学' : detail.stage === 'j' ? '初中' : '高中'
    setMessages([
      {
        id: 'welcome-' + Date.now(),
        role: 'assistant',
        content: `已重置对话。当前核心节点：**【${detail.name}】**（${stageLabel} · ${detail.grade}年级 · ${detail.domain}）。请随时向我提问！`,
        timestamp: new Date(),
        modelUsed: '知识图谱智能导师',
      },
    ])
  }

  return (
    <div className="nad-overlay" onClick={onClose} role="dialog" aria-modal="true">
      <div className="nad-modal" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="nad-header">
          <div className="nad-header-left">
            <div className="nad-icon">🤖</div>
            <div className="nad-title-wrap">
              <div className="nad-title-row">
                <h3 className="nad-title">
                  {detail ? detail.name : '知识点 AI 互动问答'}
                </h3>
                {detail && (
                  <span className={`nad-stage-badge stage-${detail.stage}`}>
                    {detail.stage === 'p' ? '小学' : detail.stage === 'j' ? '初中' : '高中'}
                  </span>
                )}
                {detail && (
                  <span className="nad-grade-badge">
                    {detail.grade}年级 · {detail.domain}
                  </span>
                )}
              </div>
              <div className="nad-sub">
                {detail ? (
                  <span>
                    📖 {detail.edition_info.edition_label} ·{' '}
                    {detail.edition_info.chapter || detail.chapter}
                  </span>
                ) : (
                  <span>加载知识图谱信息中...</span>
                )}
              </div>
            </div>
          </div>

          <div className="nad-header-actions">
            <button
              type="button"
              className="nad-btn-icon"
              onClick={handleClearHistory}
              title="清空当前对话记录"
            >
              🔄 清空
            </button>
            <button
              type="button"
              className="nad-close-btn"
              onClick={onClose}
              title="关闭对话框 (Esc)"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Quick Context Bar */}
        {detail && (
          <div className="nad-context-strip">
            <div className="nad-cs-item">
              <span className="nad-cs-label">⬆️ 必要先修：</span>
              {detail.prerequisites.length === 0 ? (
                <span className="nad-cs-empty">无前置依赖（基础起点）</span>
              ) : (
                <div className="nad-cs-tags">
                  {detail.prerequisites.slice(0, 4).map((p) => (
                    <button
                      key={p.topic.id}
                      type="button"
                      className="nad-cs-pill prereq"
                      onClick={() => onSelectTopic && onSelectTopic(p.topic.id)}
                      title={`切换到先修知识点: ${p.topic.name}`}
                    >
                      {p.topic.name}
                    </button>
                  ))}
                  {detail.prerequisites.length > 4 && (
                    <span className="nad-cs-more">+{detail.prerequisites.length - 4}</span>
                  )}
                </div>
              )}
            </div>

            <div className="nad-cs-divider" />

            <div className="nad-cs-item">
              <span className="nad-cs-label">⬇️ 延伸应用：</span>
              {detail.dependents.length === 0 ? (
                <span className="nad-cs-empty">高阶综合应用</span>
              ) : (
                <div className="nad-cs-tags">
                  {detail.dependents.slice(0, 4).map((d) => (
                    <button
                      key={d.topic.id}
                      type="button"
                      className="nad-cs-pill dep"
                      onClick={() => onSelectTopic && onSelectTopic(d.topic.id)}
                      title={`切换到进阶知识点: ${d.topic.name}`}
                    >
                      {d.topic.name}
                    </button>
                  ))}
                  {detail.dependents.length > 4 && (
                    <span className="nad-cs-more">+{detail.dependents.length - 4}</span>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Quick Preset Prompts */}
        <div className="nad-quick-presets">
          <span className="nad-qp-label">⚡ 快捷发问：</span>
          <div className="nad-qp-list">
            <button
              type="button"
              className="nad-qp-btn"
              disabled={sending}
              onClick={() =>
                handleQuickPrompt(
                  '概念直观比喻',
                  `请用最生活化、形象具象的比喻讲透【${detail?.name || '此概念'}】的本质和解决的问题`,
                  'intuitive_explain'
                )
              }
            >
              🌟 概念生活比喻
            </button>
            <button
              type="button"
              className="nad-qp-btn"
              disabled={sending}
              onClick={() =>
                handleQuickPrompt(
                  '先修断层诊断',
                  `如果学生学不会【${detail?.name || '此知识点'}】，倒推最可能是哪些先修前置地基不牢固？如何诊断？`,
                  'prerequisite_analysis'
                )
              }
            >
              🧭 先修断层诊断
            </button>
            <button
              type="button"
              className="nad-qp-btn"
              disabled={sending}
              onClick={() =>
                handleQuickPrompt(
                  '考试避坑大招',
                  `【${detail?.name || '此知识点'}】在考试中最容易在哪些题型掉入陷阱被扣分？名师有什么避坑秘籍？`,
                  'exam_pitfalls'
                )
              }
            >
              ⚠️ 考试避坑大招
            </button>
            <button
              type="button"
              className="nad-qp-btn"
              disabled={sending}
              onClick={() =>
                handleQuickPrompt(
                  '变式出题测验',
                  `请围绕【${detail?.name || '此知识点'}】设计2道由浅入深的典型梯级变式测试题，并附答案与解析`,
                  'practice_generator'
                )
              }
            >
              📝 出两道测试题
            </button>
          </div>
        </div>

        {/* Chat History Flow */}
        <div className="nad-body">
          {loadingDetail && messages.length === 0 ? (
            <div className="nad-loading-wrap">
              <div className="kg-spinner" />
              <span>正在连线知识图谱 AI 导师...</span>
            </div>
          ) : (
            <div className="nad-messages-list">
              {messages.map((m) => (
                <div key={m.id} className={`nad-message-row ${m.role}`}>
                  <div className="nad-msg-avatar">
                    {m.role === 'assistant' ? '🤖' : '👤'}
                  </div>

                  <div className="nad-msg-bubble">
                    <div className="nad-msg-header">
                      <span className="nad-msg-sender">
                        {m.role === 'assistant' ? 'AI 导师' : '我'}
                      </span>
                      {m.modelUsed && (
                        <span className="nad-msg-model">{m.modelUsed}</span>
                      )}
                      <span className="nad-msg-time">
                        {m.timestamp.toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    </div>

                    <div className="nad-msg-content">
                      {m.isLoading ? (
                        <div className="nad-typing-indicator">
                          <span className="nad-dot" />
                          <span className="nad-dot" />
                          <span className="nad-dot" />
                          <span className="nad-typing-text">AI 导师正在结合图谱推理...</span>
                        </div>
                      ) : (
                        <div className="nad-markdown-body">{m.content}</div>
                      )}
                    </div>

                    {m.role === 'assistant' && !m.isLoading && m.content && (
                      <div className="nad-msg-actions">
                        <button
                          type="button"
                          className="nad-msg-copy-btn"
                          onClick={() => handleCopy(m.id, m.content)}
                        >
                          {copySuccessId === m.id ? '✓ 已复制' : '📋 复制回答'}
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Bar */}
        <div className="nad-footer">
          <div className="nad-input-box">
            <textarea
              ref={inputRef}
              rows={2}
              className="nad-textarea"
              placeholder={
                detail
                  ? `向 AI 导师提问关于【${detail.name}】的任何问题（按 Enter 发送，Shift+Enter 换行）...`
                  : '请输入关于知识点的问题...'
              }
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  handleSendMessage(inputText)
                }
              }}
              disabled={sending}
            />
            <button
              type="button"
              className="nad-send-btn"
              disabled={sending || !inputText.trim()}
              onClick={() => handleSendMessage(inputText)}
            >
              {sending ? (
                <span>思考中...</span>
              ) : (
                <>
                  <span>发送</span>
                  <span className="nad-send-icon">↵</span>
                </>
              )}
            </button>
          </div>
          <div className="nad-footer-tip">
            💡 提示：按 <strong>Enter</strong> 快速发送，<strong>Shift + Enter</strong> 换行。支持大模型实时多轮追问。
          </div>
        </div>
      </div>
    </div>
  )
}
