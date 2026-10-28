import { useState, useEffect, useRef } from 'react'
import {
  fetchTopicDetail,
  TopicDetail,
  expandTopicWithAI,
  AIExpandResponse,
} from '../../api/taxonomy'
import './NodeAICallout.css'

interface NodeAICalloutProps {
  topicId: string
  edition?: string
  position: { x: number; y: number }
  containerWidth: number
  containerHeight: number
  onClose: () => void
  onTraceUp?: (topicId: string) => void
  onExtendDown?: (topicId: string) => void
  onSetCenter?: (topicId: string) => void
}

interface CalloutMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  modelUsed?: string
  isLoading?: boolean
}

export default function NodeAICallout({
  topicId,
  edition = 'renjiao_math',
  position,
  containerWidth,
  containerHeight,
  onClose,
  onTraceUp,
  onExtendDown,
  onSetCenter,
}: NodeAICalloutProps) {
  const [detail, setDetail] = useState<TopicDetail | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(true)
  const [messages, setMessages] = useState<CalloutMessage[]>([])
  const [inputText, setInputText] = useState('')
  const [sending, setSending] = useState(false)
  const [copySuccessId, setCopySuccessId] = useState<string | null>(null)

  const calloutRef = useRef<HTMLDivElement>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  // Scroll to bottom on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  // Load detail & init welcome message
  useEffect(() => {
    if (!topicId) return
    let isMounted = true
    setLoadingDetail(true)

    fetchTopicDetail(topicId, edition)
      .then((data) => {
        if (!isMounted) return
        setDetail(data)
        setLoadingDetail(false)

        const stageLabel =
          data.stage === 'p' ? '小学' : data.stage === 'j' ? '初中' : '高中'

        setMessages([
          {
            id: 'welcome-' + data.id,
            role: 'assistant',
            content: `👋 **已选定【${data.name}】**（${stageLabel} · ${data.grade}年级 · ${data.domain}）\n\n` +
              `* 先修基础：**${data.prerequisites.length}** 项 | 进阶支撑：**${data.dependents.length}** 项\n\n` +
              `点击下方快捷卡片或直接输入问题，我来为您解答！`,
            timestamp: new Date(),
            modelUsed: '知识图谱智能导师',
          },
        ])
      })
      .catch((err) => {
        console.error('Failed to load topic detail for AI callout', err)
        if (isMounted) setLoadingDetail(false)
      })

    return () => {
      isMounted = false
    }
  }, [topicId, edition])

  // Calculate position: preferably right of node, clamped to container
  const calloutWidth = 380
  const calloutHeight = 440

  let left = position.x + 65
  let placeOnLeft = false

  if (left + calloutWidth > containerWidth - 16) {
    // Try to place to the left of node
    const candidateLeft = position.x - 65 - calloutWidth
    if (candidateLeft > 16) {
      left = candidateLeft
      placeOnLeft = true
    } else {
      // Pin to right edge
      left = Math.max(16, containerWidth - calloutWidth - 16)
    }
  }

  const top = Math.max(
    12,
    Math.min(containerHeight - calloutHeight - 16, position.y - 80)
  )

  const handleSendMessage = async (
    textToSend: string,
    expandType: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom' = 'custom'
  ) => {
    const trimmed = textToSend.trim()
    if (!trimmed || sending) return

    const userMsgId = 'user-' + Date.now()
    const aiMsgId = 'ai-' + Date.now()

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
                modelUsed: res.is_fallback ? '本地智能教研引擎' : res.model_used,
                isLoading: false,
              }
            : m
        )
      )
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiMsgId
            ? {
                ...m,
                content: `⚠️ 生成回答失败：${err?.message || '网络连接异常'}`,
                isLoading: false,
              }
            : m
        )
      )
    } finally {
      setSending(false)
    }
  }

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopySuccessId(id)
      setTimeout(() => setCopySuccessId(null), 2000)
    })
  }

  return (
    <div
      ref={calloutRef}
      className={`nac-callout ${placeOnLeft ? 'placement-left' : 'placement-right'}`}
      style={{
        left: `${left}px`,
        top: `${top}px`,
        width: `${calloutWidth}px`,
      }}
      onClick={(e) => e.stopPropagation()}
    >
      {/* Header */}
      <div className="nac-header">
        <div className="nac-title-wrap">
          <span className="nac-icon">🤖</span>
          <div className="nac-info">
            <div className="nac-title-row">
              <span className="nac-title" title={detail?.name || '知识点'}>
                {detail ? detail.name : 'AI 导师'}
              </span>
              {detail && (
                <span className={`nac-stage stage-${detail.stage}`}>
                  {detail.stage === 'p' ? '小学' : detail.stage === 'j' ? '初中' : '高中'}
                </span>
              )}
            </div>
            <div className="nac-sub">
              {detail ? `${detail.grade}年级 · ${detail.domain}` : '加载中...'}
            </div>
          </div>
        </div>

        <button
          type="button"
          className="nac-close-btn"
          onClick={onClose}
          title="关闭 AI 提问标注框"
        >
          ✕
        </button>
      </div>

      {/* Node Quick Action Bar */}
      <div className="nac-actions-bar">
        {onTraceUp && (
          <button
            type="button"
            className="nac-act-btn"
            onClick={() => onTraceUp(topicId)}
            title="以当前节点为中心，向上追溯1层先修地基"
          >
            ⬆️ 向上追溯(1层)
          </button>
        )}
        {onExtendDown && (
          <button
            type="button"
            className="nac-act-btn"
            onClick={() => onExtendDown(topicId)}
            title="以当前节点为中心，向下延伸1层进阶应用"
          >
            ⬇️ 向下延伸(1层)
          </button>
        )}
        {onSetCenter && (
          <button
            type="button"
            className="nac-act-btn highlight"
            onClick={() => onSetCenter(topicId)}
            title="设为图谱核心节点并双向展开"
          >
            🎯 设为中心
          </button>
        )}
      </div>

      {/* Preset Quick Chips */}
      <div className="nac-presets">
        <button
          type="button"
          className="nac-chip"
          disabled={sending}
          onClick={() =>
            handleSendMessage(
              `请用最通俗直观的生活比喻讲透【${detail?.name || '此概念'}】`,
              'intuitive_explain'
            )
          }
        >
          🌟 概念比喻
        </button>
        <button
          type="button"
          className="nac-chip"
          disabled={sending}
          onClick={() =>
            handleSendMessage(
              `如果学不会【${detail?.name || '此知识点'}】，倒推最可能是哪些先修地基没打牢？`,
              'prerequisite_analysis'
            )
          }
        >
          🧭 先修诊断
        </button>
        <button
          type="button"
          className="nac-chip"
          disabled={sending}
          onClick={() =>
            handleSendMessage(
              `【${detail?.name || '此知识点'}】在考试中最容易在什么地方掉进陷阱被扣分？`,
              'exam_pitfalls'
            )
          }
        >
          ⚠️ 考试避坑
        </button>
        <button
          type="button"
          className="nac-chip"
          disabled={sending}
          onClick={() =>
            handleSendMessage(
              `请围绕【${detail?.name || '此知识点'}】出2道典型变式测试题，并附解析`,
              'practice_generator'
            )
          }
        >
          📝 出测试题
        </button>
      </div>

      {/* Chat Messages Flow */}
      <div className="nac-body">
        {loadingDetail && messages.length === 0 ? (
          <div className="nac-loading">
            <div className="kg-spinner" />
            <span>连线知识导师中...</span>
          </div>
        ) : (
          <div className="nac-msgs">
            {messages.map((m) => (
              <div key={m.id} className={`nac-msg-item ${m.role}`}>
                <div className="nac-msg-header">
                  <span className="nac-msg-role">
                    {m.role === 'assistant' ? '🤖 AI 导师' : '👤 我'}
                  </span>
                  {m.modelUsed && (
                    <span className="nac-msg-model">{m.modelUsed}</span>
                  )}
                  {m.role === 'assistant' && !m.isLoading && m.content && (
                    <button
                      type="button"
                      className="nac-copy-btn"
                      onClick={() => handleCopy(m.id, m.content)}
                    >
                      {copySuccessId === m.id ? '✓ 已复制' : '📋 复制'}
                    </button>
                  )}
                </div>

                <div className="nac-msg-bubble">
                  {m.isLoading ? (
                    <div className="nac-typing">
                      <span className="nac-dot" />
                      <span className="nac-dot" />
                      <span className="nac-dot" />
                      <span className="nac-typing-label">AI 正在组织解答...</span>
                    </div>
                  ) : (
                    <div className="nac-text">{m.content}</div>
                  )}
                </div>
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Bar */}
      <div className="nac-footer">
        <input
          ref={inputRef}
          type="text"
          className="nac-input"
          placeholder={
            detail
              ? `向 AI 提问关于【${detail.name}】的问题...`
              : '输入问题，按 Enter 发送...'
          }
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              handleSendMessage(inputText)
            }
          }}
          disabled={sending}
        />
        <button
          type="button"
          className="nac-send-btn"
          disabled={sending || !inputText.trim()}
          onClick={() => handleSendMessage(inputText)}
        >
          {sending ? '...' : '发送'}
        </button>
      </div>
    </div>
  )
}
