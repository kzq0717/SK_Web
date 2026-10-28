import { useEffect, useRef, useState, useCallback } from 'react'
import cytoscape, { Core, EventObject } from 'cytoscape'
import dagre from 'cytoscape-dagre'
import { fetchTopicGraph, GraphResponse } from '../../api/taxonomy'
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
  className?: string
  initialDepth?: number
}

export default function KnowledgeGraphView({
  topicId,
  edition = 'renjiao_math',
  onSelectTopic,
  className = '',
  initialDepth = 2,
}: KnowledgeGraphViewProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const cyRef = useRef<Core | null>(null)
  const [upDepth, setUpDepth] = useState<number>(initialDepth)
  const [loading, setLoading] = useState<boolean>(true)
  const [graphData, setGraphData] = useState<GraphResponse | null>(null)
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

  // Load graph data from backend
  const loadGraph = useCallback(async () => {
    if (!topicId) return
    setLoading(true)
    try {
      const data = await fetchTopicGraph(topicId, upDepth, 1, edition)
      setGraphData(data)
    } catch (err) {
      console.error('Failed to load knowledge graph', err)
    } finally {
      setLoading(false)
    }
  }, [topicId, upDepth, edition])

  useEffect(() => {
    loadGraph()
  }, [loadGraph])

  // Initialize and update Cytoscape canvas
  useEffect(() => {
    if (!containerRef.current || !graphData || loading) return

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
        nodeSep: 40,
        rankSep: 65,
        padding: 30,
      } as any,
    })

    // Interactions
    cy.on('tap', 'node', (evt: EventObject) => {
      const node = evt.target
      const clickedId = node.id()
      if (clickedId !== topicId) {
        onSelectTopic(clickedId)
      }
    })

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
          meta: data.isCurrent ? '⭐ 当前正在查看的核心知识点' : '点击切换并聚焦此知识点',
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
          title: data.strength === 'hard' ? '🔒 硬先修（强依赖）' : '🔗 软先修（辅助拓展）',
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

    // Listen to container size changes and auto-resize Cytoscape
    const resizeObserver = new ResizeObserver(() => {
      if (cyRef.current) {
        cyRef.current.resize()
        cyRef.current.fit(undefined, 35)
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

  // Controls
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
      {/* Top Toolbar */}
      <div className="kg-toolbar">
        <div className="kg-depth-control" role="group" aria-label="向上先修层数">
          <span className="kg-label">向上追溯：</span>
          <div className="kg-btn-group">
            {[1, 2, 3, 99].map((d) => (
              <button
                key={d}
                type="button"
                className={`kg-depth-btn ${upDepth === d ? 'active' : ''}`}
                onClick={() => setUpDepth(d)}
              >
                {d === 99 ? '全部' : `${d}层`}
              </button>
            ))}
          </div>
        </div>

        <div className="kg-actions">
          <button type="button" className="kg-tool-btn" onClick={handleZoomOut} title="缩小画面">
            －
          </button>
          <button type="button" className="kg-tool-btn" onClick={handleZoomIn} title="放大画面">
            ＋
          </button>
          <button type="button" className="kg-tool-btn" onClick={handleFit} title="居中适配全图">
            ⊡
          </button>
        </div>
      </div>

      {/* Canvas container */}
      <div className="kg-canvas-container">
        {loading && (
          <div className="kg-loading-overlay">
            <div className="kg-spinner" />
            <span>构建知识图谱拓扑网络...</span>
          </div>
        )}
        <div ref={containerRef} className="kg-canvas" />

        {/* Floating Tooltip */}
        {tooltip.visible && (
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
          <span>当前知识点</span>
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
    </div>
  )
}
