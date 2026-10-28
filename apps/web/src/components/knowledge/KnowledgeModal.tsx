import { useEffect, useState } from 'react'
import { useKnowledgeGraph } from '../../context/KnowledgeContext'
import { fetchTaxonomyMeta, EditionMeta } from '../../api/taxonomy'
import KnowledgeGraphView from './KnowledgeGraphView'
import KnowledgeDetailPanel from './KnowledgeDetailPanel'
import './KnowledgeModal.css'

export default function KnowledgeModal() {
  const {
    isModalOpen,
    currentTopicId,
    currentEdition,
    closeKnowledge,
    openKnowledge,
    setEdition,
  } = useKnowledgeGraph()

  const [editions, setEditions] = useState<EditionMeta[]>([])

  useEffect(() => {
    fetchTaxonomyMeta()
      .then((meta) => {
        setEditions(meta.editions)
      })
      .catch((err) => console.error('Failed to load editions', err))
  }, [])

  // Close modal on ESC key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isModalOpen) {
        closeKnowledge()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isModalOpen, closeKnowledge])

  if (!isModalOpen || !currentTopicId) {
    return null
  }

  return (
    <div className="km-overlay" onClick={closeKnowledge}>
      <div className="km-dialog" onClick={(e) => e.stopPropagation()}>
        {/* Modal Top Bar */}
        <div className="km-top-bar">
          <div className="km-header-left">
            <span className="km-icon">🌐</span>
            <span className="km-title">知识图谱全景与认知诊断</span>
            <span className="km-badge">跨学科新课标</span>
          </div>

          <div className="km-header-right">
            {/* Textbook Edition Switcher */}
            <div className="km-edition-selector">
              <span className="km-ed-label">教材版本：</span>
              <select
                value={currentEdition}
                onChange={(e) => setEdition(e.target.value)}
                className="km-ed-select"
              >
                {editions.map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    {ed.label}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              className="km-close-btn"
              onClick={closeKnowledge}
              title="关闭 (Esc)"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Modal Body: Graph View on Left, Detail Panel on Right */}
        <div className="km-body">
          <div className="km-graph-container">
            <KnowledgeGraphView
              topicId={currentTopicId}
              edition={currentEdition}
              onSelectTopic={(id) => openKnowledge(id, currentEdition)}
            />
          </div>

          <div className="km-detail-container">
            <KnowledgeDetailPanel
              topicId={currentTopicId}
              edition={currentEdition}
              onSelectTopic={(id) => openKnowledge(id, currentEdition)}
              onClose={closeKnowledge}
            />
          </div>
        </div>
      </div>
    </div>
  )
}
