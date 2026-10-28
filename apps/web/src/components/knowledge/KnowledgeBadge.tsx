import { useKnowledgeGraph } from '../../context/KnowledgeContext'
import './KnowledgeBadge.css'

interface KnowledgeBadgeProps {
  topicId: string
  topicName?: string
  domain?: string
  stage?: 'p' | 'j' | 'h'
  size?: 'sm' | 'md'
  showIcon?: boolean
  edition?: string
}

export default function KnowledgeBadge({
  topicId,
  topicName,
  domain,
  stage = 'p',
  size = 'md',
  showIcon = true,
  edition,
}: KnowledgeBadgeProps) {
  const { openKnowledge } = useKnowledgeGraph()

  const displayName = topicName || topicId

  const stageClass = {
    p: 'stage-p',
    j: 'stage-j',
    h: 'stage-h',
  }[stage] || 'stage-p'

  const stageLabel = {
    p: '小学',
    j: '初中',
    h: '高中',
  }[stage] || '知识点'

  return (
    <button
      type="button"
      className={`knowledge-badge ${stageClass} size-${size}`}
      onClick={(e) => {
        e.stopPropagation()
        openKnowledge(topicId, edition)
      }}
      title={`点击查看知识图谱与先修溯源 [${stageLabel}] ${domain ? `· ${domain}` : ''}`}
    >
      {showIcon && <span className="kb-icon">🌐</span>}
      <span className="kb-name">{displayName}</span>
      {domain && <span className="kb-domain">{domain}</span>}
      <span className="kb-arrow">↗</span>
    </button>
  )
}
