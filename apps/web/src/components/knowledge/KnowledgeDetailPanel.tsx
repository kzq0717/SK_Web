import { useState, useEffect } from 'react'
import {
  fetchTopicDetail,
  TopicDetail,
  expandTopicWithAI,
  AIExpandResponse,
} from '../../api/taxonomy'
import './KnowledgeDetailPanel.css'

interface KnowledgeDetailPanelProps {
  topicId: string
  edition?: string
  onSelectTopic: (topicId: string) => void
  onClose?: () => void
}

export default function KnowledgeDetailPanel({
  topicId,
  edition = 'renjiao_math',
  onSelectTopic,
  onClose,
}: KnowledgeDetailPanelProps) {
  const [detail, setDetail] = useState<TopicDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [showAnswer, setShowAnswer] = useState(false)

  // AI Expand states
  const [aiLoading, setAiLoading] = useState(false)
  const [aiResult, setAiResult] = useState<AIExpandResponse | null>(null)
  const [activeTab, setActiveTab] = useState<
    'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom'
  >('intuitive_explain')
  const [customPrompt, setCustomPrompt] = useState('')
  const [copySuccess, setCopySuccess] = useState(false)

  useEffect(() => {
    let isMounted = true
    setLoading(true)
    setShowAnswer(false)
    setAiResult(null)

    fetchTopicDetail(topicId, edition)
      .then((data) => {
        if (isMounted) {
          setDetail(data)
          setLoading(false)
        }
      })
      .catch((err) => {
        console.error('Error fetching topic detail', err)
        if (isMounted) setLoading(false)
      })

    return () => {
      isMounted = false
    }
  }, [topicId, edition])

  // Handle AI Expand trigger
  const handleTriggerAI = async (
    type: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom',
    customText?: string
  ) => {
    setActiveTab(type)
    setAiLoading(true)
    try {
      const res = await expandTopicWithAI({
        topic_id: topicId,
        edition,
        expand_type: type,
        custom_prompt: customText || customPrompt,
      })
      setAiResult(res)
    } catch (err) {
      console.error('Failed to expand with AI', err)
    } finally {
      setAiLoading(false)
    }
  }

  const handleCopyAIContent = () => {
    if (!aiResult?.content) return
    navigator.clipboard.writeText(aiResult.content).then(() => {
      setCopySuccess(true)
      setTimeout(() => setCopySuccess(false), 2000)
    })
  }

  if (loading) {
    return (
      <div className="kg-detail-panel loading-state">
        <div className="kg-spinner" />
        <span>加载知识点详情与课标关联...</span>
      </div>
    )
  }

  if (!detail) {
    return (
      <div className="kg-detail-panel empty-state">
        <p>未找到该知识点详情</p>
      </div>
    )
  }

  const stageLabel = {
    p: '小学',
    j: '初中',
    h: '高中',
  }[detail.stage]

  return (
    <div className="kg-detail-panel">
      {/* Panel Header */}
      <div className="kdp-header">
        <div className="kdp-title-row">
          <div className="kdp-title-group">
            <span className={`kdp-stage-badge stage-${detail.stage}`}>{stageLabel}</span>
            <h2 className="kdp-title">{detail.name}</h2>
          </div>
          {onClose && (
            <button type="button" className="kdp-close-btn" onClick={onClose} title="关闭面板">
              ✕
            </button>
          )}
        </div>

        <div className="kdp-meta-row">
          <span className="kdp-meta-tag domain-tag">🏷️ {detail.domain}</span>
          <span className="kdp-meta-tag id-tag">#{detail.id}</span>
          {detail.type && <span className="kdp-meta-tag type-tag">{detail.type}</span>}
        </div>
      </div>

      {/* Textbook Edition & Chapter Location Banner */}
      <div className="kdp-edition-banner">
        <div className="kdp-ed-header">
          <span className="kdp-ed-icon">📚</span>
          <span className="kdp-ed-name">{detail.edition_info.edition_label}</span>
          <span
            className={`kdp-ed-status ${detail.edition_info.is_mapped ? 'status-mapped' : 'status-fallback'}`}
            title={detail.edition_info.note || ''}
          >
            {detail.edition_info.is_mapped ? '✓ 已对齐教材' : '人教版参考'}
          </span>
        </div>
        <div className="kdp-ed-chapter">{detail.edition_info.chapter}</div>
        {detail.edition_info.note && <div className="kdp-ed-note">💡 {detail.edition_info.note}</div>}
      </div>

      <div className="kdp-scrollable-body">
        {/* Description */}
        {detail.description && (
          <div className="kdp-section">
            <h4 className="kdp-sec-title">📖 概念速览</h4>
            <p className="kdp-description">{detail.description}</p>
          </div>
        )}

        {/* AI Expansion Feature (User Request Core) */}
        <div className="kdp-section ai-expand-section">
          <div className="kdp-sec-header">
            <h4 className="kdp-sec-title">🤖 AI 深度拓展延伸</h4>
            <span className="kdp-sec-pill">大模型赋能</span>
          </div>
          <p className="kdp-sec-hint">
            借助大模型即时解析核心概念、溯源先修地基、剖析中高考易错陷阱，或生成阶梯变式题：
          </p>

          {/* Quick Action Buttons */}
          <div className="ai-expand-tabs">
            <button
              type="button"
              className={`ai-tab-btn ${activeTab === 'intuitive_explain' ? 'active' : ''}`}
              onClick={() => handleTriggerAI('intuitive_explain')}
            >
              🌟 概念直观精讲
            </button>
            <button
              type="button"
              className={`ai-tab-btn ${activeTab === 'prerequisite_analysis' ? 'active' : ''}`}
              onClick={() => handleTriggerAI('prerequisite_analysis')}
            >
              🧭 溯源诊断急救
            </button>
            <button
              type="button"
              className={`ai-tab-btn ${activeTab === 'exam_pitfalls' ? 'active' : ''}`}
              onClick={() => handleTriggerAI('exam_pitfalls')}
            >
              ⚠️ 常考避坑秘籍
            </button>
            <button
              type="button"
              className={`ai-tab-btn ${activeTab === 'practice_generator' ? 'active' : ''}`}
              onClick={() => handleTriggerAI('practice_generator')}
            >
              📝 变式练习出题
            </button>
          </div>

          {/* Custom Prompt Input */}
          <div className="ai-custom-input-box">
            <input
              type="text"
              placeholder="有具体疑问？直接向 AI 导师提问（如：如何用生活实例解释这个定理）"
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && customPrompt.trim()) {
                  handleTriggerAI('custom', customPrompt.trim())
                }
              }}
            />
            <button
              type="button"
              className="ai-ask-btn"
              disabled={aiLoading || !customPrompt.trim()}
              onClick={() => handleTriggerAI('custom', customPrompt.trim())}
            >
              追问
            </button>
          </div>

          {/* AI Result Container */}
          {aiLoading && (
            <div className="ai-result-loading">
              <div className="kg-spinner" />
              <span>AI 智脑正在深度推演与组织教研解析...</span>
            </div>
          )}

          {aiResult && !aiLoading && (
            <div className="ai-result-box">
              <div className="ai-result-top">
                <span className="ai-model-tag">
                  {aiResult.is_fallback ? '⚡ 本地智能教研引擎' : `✨ ${aiResult.model_used}`}
                </span>
                <button
                  type="button"
                  className="ai-copy-btn"
                  onClick={handleCopyAIContent}
                  title="复制讲解内容"
                >
                  {copySuccess ? '✓ 已复制' : '📋 复制内容'}
                </button>
              </div>
              <div className="ai-content-markdown">{aiResult.content}</div>
            </div>
          )}
        </div>

        {/* Mastery Criteria */}
        {detail.mastery_criteria && detail.mastery_criteria.length > 0 && (
          <div className="kdp-section">
            <h4 className="kdp-sec-title">🎯 掌握标准</h4>
            <ul className="kdp-criteria-list">
              {detail.mastery_criteria.map((c, idx) => (
                <li key={idx} className="kdp-criteria-item">
                  <span className="kdp-check-icon">✓</span>
                  <span>{c}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Prerequisites (先修知识) */}
        <div className="kdp-section">
          <h4 className="kdp-sec-title">
            ⬆️ 前置先修知识 ({detail.prerequisites.length})
          </h4>
          {detail.prerequisites.length === 0 ? (
            <p className="kdp-empty-text">
              {detail.root_reason || '本知识点为基础起点，暂无前置硬依赖要求。'}
            </p>
          ) : (
            <div className="kdp-edges-grid">
              {detail.prerequisites.map((edge) => (
                <div
                  key={edge.topic.id}
                  className={`kdp-edge-card strength-${edge.strength}`}
                  onClick={() => onSelectTopic(edge.topic.id)}
                >
                  <div className="kdp-edge-card-top">
                    <span className="kdp-edge-name">{edge.topic.name}</span>
                    <span className={`kdp-edge-badge strength-${edge.strength}`}>
                      {edge.strength === 'hard' ? '硬先修' : '软先修'}
                    </span>
                  </div>
                  <div className="kdp-edge-chapter">{edge.topic.chapter}</div>
                  {edge.reason && <div className="kdp-edge-reason">“{edge.reason}”</div>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Dependents (后续支撑) */}
        <div className="kdp-section">
          <h4 className="kdp-sec-title">
            ⬇️ 后续进阶应用 ({detail.dependents.length})
          </h4>
          {detail.dependents.length === 0 ? (
            <p className="kdp-empty-text">当前学段暂无直接下游单点依赖，主要用于高年级综合大题与升学考核。</p>
          ) : (
            <div className="kdp-edges-grid">
              {detail.dependents.map((edge) => (
                <div
                  key={edge.topic.id}
                  className="kdp-edge-card downstream"
                  onClick={() => onSelectTopic(edge.topic.id)}
                >
                  <div className="kdp-edge-card-top">
                    <span className="kdp-edge-name">{edge.topic.name}</span>
                    <span className="kdp-edge-badge downstream">支撑项</span>
                  </div>
                  <div className="kdp-edge-chapter">{edge.topic.chapter}</div>
                  {edge.reason && <div className="kdp-edge-reason">“{edge.reason}”</div>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Diagnostic Sample Question */}
        {detail.diagnostic_question && (
          <div className="kdp-section">
            <div className="kdp-sec-header">
              <h4 className="kdp-sec-title">🧪 诊断小测例题</h4>
              <button
                type="button"
                className="kdp-toggle-answer-btn"
                onClick={() => setShowAnswer(!showAnswer)}
              >
                {showAnswer ? '隐藏答案' : '查看答案与解析'}
              </button>
            </div>
            <div className="kdp-question-box">
              <div className="kdp-question-text">{detail.diagnostic_question.question}</div>
              {showAnswer && (
                <div className="kdp-answer-box">
                  <div className="kdp-answer-label">权威答案：</div>
                  <div className="kdp-answer-content">{detail.diagnostic_question.answer}</div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Curriculum Standards Alignment */}
        {detail.standards && detail.standards.length > 0 && (
          <div className="kdp-section">
            <h4 className="kdp-sec-title">📜 课程标准依据</h4>
            <div className="kdp-standards-list">
              {detail.standards.map((st, i) => (
                <div key={i} className="kdp-standard-card">
                  <div className="kdp-st-header">
                    <span className="kdp-st-id">{st.id}</span>
                    {st.title && <span className="kdp-st-title">{st.title}</span>}
                  </div>
                  {st.text && <p className="kdp-st-text">“{st.text}”</p>}
                  {st.page_or_ref && <span className="kdp-st-ref">出处：{st.page_or_ref}</span>}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
