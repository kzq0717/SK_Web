import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import {
  chatWithAI,
  testAIConnection,
  getGlobalAIConfig,
  saveGlobalAIConfig,
  AIChatMessage,
  SuggestedAction,
  AIConfig,
  AITestConnectionResponse,
} from '../api/ai'
import './AIAssistant.css'

export default function AIAssistant() {
  const location = useLocation()
  const [isOpen, setIsOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [messages, setMessages] = useState<AIChatMessage[]>([
    {
      role: 'assistant',
      content:
        '您好！我是 **SK AI 智脑助手** 🤖。在全站任何页面，我都可以为您解答疑问、提供教学出题灵感、翻译润色与文档处理建议。请问有什么我可以帮您？',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [aiConfig, setAiConfig] = useState<AIConfig>(getGlobalAIConfig)
  const [testResult, setTestResult] = useState<AITestConnectionResponse | null>(null)
  const [testing, setTesting] = useState(false)
  const [toastMsg, setToastMsg] = useState('')
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // 判定当前页面上下文
  const currentContext: 'solver' | 'quiz' | 'translate' | 'convert' | 'community' | 'general' = location.pathname.startsWith('/solver')
    ? 'solver'
    : location.pathname === '/' || location.pathname.startsWith('/quiz')
      ? 'quiz'
      : location.pathname.startsWith('/community')
        ? 'community'
        : location.pathname.startsWith('/translate')
          ? 'translate'
          : location.pathname.startsWith('/convert')
            ? 'convert'
            : 'general'

  const contextLabel = {
    solver: '智能解题 (试卷切题 · 逐题精讲 · 答疑追问)',
    quiz: '题目练习 (数学口算 · 趣味探险字帖)',
    community: '家长伴学社区 (经验交流 · 字帖好题分享 · 育儿减压)',
    translate: '智能文档翻译 (原版式翻译)',
    convert: '高效文件转换 (PDF/Word/OCR)',
    general: '全站通用服务',
  }[currentContext]

  const quickPrompts = {
    solver: [
      '📷 拍照解题识别率不高的优化技巧',
      '⌨️ 智能解题全键盘高效工作流说明',
      '🎓 如何使用启发辅导模式引导思考',
      '🧮 错题如何一键生成变式巩固练习卷',
    ],
    quiz: [
      '🚀 推荐适合低年级孩子的趣味探险词语',
      '🧮 出10道小学二年级乘除法口算',
      '🌸 推荐8个描写春天的成语并填入字帖',
      '📜 推荐李白经典的五言思乡古诗',
    ],
    community: [
      '💡 如何培养孩子的专注力与抗挫力',
      '🧸 孩子写作业磨蹭拖拉，有哪些科学心理学引导技巧',
      '📝 如何挑选最适合低年级孩子的字帖排版',
      '🤝 辅导作业情绪紧绷时，如何做好情绪急救',
    ],
    translate: [
      '🌐 专业商务英文翻译润色建议',
      '📖 常见学术论文高频术语中英对照表',
      '⚡ 多语言自动翻译排版避坑指南',
    ],
    convert: [
      '📄 PDF 转 Word 保持版式的核心技巧',
      '🔍 扫描件 OCR 识别精度提升建议',
      '🛠️ 大文件压缩与格式兼容指南',
    ],
    general: [
      '✨ 介绍 SK 智学伴跑平台核心功能',
      '🚀 如何生成航天主题探险字帖',
      '🧮 如何生成小学口算练习卷',
    ],
  }[currentContext]

  useEffect(() => {
    const handleOpen = () => setIsOpen(true)
    const handleOpenSettings = () => {
      setIsOpen(true)
      setSettingsOpen(true)
    }
    const handleConfigChanged = (e: any) => {
      if (e.detail) setAiConfig(e.detail)
    }

    window.addEventListener('sk-ai-open', handleOpen)
    window.addEventListener('sk-ai-open-settings', handleOpenSettings)
    window.addEventListener('sk-ai-config-changed', handleConfigChanged)

    return () => {
      window.removeEventListener('sk-ai-open', handleOpen)
      window.removeEventListener('sk-ai-open-settings', handleOpenSettings)
      window.removeEventListener('sk-ai-config-changed', handleConfigChanged)
    }
  }, [])

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages, isOpen, loading])

  const showToast = (msg: string) => {
    setToastMsg(msg)
    setTimeout(() => setToastMsg(''), 3000)
  }

  const handleSend = async (textToSend?: string) => {
    const query = (textToSend !== undefined ? textToSend : input).trim()
    if (!query || loading) return

    const newMessages: AIChatMessage[] = [...messages, { role: 'user', content: query }]
    setMessages(newMessages)
    setInput('')
    setLoading(true)

    try {
      const res = await chatWithAI({
        messages: newMessages,
        page_context: currentContext,
      })

      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.content,
        },
      ])

      // 暂存动作
      if (res.suggested_actions && res.suggested_actions.length > 0) {
        // 保存到最新一条消息上
        ;(newMessages as any).lastActions = res.suggested_actions
      }
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `⚠️ 请求发生异常：${e?.response?.data?.detail || e.message || '网络异常'}。已为您开启本地智能离线模式。`,
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleActionClick = (act: SuggestedAction) => {
    if (act.type === 'fill_zitie') {
      window.dispatchEvent(
        new CustomEvent('sk-ai-apply', {
          detail: { type: 'fill_zitie', content: act.payload },
        }),
      )
      showToast('✨ 已为您自动将字词填入字帖，并切换至字帖模块！')
    } else if (act.type === 'fill_math') {
      window.dispatchEvent(
        new CustomEvent('sk-ai-apply', {
          detail: { type: 'fill_math', content: act.payload },
        }),
      )
      showToast('🧮 已为您采纳并应用数学题目！')
    } else {
      navigator.clipboard.writeText(act.payload)
      showToast('📋 内容已复制到剪贴板')
    }
  }

  const handleCopy = (text: string, idx: number) => {
    navigator.clipboard.writeText(text)
    setCopiedIdx(idx)
    setTimeout(() => setCopiedIdx(null), 2000)
  }

  const handleClearHistory = () => {
    setMessages([
      {
        role: 'assistant',
        content: '历史对话已清空。您可以继续向我提问或出题！',
      },
    ])
    showToast('对话历史已清空')
  }

  const handleTestConnection = async () => {
    const key = (document.getElementById('sk-setting-key') as HTMLInputElement)?.value || ''
    const url = (document.getElementById('sk-setting-url') as HTMLInputElement)?.value || ''
    const mdl = (document.getElementById('sk-setting-model') as HTMLInputElement)?.value || ''

    if (!url.trim()) {
      showToast('请输入接口地址 Base URL')
      return
    }

    setTesting(true)
    setTestResult(null)
    try {
      const res = await testAIConnection({
        api_key: key.trim(),
        base_url: url.trim(),
        model: mdl.trim() || 'deepseek-chat',
      })
      setTestResult(res)
    } catch (e: any) {
      setTestResult({
        success: false,
        latency_ms: 0,
        message: e?.response?.data?.detail || e.message || '连接失败',
        model: mdl,
      })
    } finally {
      setTesting(false)
    }
  }

  const handleSaveSettings = () => {
    const key = (document.getElementById('sk-setting-key') as HTMLInputElement)?.value || ''
    const url = (document.getElementById('sk-setting-url') as HTMLInputElement)?.value || ''
    const mdl = (document.getElementById('sk-setting-model') as HTMLInputElement)?.value || ''

    const newCfg: AIConfig = {
      apiKey: key.trim(),
      baseUrl: url.trim() || 'https://api.deepseek.com/v1',
      model: mdl.trim() || 'deepseek-chat',
    }
    saveGlobalAIConfig(newCfg)
    setAiConfig(newCfg)
    setSettingsOpen(false)
    showToast('⚙️ 全局大模型配置已更新并生效')
  }

  return (
    <>
      {/* 1. 悬浮触发胶囊 (随时呼出) */}
      <div
        className="sk-ai-float-trigger"
        onClick={() => setIsOpen(true)}
        title="SK AI 智脑助手 (随时呼出)"
      >
        <div className="sk-ai-float-icon-wrap">
          <span>✨</span>
          <div className="sk-ai-pulse-ring" />
        </div>
        <span className="sk-ai-float-label">AI 智脑</span>
        <div className="sk-ai-float-dot" />
      </div>

      {/* 2. 背景遮罩 */}
      {isOpen && <div className="sk-ai-backdrop" onClick={() => setIsOpen(false)} />}

      {/* 3. 抽屉面板 */}
      {isOpen && (
        <aside className="sk-ai-drawer" role="dialog" aria-label="SK AI 智脑助手">
          {/* 顶栏 */}
          <div className="sk-ai-header">
            <div className="sk-ai-header-left">
              <div className="sk-ai-header-icon">✨</div>
              <div className="sk-ai-header-title">
                <strong>SK AI 智脑助手</strong>
                <span>{aiConfig.apiKey ? `模型: ${aiConfig.model || '在线大模型'}` : '本地智能离线引擎 · 秒级响应'}</span>
              </div>
            </div>
            <div className="sk-ai-header-actions">
              <button
                type="button"
                className="sk-ai-btn-icon"
                onClick={() => setSettingsOpen(true)}
                title="配置大模型 API Key / Base URL"
              >
                ⚙️
              </button>
              <button
                type="button"
                className="sk-ai-btn-icon"
                onClick={handleClearHistory}
                title="清空对话历史"
              >
                🗑️
              </button>
              <button
                type="button"
                className="sk-ai-btn-icon"
                onClick={() => setIsOpen(false)}
                title="关闭抽屉"
              >
                ✕
              </button>
            </div>
          </div>

          {/* 上下文感知提示栏 */}
          <div className="sk-ai-context-bar">
            <div className="sk-ai-context-indicator">
              <span>💡 当前感知：</span>
              <span className="sk-ai-context-badge">{contextLabel}</span>
            </div>
            <div className="sk-ai-quick-chips">
              {quickPrompts.map((p) => (
                <button
                  key={p}
                  type="button"
                  className="sk-ai-quick-chip"
                  onClick={() => handleSend(p)}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          {/* 家长辅导急救舱 · 情绪降温与沟通指南 */}
          <div className="sk-ai-calming-pod">
            <div className="calming-pod-head">
              <span className="calming-pod-icon">🩺</span>
              <span className="calming-pod-title">家长辅导急救舱 · 情绪降温指南</span>
              <span className="calming-pod-tag">科学育儿 · 亲子减压</span>
            </div>
            <div className="calming-pod-chips">
              <button
                type="button"
                className="calming-chip fire"
                onClick={() =>
                  handleSend(
                    '🔥【急救求助】我辅导作业快要发火失控了！请先帮我做30秒心理情绪降温，并教我3句能马上说给孩子的“教练式替代话术”，避免亲子爆发争吵。',
                  )
                }
              >
                🔥 快要发火了·降温急救
              </button>
              <button
                type="button"
                className="calming-chip focus"
                onClick={() =>
                  handleSend(
                    '🧸【内驱力引导】孩子写作业磨蹭拖拉、注意力总在玩橡皮或发呆。请从儿童大脑发育特点出发，教我2个立竿见影的“番茄钟微小启动法”。',
                  )
                }
              >
                🧸 磨蹭拖拉·微启动法
              </button>
              <button
                type="button"
                className="calming-chip metaphor"
                onClick={() =>
                  handleSend(
                    '💡【具象化拆解】这道题我讲了三遍孩子还是两眼放空。请教我如何用生活中的好玩具象比喻（如切蛋糕/分糖果/小汽车超车）帮孩子瞬间搞懂抽象原理。',
                  )
                }
              >
                💡 讲三遍不懂·生活比喻
              </button>
              <button
                type="button"
                className="calming-chip praise"
                onClick={() =>
                  handleSend(
                    '🌟【成长型思维】我想表扬孩子今天的努力，但不想只说苍白空洞的“你真聪明”。请教我5句能激发孩子长久内驱力的高段位夸奖话术。',
                  )
                }
              >
                🌟 怎么夸孩子更有内驱力
              </button>
            </div>
          </div>

          {/* 消息流 */}
          <div className="sk-ai-messages">
            {messages.map((m, idx) => {
              const isAssistant = m.role === 'assistant'
              // 匹配是否有动作
              const hasZitieAction =
                isAssistant &&
                (m.content.includes('一键填入') ||
                  m.content.includes('成语') ||
                  m.content.includes('字帖') ||
                  m.content.includes('静夜思') ||
                  m.content.includes('春回大地'))
              const hasMathAction = isAssistant && (m.content.includes('×') || m.content.includes('÷') || m.content.includes('口算'))

              return (
                <div key={idx} className={`sk-ai-msg-row ${m.role}`}>
                  <div className="sk-ai-avatar">{isAssistant ? '✨' : '👤'}</div>
                  <div className="sk-ai-bubble">
                    <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>

                    {isAssistant && (
                      <div className="sk-ai-bubble-footer">
                        {hasZitieAction && (
                          <button
                            type="button"
                            className="sk-ai-action-btn"
                            onClick={() => {
                              // 从内容中提取汉字成语
                              const words = m.content.match(/[\u4e00-\u9fa5]{4}/g) || ['春回大地', '万物复苏', '柳绿花红', '莺歌燕舞']
                              handleActionClick({
                                type: 'fill_zitie',
                                label: '📥 一键填入字帖',
                                payload: Array.from(new Set(words)).slice(0, 10).join(' '),
                              })
                            }}
                          >
                            📥 一键填入字帖
                          </button>
                        )}

                        {hasMathAction && (
                          <button
                            type="button"
                            className="sk-ai-action-btn"
                            onClick={() => {
                              handleActionClick({
                                type: 'fill_math',
                                label: '🧮 采纳数学题目',
                                payload: m.content,
                              })
                            }}
                          >
                            🧮 采纳数学题目
                          </button>
                        )}

                        <button
                          type="button"
                          className="sk-ai-copy-btn"
                          onClick={() => handleCopy(m.content, idx)}
                        >
                          {copiedIdx === idx ? '✓ 已复制' : '📋 复制'}
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )
            })}

            {loading && (
              <div className="sk-ai-msg-row assistant">
                <div className="sk-ai-avatar">✨</div>
                <div className="sk-ai-bubble">
                  <div className="sk-ai-typing">
                    <span className="sk-ai-typing-dot" />
                    <span className="sk-ai-typing-dot" />
                    <span className="sk-ai-typing-dot" />
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* 底部输入框 */}
          <div className="sk-ai-input-area">
            <div className="sk-ai-input-wrap">
              <textarea
                className="sk-ai-textarea"
                rows={1}
                placeholder="输入您的问题、出题或润色需求… (Enter 发送)"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    handleSend()
                  }
                }}
              />
              <button
                type="button"
                className="sk-ai-send-btn"
                onClick={() => handleSend()}
                disabled={loading || !input.trim()}
                title="发送 (Enter)"
              >
                ➤
              </button>
            </div>
            <div className="sk-ai-input-hint">
              <span>Shift + Enter 换行 · 支持 Markdown</span>
              <span>支持全协议大模型</span>
            </div>
          </div>
        </aside>
      )}

      {/* 4. 模型配置弹窗 */}
      {settingsOpen && (
        <div className="sk-ai-modal-mask" onClick={() => setSettingsOpen(false)}>
          <div className="sk-ai-modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="sk-ai-modal-title">
              <h3>⚙️ 全站大模型统一配置 (OpenAI 协议兼容)</h3>
              <button
                type="button"
                className="sk-ai-btn-icon"
                onClick={() => setSettingsOpen(false)}
              >
                ✕
              </button>
            </div>

            <p className="hint" style={{ margin: 0, fontSize: '0.8rem' }}>
              配置后将在全站生效（题目练习、古诗字帖、文档翻译等）。支持 DeepSeek、通义千问、Kimi、OpenAI 或本地 Ollama。未配置时将使用高质量本地智能离线引擎。
            </p>

            <div className="sk-ai-field">
              <label>API Key (密钥)</label>
              <input
                id="sk-setting-key"
                type="password"
                placeholder="sk-..."
                defaultValue={aiConfig.apiKey}
              />
            </div>

            <div className="sk-ai-field">
              <label>Base URL (接口地址)</label>
              <input
                id="sk-setting-url"
                type="text"
                placeholder="https://api.deepseek.com/v1"
                defaultValue={aiConfig.baseUrl}
              />
              <div className="sk-ai-preset-chips">
                <span style={{ fontSize: '0.74rem', color: '#8edfff' }}>快捷填入：</span>
                <button
                  type="button"
                  className="sk-ai-preset-chip"
                  onClick={() => {
                    const el = document.getElementById('sk-setting-url') as HTMLInputElement
                    if (el) el.value = 'https://api.deepseek.com/v1'
                    const m = document.getElementById('sk-setting-model') as HTMLInputElement
                    if (m) m.value = 'deepseek-chat'
                  }}
                >
                  DeepSeek
                </button>
                <button
                  type="button"
                  className="sk-ai-preset-chip"
                  onClick={() => {
                    const el = document.getElementById('sk-setting-url') as HTMLInputElement
                    if (el) el.value = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
                    const m = document.getElementById('sk-setting-model') as HTMLInputElement
                    if (m) m.value = 'qwen-turbo'
                  }}
                >
                  通义千问 (Qwen)
                </button>
                <button
                  type="button"
                  className="sk-ai-preset-chip"
                  onClick={() => {
                    const el = document.getElementById('sk-setting-url') as HTMLInputElement
                    if (el) el.value = 'http://localhost:11434/v1'
                    const m = document.getElementById('sk-setting-model') as HTMLInputElement
                    if (m) m.value = 'qwen2.5:7b'
                  }}
                >
                  本地 Ollama
                </button>
              </div>
            </div>

            <div className="sk-ai-field">
              <label>Model (模型名称)</label>
              <input
                id="sk-setting-model"
                type="text"
                placeholder="deepseek-chat"
                defaultValue={aiConfig.model}
              />
            </div>

            {/* 连通性测速测试 */}
            <div className="sk-ai-test-row">
              <div>
                {testing ? (
                  <span style={{ color: '#00e5ff' }}>正在测试连通性与延迟…</span>
                ) : testResult ? (
                  <span style={{ color: testResult.success ? '#00e5ff' : '#ff5252' }}>
                    {testResult.success ? `🟢 ${testResult.message}` : `🔴 ${testResult.message}`}
                  </span>
                ) : (
                  <span style={{ color: 'rgba(180, 220, 240, 0.65)' }}>测试大模型接口连通性与网络延迟</span>
                )}
              </div>
              <button
                type="button"
                className="sk-ai-test-btn"
                onClick={handleTestConnection}
                disabled={testing}
              >
                {testing ? '测试中…' : '⚡ 测速测试'}
              </button>
            </div>

            <div className="sk-ai-modal-footer">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => {
                  const empty: AIConfig = { apiKey: '', baseUrl: 'https://api.deepseek.com/v1', model: 'deepseek-chat' }
                  saveGlobalAIConfig(empty)
                  setAiConfig(empty)
                  setSettingsOpen(false)
                  showToast('已恢复为默认配置')
                }}
              >
                恢复默认
              </button>
              <button
                type="button"
                className="btn-primary"
                onClick={handleSaveSettings}
              >
                保存全局配置
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 5. 吐司提示 */}
      {toastMsg && <div className="sk-ai-toast">{toastMsg}</div>}
    </>
  )
}
