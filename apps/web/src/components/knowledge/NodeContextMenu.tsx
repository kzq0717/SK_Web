import { useEffect, useRef } from 'react'
import './NodeContextMenu.css'

export interface ContextMenuState {
  visible: boolean
  x: number
  y: number
  nodeId: string
  nodeLabel: string
}

interface NodeContextMenuProps {
  menuState: ContextMenuState
  onClose: () => void
  onTraceUp: (nodeId: string) => void
  onExtendDown: (nodeId: string) => void
  onOpenAI: (nodeId: string) => void
  onSetCenter: (nodeId: string) => void
  onCopyName: (nodeLabel: string) => void
}

export default function NodeContextMenu({
  menuState,
  onClose,
  onTraceUp,
  onExtendDown,
  onOpenAI,
  onSetCenter,
  onCopyName,
}: NodeContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose()
      }
    }
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      }
    }

    if (menuState.visible) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleKeyDown)
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [menuState.visible, onClose])

  if (!menuState.visible) return null

  return (
    <div
      ref={menuRef}
      className="ncm-menu"
      style={{
        left: `${menuState.x}px`,
        top: `${menuState.y}px`,
      }}
      onClick={(e) => e.stopPropagation()}
      onContextMenu={(e) => e.preventDefault()}
    >
      <div className="ncm-header">
        <span className="ncm-node-title" title={menuState.nodeLabel}>
          📌 {menuState.nodeLabel}
        </span>
      </div>

      <div className="ncm-list">
        <button
          type="button"
          className="ncm-item highlight"
          onClick={() => {
            onOpenAI(menuState.nodeId)
            onClose()
          }}
        >
          <span className="ncm-icon">🤖</span>
          <div className="ncm-item-text">
            <span className="ncm-item-label">AI 提问解答</span>
            <span className="ncm-item-desc">在右侧弹出标注卡片</span>
          </div>
        </button>

        <div className="ncm-divider" />

        <button
          type="button"
          className="ncm-item"
          onClick={() => {
            onTraceUp(menuState.nodeId)
            onClose()
          }}
        >
          <span className="ncm-icon">⬆️</span>
          <div className="ncm-item-text">
            <span className="ncm-item-label">向上追溯（前置）</span>
            <span className="ncm-item-desc">默认回溯 1 层先修地基</span>
          </div>
        </button>

        <button
          type="button"
          className="ncm-item"
          onClick={() => {
            onExtendDown(menuState.nodeId)
            onClose()
          }}
        >
          <span className="ncm-icon">⬇️</span>
          <div className="ncm-item-text">
            <span className="ncm-item-label">向下追溯（延伸）</span>
            <span className="ncm-item-desc">默认延伸 1 层后续进阶</span>
          </div>
        </button>

        <div className="ncm-divider" />

        <button
          type="button"
          className="ncm-item"
          onClick={() => {
            onSetCenter(menuState.nodeId)
            onClose()
          }}
        >
          <span className="ncm-icon">🎯</span>
          <div className="ncm-item-text">
            <span className="ncm-item-label">设为图谱核心</span>
            <span className="ncm-item-desc">以此知识点为中心展开</span>
          </div>
        </button>

        <button
          type="button"
          className="ncm-item"
          onClick={() => {
            onCopyName(menuState.nodeLabel)
            onClose()
          }}
        >
          <span className="ncm-icon">📋</span>
          <div className="ncm-item-text">
            <span className="ncm-item-label">复制名称</span>
          </div>
        </button>
      </div>
    </div>
  )
}
