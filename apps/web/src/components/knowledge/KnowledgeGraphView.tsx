import { useEffect, useRef, useState, useCallback } from 'react'
import cytoscape, { Core, EventObject } from 'cytoscape'
import dagre from 'cytoscape-dagre'
import { fetchTopicGraph, GraphResponse } from '../../api/taxonomy'
import NodeAICallout from './NodeAICallout'
import NodeContextMenu, { ContextMenuState } from './NodeContextMenu'
import NodeAIDialog from './NodeAIDialog'
import './KnowledgeGraphView.css'

// Register dagre layout extension once
try {
  cytoscape.use(dagre)
} catch {
  // already registered
}

interface KnowledgeGraphViewProps {
  topicId: string
  edition?: string
  onSelectTopic: (topicId: string) => void
  onCenterTopic?: (topicId: string) => void
  className?: string
  initialUpDepth?: number
  initialDownDepth?: number
}

const DEPTH_OPTIONS = [0, 1, 2, 3, 4, 5, 99]

export default function KnowledgeGraphView({
  topicId,
  edition = 'renjiao_math',
  onSelectTopic,
  onCenterTopic,
  className = '',
  initialUpDepth = 1,
  initialDownDepth = 1,
}: KnowledgeGraphViewProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const cyRef = useRef<Core | null>(null)

  // Upstream & downstream depths: default 1 layer each ("其中向上或向下默认一层即可")
  const [upDepth, setUpDepth] = useState<number>(initialUpDepth)
  const [downDepth, setDownDepth] = useState<number>(initialDownDepth)

  const [loading, setLoading] = useState<boolean>(true)
  const [graphData, setGraphData] = useState<GraphResponse | null>(null)

  // Floating AI Callout docked to right of node
  const [activeCalloutNode, setActiveCalloutNode] = useState<{
    topicId: string
    position: { x: number; y: number }
  } | null>(null)

  // Right-click context menu
  const [contextMenu, setContextMenu] = useState<ContextMenuState>({
    visible: false,
    x: 0,
    y: 0,
    nodeId: '',
    nodeLabel: '',
  })

  // Full-screen modal fallback/expand (optional)
  const [aiModalOpen, setAiModalOpen] = useState<boolean>(false)

  // Container dimensions for smart placement
  const [containerDimensions, setContainerDimensions] = useState<{
    width: number
    height: number
  }>({
    width: 800,
    height: 600,
  })

  // Hover tooltip
  const [tooltip, setTooltip] = useState<{
    visible: boolean
    x: number
    y: number
    title: string
    subtitle: string
    meta?: string
  }>({
    visible: false,
    x: 0,
    y: 0,
    title: '',
    subtitle: '',
  })

  // Update container dimensions
  useEffect(() => {
    if (containerRef.current) {
      setContainerDimensions({
        width: containerRef.current.clientWidth || 800,
        height: containerRef.current.clientHeight || 600,
      })
    }
  }, [])

  // Load graph data from backend
  const loadGraph = useCallback(async () => {
    if (!topicId) {
      setGraphData(null)
      setLoading(false)
      return
    }
    setLoading(true)
    // Close existing callouts/menus on topic switch
    setActiveCalloutNode(null)
    setContextMenu((prev) => ({ ...prev, visible: false }))

    try {
      const data = await fetchTopicGraph(topicId, upDepth, downDepth, edition)
      setGraphData(data)
    } catch (err) {
      console.error('Failed to load knowledge graph', err)
      setGraphData(null)
    } finally {
      setLoading(false)
    }
  }, [topicId, upDepth, downDepth, edition])

  useEffect(() => {
    loadGraph()
  }, [loadGraph])

  // Context menu & callout action handlers
  const handleTraceUp = (targetId: string) => {
    setUpDepth(1)
    setDownDepth(0)
    setActiveCalloutNode(null)
    setContextMenu((prev) => ({ ...prev, visible: false }))
    if (onCenterTopic) {
      onCenterTopic(targetId)
    } else {
      onSelectTopic(targetId)
    }
  }

  const handleExtendDown = (targetId: string) => {
    setUpDepth(0)
    setDownDepth(1)
    setActiveCalloutNode(null)
    setContextMenu((prev) => ({ ...prev, visible: false }))
    if (onCenterTopic) {
      onCenterTopic(targetId)
    } else {
      onSelectTopic(targetId)
    }
  }

  const handleSetCenter = (targetId: string) => {
    setUpDepth(1)
    setDownDepth(1)
    setActiveCalloutNode(null)
    setContextMenu((prev) => ({ ...prev, visible: false }))
    if (onCenterTopic) {
      onCenterTopic(targetId)
    } else {
      onSelectTopic(targetId)
    }
  }

  const handleOpenAIFromMenu = (targetId: string) => {
    setContextMenu((prev) => ({ ...prev, visible: false }))
    if (cyRef.current) {
      const node = cyRef.current.$id(targetId)
      if (node && node.length > 0) {
        const pos = node.renderedPosition()
        cyRef.current.nodes().removeClass('active-callout')
        node.addClass('active-callout')
        setActiveCalloutNode({
          topicId: targetId,
          position: { x: pos.x, y: pos.y },
        })
        onSelectTopic(targetId)
      }
    }
  }

  // Initialize and update Cytoscape canvas
  useEffect(() => {
    if (!containerRef.current) return

    if (!graphData || loading || graphData.nodes.length === 0) {
      if (cyRef.current) {
        cyRef.current.destroy()
        cyRef.current = null
      }
      return
    }

    // Transform backend graph data to Cytoscape elements
    const elements: cytoscape.ElementDefinition[] = []

    graphData.nodes.forEach((node) => {
      elements.push({
        group: 'nodes',
        data: {
          id: node.id,
          label: node.name,
          stage: node.stage,
          grade: node.grade,
          domain: node.domain,
          chapter: node.edition_chapter || node.chapter,
          isCurrent: node.is_current,
        },
      })
    })

    graphData.edges.forEach((edge) => {
      elements.push({
        group: 'edges',
        data: {
          id: edge.id,
          source: edge.source,
          target: edge.target,
          strength: edge.strength,
          reason: edge.reason || (edge.strength === 'hard' ? '必要前置依赖' : '推荐辅助前置'),
        },
      })
    })

    // Destroy previous instance
    if (cyRef.current) {
      cyRef.current.destroy()
    }

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      boxSelectionEnabled: false,
      autounselectify: true,
      minZoom: 0.3,
      maxZoom: 2.5,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'font-family': '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", sans-serif',
            'font-size': '12px',
            'font-weight': 500,
            'text-valign': 'center',
            'text-halign': 'center',
            color: '#1f2937',
            'text-outline-width': 2,
            'text-outline-color': '#ffffff',
            'text-wrap': 'wrap',
            'text-max-width': '100px',
            width: '110px',
            height: '46px',
            shape: 'roundrectangle',
            'border-width': 2,
            'border-style': 'solid',
            'border-color': '#cbd5e1',
            'background-color': '#ffffff',
            'transition-property': 'background-color, border-color, border-width, box-shadow',
            'transition-duration': 0.2,
          },
        },
        // Elementary school node
        {
          selector: 'node[stage = "p"]',
          style: {
            'background-color': '#f0fdf4',
            'border-color': '#86efac',
            color: '#15803d',
          },
        },
        // Junior high node
        {
          selector: 'node[stage = "j"]',
          style: {
            'background-color': '#f0f9ff',
            'border-color': '#7dd3fc',
            color: '#0369a1',
          },
        },
        // High school node
        {
          selector: 'node[stage = "h"]',
          style: {
            'background-color': '#faf5ff',
            'border-color': '#c084fc',
            color: '#7e22ce',
          },
        },
        // Current focused node
        {
          selector: 'node[?isCurrent]',
          style: {
            'border-color': '#0ea5e9',
            'border-width': 3.5,
            'font-size': '13px',
            'font-weight': 700,
            width: '125px',
            height: '52px',
            color: '#0f172a',
            'background-color': '#e0f2fe',
            'text-outline-color': '#bae6fd',
            'text-outline-width': 2.5,
          },
        },
        // Node with active callout
        {
          selector: 'node.active-callout',
          style: {
            'border-color': '#f59e0b',
            'border-width': 3.5,
            'background-color': '#fffbeb',
          },
        },
        // Edges base
        {
          selector: 'edge',
          style: {
            width: 2,
            'curve-style': 'bezier',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 1.1,
            'line-color': '#94a3b8',
            'target-arrow-color': '#94a3b8',
          },
        },
        // Hard dependency edge (solid)
        {
          selector: 'edge[strength = "hard"]',
          style: {
            width: 2.2,
            'line-style': 'solid',
            'line-color': '#0284c7',
            'target-arrow-color': '#0284c7',
          },
        },
        // Soft dependency edge (dashed)
        {
          selector: 'edge[strength = "soft"]',
          style: {
            width: 1.8,
            'line-style': 'dashed',
            'line-dash-pattern': [6, 4],
            'line-color': '#94a3b8',
            'target-arrow-color': '#94a3b8',
          },
        },
      ],
      layout: {
        name: 'dagre',
        rankDir: 'TB',
        nodeSep: 45,
        rankSep: 70,
        padding: 35,
      } as any,
    })

    // 1. LEFT-CLICK NODE:
    // Opens floating AI annotation callout on the right of the node without blocking it!
    cy.on('tap', 'node', (evt: EventObject) => {
      const node = evt.target
      const clickedId = node.id()
      const pos = node.renderedPosition()

      // Close context menu
      setContextMenu((prev) => ({ ...prev, visible: false }))

      // Highlight clicked node
      cy.nodes().removeClass('active-callout')
      node.addClass('active-callout')

      // Open AI Callout on the right of this node
      setActiveCalloutNode({
        topicId: clickedId,
        position: { x: pos.x, y: pos.y },
      })

      // Sync right-side detail panel without forcing graph re-center
      onSelectTopic(clickedId)
    })

    // 2. RIGHT-CLICK NODE:
    // Opens custom Context Menu (向上追溯、向下延伸、AI解答、设为核心)
    cy.on('cxttap', 'node', (evt: EventObject) => {
      evt.originalEvent?.preventDefault()
      const node = evt.target
      const pos = evt.renderedPosition || node.renderedPosition()

      setActiveCalloutNode(null)
      cy.nodes().removeClass('active-callout')
      node.addClass('active-callout')

      setContextMenu({
        visible: true,
        x: pos.x,
        y: pos.y,
        nodeId: node.id(),
        nodeLabel: node.data('label'),
      })
    })

    // 3. CLICK BLANK CANVAS:
    // Closes AI Callout & Context Menu ("切换节点时AI可以自动关闭")
    cy.on('tap', (evt: EventObject) => {
      if (evt.target === cy) {
        setContextMenu((prev) => ({ ...prev, visible: false }))
        setActiveCalloutNode(null)
        cy.nodes().removeClass('active-callout')
      }
    })

    cy.on('cxttap', (evt: EventObject) => {
      if (evt.target === cy) {
        evt.originalEvent?.preventDefault()
        setContextMenu((prev) => ({ ...prev, visible: false }))
      }
    })

    // 4. PAN / ZOOM:
    // Dynamically update callout position to keep it glued to the node
    cy.on('pan zoom', () => {
      setContextMenu((prev) => ({ ...prev, visible: false }))
      setActiveCalloutNode((prev) => {
        if (!prev) return null
        const n = cy.$id(prev.topicId)
        if (n && n.length > 0) {
          const p = n.renderedPosition()
          return { topicId: prev.topicId, position: { x: p.x, y: p.y } }
        }
        return prev
      })
    })

    // Tooltip hover
    cy.on('mouseover', 'node', (evt: EventObject) => {
      const node = evt.target
      const data = node.data()
      const renderedPos = node.renderedPosition()
      const rect = containerRef.current?.getBoundingClientRect()
      if (rect) {
        setTooltip({
          visible: true,
          x: renderedPos.x,
          y: renderedPos.y - 35,
          title: data.label,
          subtitle: data.chapter || `${data.grade}年级 · ${data.domain}`,
          meta: '点击打开右侧 AI 标注提问 · 右键唤出追溯菜单',
        })
      }
    })

    cy.on('mouseout', 'node', () => {
      setTooltip((prev) => ({ ...prev, visible: false }))
    })

    cy.on('mouseover', 'edge', (evt: EventObject) => {
      const edge = evt.target
      const data = edge.data()
      const mid = edge.midpoint()
      const rect = containerRef.current?.getBoundingClientRect()
      if (rect) {
        setTooltip({
          visible: true,
          x: mid.x,
          y: mid.y - 15,
          title: data.strength === 'hard' ? '🔒 硬先修（必要依赖）' : '🔗 软先修（辅助拓展）',
          subtitle: data.reason,
        })
      }
    })

    cy.on('mouseout', 'edge', () => {
      setTooltip((prev) => ({ ...prev, visible: false }))
    })

    cyRef.current = cy

    // Auto fit
    cy.ready(() => {
      cy.resize()
      cy.fit(undefined, 35)
    })

    // Container resize observer
    const resizeObserver = new ResizeObserver((entries) => {
      if (entries[0]) {
        const { width, height } = entries[0].contentRect
        setContainerDimensions({ width, height })
      }
      if (cyRef.current) {
        cyRef.current.resize()
      }
    })

    if (containerRef.current) {
      resizeObserver.observe(containerRef.current)
    }

    return () => {
      resizeObserver.disconnect()
      cy.destroy()
      cyRef.current = null
    }
  }, [graphData, loading, onSelectTopic, topicId])

  // Canvas Controls
  const handleZoomIn = () => {
    if (cyRef.current) {
      cyRef.current.zoom(cyRef.current.zoom() * 1.25)
    }
  }

  const handleZoomOut = () => {
    if (cyRef.current) {
      cyRef.current.zoom(cyRef.current.zoom() * 0.8)
    }
  }

  const handleFit = () => {
    if (cyRef.current) {
      cyRef.current.fit(undefined, 30)
    }
  }

  return (
    <div className={`knowledge-graph-pane ${className}`}>
      {/* Top Toolbar: Dual Direction Controls & Actions */}
      <div className="kg-toolbar">
        <div className="kg-toolbar-left">
          {/* Upstream depth control */}
          <div className="kg-depth-control" role="group" aria-label="向上先修层数">
            <span className="kg-label">⬆️ 向上追溯：</span>
            <div className="kg-btn-group">
              {DEPTH_OPTIONS.map((d) => (
                <button
                  key={`up-${d}`}
                  type="button"
                  className={`kg-depth-btn ${upDepth === d ? 'active' : ''}`}
                  onClick={() => setUpDepth(d)}
                  title={
                    d === 0
                      ? '不展示先修节点'
                      : d === 99
                      ? '追溯全部前置根系'
                      : `向上回溯${d}层先修基础`
                  }
                >
                  {d === 0 ? '0层' : d === 99 ? '全部' : `${d}层`}
                </button>
              ))}
            </div>
          </div>

          {/* Downstream depth control */}
          <div className="kg-depth-control" role="group" aria-label="向下延伸层数">
            <span className="kg-label">⬇️ 向下延伸：</span>
            <div className="kg-btn-group">
              {DEPTH_OPTIONS.map((d) => (
                <button
                  key={`down-${d}`}
                  type="button"
                  className={`kg-depth-btn ${downDepth === d ? 'active' : ''}`}
                  onClick={() => setDownDepth(d)}
                  title={
                    d === 0
                      ? '不展示进阶节点'
                      : d === 99
                      ? '延伸全部后续应用'
                      : `向下探索${d}层进阶应用`
                  }
                >
                  {d === 0 ? '0层' : d === 99 ? '全部' : `${d}层`}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Toolbar Right: AI Dialog Trigger & Canvas Actions */}
        <div className="kg-toolbar-right">
          <div className="kg-hint-tag" title="操作提示">
            💡 左键点击节点标注解答 · 右键唤出追溯菜单
          </div>

          <button
            type="button"
            className="kg-ai-dialog-btn"
            onClick={() => setAiModalOpen(true)}
            title="打开当前知识点的全屏 AI 导师对话框"
          >
            <span>🤖 全屏 AI 问答</span>
          </button>

          <div className="kg-actions">
            <button
              type="button"
              className="kg-tool-btn"
              onClick={handleZoomOut}
              title="缩小画面"
            >
              －
            </button>
            <button
              type="button"
              className="kg-tool-btn"
              onClick={handleZoomIn}
              title="放大画面"
            >
              ＋
            </button>
            <button
              type="button"
              className="kg-tool-btn"
              onClick={handleFit}
              title="居中适配全图"
            >
              ⊡
            </button>
          </div>
        </div>
      </div>

      {/* Canvas container */}
      <div
        className="kg-canvas-container"
        onContextMenu={(e) => e.preventDefault()}
      >
        {loading && (
          <div className="kg-loading-overlay">
            <div className="kg-spinner" />
            <span>构建知识拓扑（上溯 {upDepth === 99 ? '全' : upDepth} 层 · 下延 {downDepth === 99 ? '全' : downDepth} 层）...</span>
          </div>
        )}

        {!loading && (!topicId || (graphData && graphData.nodes.length === 0)) && (
          <div className="kg-empty-overlay">
            <span style={{ fontSize: '32px' }}>🌐</span>
            <span>请在左侧目录选择知识点，查看局部先修脉络与依赖拓扑</span>
          </div>
        )}

        <div ref={containerRef} className="kg-canvas" />

        {/* Floating Tooltip */}
        {tooltip.visible && !activeCalloutNode && (
          <div
            className="kg-tooltip"
            style={{
              left: `${tooltip.x}px`,
              top: `${tooltip.y}px`,
            }}
          >
            <div className="kg-tip-title">{tooltip.title}</div>
            <div className="kg-tip-subtitle">{tooltip.subtitle}</div>
            {tooltip.meta && <div className="kg-tip-meta">{tooltip.meta}</div>}
          </div>
        )}

        {/* Non-blocking Floating AI Annotation Callout docked to right of node */}
        {activeCalloutNode && (
          <NodeAICallout
            topicId={activeCalloutNode.topicId}
            edition={edition}
            position={activeCalloutNode.position}
            containerWidth={containerDimensions.width}
            containerHeight={containerDimensions.height}
            onClose={() => {
              setActiveCalloutNode(null)
              if (cyRef.current) {
                cyRef.current.nodes().removeClass('active-callout')
              }
            }}
            onTraceUp={handleTraceUp}
            onExtendDown={handleExtendDown}
            onSetCenter={handleSetCenter}
          />
        )}

        {/* Right-click Context Menu */}
        <NodeContextMenu
          menuState={contextMenu}
          onClose={() => setContextMenu((prev) => ({ ...prev, visible: false }))}
          onTraceUp={handleTraceUp}
          onExtendDown={handleExtendDown}
          onOpenAI={handleOpenAIFromMenu}
          onSetCenter={handleSetCenter}
          onCopyName={(name) => navigator.clipboard.writeText(name)}
        />
      </div>

      {/* Bottom Legend */}
      <div className="kg-legend">
        <div className="kg-legend-item">
          <span className="kg-legend-badge sw-p" />
          <span>小学</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-badge sw-j" />
          <span>初中</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-badge sw-h" />
          <span>高中</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-badge sw-curr" />
          <span>图谱核心</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-badge sw-active" />
          <span>当前标注</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-line sw-hard" />
          <span>硬先修 (必要)</span>
        </div>
        <div className="kg-legend-item">
          <span className="kg-legend-line sw-soft" />
          <span>软先修 (辅助)</span>
        </div>
        <div className="kg-legend-summary">
          {graphData && (
            <span>
              已渲染 <strong>{graphData.total_nodes}</strong> 个关联知识点，
              <strong>{graphData.total_edges}</strong> 条依赖先修边
            </span>
          )}
        </div>
      </div>

      {/* Optional Full-Screen Modal */}
      {aiModalOpen && (
        <NodeAIDialog
          topicId={activeCalloutNode?.topicId || topicId}
          edition={edition}
          isOpen={aiModalOpen}
          onClose={() => setAiModalOpen(false)}
          onSelectTopic={(id) => {
            onSelectTopic(id)
          }}
        />
      )}
    </div>
  )
}
