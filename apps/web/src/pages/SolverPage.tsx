import { useEffect, useRef, useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  solveHomework,
  refineProblem,
  ProblemItem,
  HomeworkSolveResponse,
} from '../api/solver'
import { useKnowledgeGraph } from '../context/KnowledgeContext'
import './SolverPage.css'

export default function SolverPage() {
  const navigate = useNavigate()
  const { openKnowledge } = useKnowledgeGraph()

  // 核心状态
  const [images, setImages] = useState<string[]>([])
  const [activeImgIdx, setActiveImgIdx] = useState<number>(0)
  const [zoom, setZoom] = useState<number>(1.0)
  const [rotation, setRotation] = useState<number>(0)
  const [styleMode, setStyleMode] = useState<'quick_check' | 'detailed_step' | 'heuristic' | 'custom'>('detailed_step')
  const [customPrompt, setCustomPrompt] = useState<string>('')
  const [promptModalOpen, setPromptModalOpen] = useState(false)

  // 拍照状态
  const [cameraModalOpen, setCameraModalOpen] = useState(false)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)

  // 解题与分析状态
  const [loading, setLoading] = useState(false)
  const [loadingTip, setLoadingTip] = useState('AI 智脑正在审阅试卷...')
  const [solveResult, setSolveResult] = useState<HomeworkSolveResponse | null>(null)
  const [activeProblemIdx, setActiveProblemIdx] = useState(0)

  // 单题追问状态
  const [refineInput, setRefineInput] = useState('')
  const [refineLoading, setRefineLoading] = useState(false)
  const [refineHistory, setRefineHistory] = useState<Record<string, { q: string; a: string }[]>>({})

  // 提示信息
  const [toastMsg, setToastMsg] = useState('')
  const [isDragOver, setIsDragOver] = useState(false)

  const fileInputRef = useRef<HTMLInputElement>(null)
  const refineInputRef = useRef<HTMLInputElement>(null)

  const showToast = (msg: string) => {
    setToastMsg(msg)
    setTimeout(() => setToastMsg(''), 3500)
  }

  // -------------------------------------------------------------------------
  // 图片上传与剪贴板支持
  // -------------------------------------------------------------------------
  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return
    const newImgs: string[] = []
    let count = 0

    Array.from(files).forEach((f) => {
      if (!f.type.startsWith('image/')) return
      const reader = new FileReader()
      reader.onload = (e) => {
        if (e.target?.result) {
          newImgs.push(e.target.result as string)
          count++
          if (count === files.length) {
            setImages((prev) => [...prev, ...newImgs])
            setActiveImgIdx((prev) => (prev === 0 && images.length === 0 ? 0 : prev))
            showToast(`已成功添加 ${newImgs.length} 张作业图片`)
          }
        }
      }
      reader.readAsDataURL(f)
    })
  }

  // 监听剪贴板粘贴事件 (Ctrl+V)
  useEffect(() => {
    const handlePaste = (e: ClipboardEvent) => {
      const items = e.clipboardData?.items
      if (!items) return
      const pastedFiles: File[] = []
      for (let i = 0; i < items.length; i++) {
        if (items[i].type.indexOf('image') !== -1) {
          const blob = items[i].getAsFile()
          if (blob) pastedFiles.push(blob)
        }
      }
      if (pastedFiles.length > 0) {
        e.preventDefault()
        const dt = new DataTransfer()
        pastedFiles.forEach((f) => dt.items.add(f))
        handleFiles(dt.files)
        showToast('📋 已自动读取剪贴板截图')
      }
    }

    window.addEventListener('paste', handlePaste)
    return () => window.removeEventListener('paste', handlePaste)
  }, [images])

  // -------------------------------------------------------------------------
  // 摄像头拍照采集
  // -------------------------------------------------------------------------
  const openCamera = async () => {
    setCameraModalOpen(true)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } },
      })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.play()
      }
    } catch (err: any) {
      showToast('无法启动摄像头：' + (err.message || '未获取到权限'))
      setCameraModalOpen(false)
    }
  }

  const closeCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
      streamRef.current = null
    }
    setCameraModalOpen(false)
  }

  const capturePhoto = () => {
    if (!videoRef.current) return
    const v = videoRef.current
    const canvas = document.createElement('canvas')
    canvas.width = v.videoWidth || 1280
    canvas.height = v.videoHeight || 720
    const ctx = canvas.getContext('2d')
    if (ctx) {
      ctx.drawImage(v, 0, 0, canvas.width, canvas.height)
      const dataUri = canvas.toDataURL('image/jpeg', 0.88)
      setImages((prev) => [...prev, dataUri])
      showToast('📸 拍照完成，已加入待解作业库')
    }
    closeCamera()
  }

  // -------------------------------------------------------------------------
  // 智能解题执行
  // -------------------------------------------------------------------------
  const handleSolve = async (overridePrompt?: string) => {
    if (images.length === 0 && !overridePrompt) {
      showToast('请先上传或拍摄作业试卷图片，或点击演示题体验')
      return
    }

    setLoading(true)
    setSolveResult(null)
    setActiveProblemIdx(0)

    const tips = [
      '🔍 AI 视觉多模态全图审阅中...',
      '📐 正在进行版面切题与题号定位...',
      '🧮 正在按名师解法进行严谨步骤推导...',
      '✨ 正在梳理核心考点与防坑提示...',
    ]
    let tipIdx = 0
    const timer = setInterval(() => {
      tipIdx = (tipIdx + 1) % tips.length
      setLoadingTip(tips[tipIdx])
    }, 1800)

    try {
      const res = await solveHomework({
        images: images,
        text_prompt: overridePrompt || undefined,
        style: styleMode,
        custom_prompt: styleMode === 'custom' ? customPrompt : undefined,
      })
      setSolveResult(res)
      showToast(`🎉 成功解析出 ${res.total_count} 道题目！`)
    } catch (err: any) {
      showToast('解析失败：' + (err.response?.data?.detail || err.message || '网络异常'))
    } finally {
      clearInterval(timer)
      setLoading(false)
    }
  }

  // -------------------------------------------------------------------------
  // 单题追问与改进 (Refine)
  // -------------------------------------------------------------------------
  const handleRefine = async (queryText?: string) => {
    const q = (queryText !== undefined ? queryText : refineInput).trim()
    if (!q || !solveResult || !solveResult.problems[activeProblemIdx]) return

    const currProb = solveResult.problems[activeProblemIdx]
    setRefineLoading(true)
    try {
      const res = await refineProblem({
        problem: currProb,
        user_query: q,
      })

      // 保存历史
      setRefineHistory((prev) => {
        const list = prev[currProb.id] || []
        return {
          ...prev,
          [currProb.id]: [...list, { q, a: res.reply }],
        }
      })
      setRefineInput('')
      showToast('💡 老师已为您完成本题针对性点拨！')
    } catch (err: any) {
      showToast('追问失败：' + (err.message || '网络异常'))
    } finally {
      setRefineLoading(false)
    }
  }

  // -------------------------------------------------------------------------
  // 全键盘人体工程学快捷键系统 (Keyboard Shortcuts)
  // -------------------------------------------------------------------------
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      // 检查当前焦点是否在输入框内部
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase()
      const isInputFocused = tag === 'input' || tag === 'textarea' || (e.target as HTMLElement)?.isContentEditable

      // Esc 键：关闭任意模态窗
      if (e.key === 'Escape') {
        if (cameraModalOpen) closeCamera()
        if (promptModalOpen) setPromptModalOpen(false)
        return
      }

      // Ctrl 组合键 (在任何位置都可以触发)
      if (e.ctrlKey || e.metaKey) {
        if (e.key === '1') {
          e.preventDefault()
          fileInputRef.current?.click()
          return
        }
        if (e.key === '2') {
          e.preventDefault()
          openCamera()
          return
        }
        if (e.key === '3') {
          e.preventDefault()
          handleSolve()
          return
        }
        if (e.key === '4') {
          e.preventDefault()
          handleReset()
          return
        }
        if (e.key === 'x' || e.key === 'X') {
          e.preventDefault()
          setPromptModalOpen(true)
          return
        }
      }

      // 非输入状态下的纯快捷键
      if (!isInputFocused) {
        // 空格键 / Shift+空格：翻看 下一题 / 上一题
        if (e.code === 'Space' && solveResult && solveResult.problems.length > 0) {
          e.preventDefault()
          if (e.shiftKey) {
            setActiveProblemIdx((prev) => (prev > 0 ? prev - 1 : solveResult.problems.length - 1))
          } else {
            setActiveProblemIdx((prev) => (prev < solveResult.problems.length - 1 ? prev + 1 : 0))
          }
          return
        }

        // Tab / Shift+Tab：切换作业原图
        if (e.key === 'Tab' && images.length > 1) {
          e.preventDefault()
          if (e.shiftKey) {
            setActiveImgIdx((prev) => (prev > 0 ? prev - 1 : images.length - 1))
          } else {
            setActiveImgIdx((prev) => (prev < images.length - 1 ? prev + 1 : 0))
          }
          return
        }

        // `/` 键：快速聚焦到追问输入框
        if (e.key === '/') {
          e.preventDefault()
          refineInputRef.current?.focus()
          return
        }
      }
    },
    [solveResult, images, cameraModalOpen, promptModalOpen, styleMode, customPrompt],
  )

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [handleKeyDown])

  const handleReset = () => {
    setImages([])
    setActiveImgIdx(0)
    setSolveResult(null)
    setActiveProblemIdx(0)
    setRefineHistory({})
    setZoom(1.0)
    setRotation(0)
    showToast('已清空重置当前解题工作台')
  }

  const currentProblem: ProblemItem | null =
    solveResult && solveResult.problems[activeProblemIdx] ? solveResult.problems[activeProblemIdx] : null

  return (
    <div className="solver-page">
      {/* 隐藏的图片选择 input */}
      <input
        type="file"
        ref={fileInputRef}
        style={{ display: 'none' }}
        accept="image/*"
        multiple
        onChange={(e) => handleFiles(e.target.files)}
      />

      {/* 顶部控制与风格导航 */}
      <header className="solver-header">
        <div className="solver-title-group">
          <span className="solver-icon">⚡</span>
          <div>
            <div className="solver-title">
              智能解题
              <span className="solver-badge">AI SOLVER</span>
            </div>
            <div className="solver-sub">多模态试卷视觉切题 · 纯键盘人体工程学工作流 · 逐题精讲与交互追问</div>
          </div>
        </div>

        <div className="solver-style-pills">
          <button
            type="button"
            className={`style-pill-btn ${styleMode === 'quick_check' ? 'active' : ''}`}
            onClick={() => setStyleMode('quick_check')}
            title="只出题号与最终得数，适合家长/教师极速核对答案"
          >
            ⚡ 快速批改
          </button>
          <button
            type="button"
            className={`style-pill-btn ${styleMode === 'detailed_step' ? 'active' : ''}`}
            onClick={() => setStyleMode('detailed_step')}
            title="还原原题、详尽分步推导、考点分析与避坑提示"
          >
            🎓 名师精讲
          </button>
          <button
            type="button"
            className={`style-pill-btn ${styleMode === 'heuristic' ? 'active' : ''}`}
            onClick={() => setStyleMode('heuristic')}
            title="不直接给最终答案，给思维突破口与线索提问，启发自主思考"
          >
            💡 启发辅导
          </button>
          <button
            type="button"
            className={`style-pill-btn ${styleMode === 'custom' ? 'active' : ''}`}
            onClick={() => setPromptModalOpen(true)}
            title="设置自定义解题提示词 (快捷键 Ctrl+X)"
          >
            ⚙️ 自定义风格
          </button>
        </div>
      </header>

      {/* 快捷键提示条 (Keyboard Shortcuts Strip) */}
      <div className="solver-shortcuts-bar">
        <div className="shortcut-group">
          <span style={{ color: '#fff', fontWeight: 600 }}>⌨️ 快捷操作：</span>
          <span className="shortcut-item">
            <span className="kbd-key">Ctrl+1</span> 上传试卷
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">Ctrl+2</span> 拍照
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">Ctrl+3</span> 提交解答
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">空格</span> 下一题
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">Shift+空格</span> 上一题
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">Tab</span> 换原图
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">/</span> 追问本题
          </span>
          <span className="shortcut-item">
            <span className="kbd-key">Ctrl+X</span> 提示词
          </span>
        </div>

        <div className="shortcut-actions">
          {images.length > 0 && (
            <button type="button" className="btn-solver-reset" onClick={handleReset}>
              清空重置 (Ctrl+4)
            </button>
          )}
        </div>
      </div>

      {/* 主双栏工作台 (Workspace Split-View) */}
      <div className="solver-workspace">
        {/* 左侧栏：试卷画廊与原图审阅 */}
        <section className="solver-left-panel">
          <div className="panel-card">
            <div className="panel-card-header">
              <span className="panel-card-title">
                <span>📄 作业试卷检阅</span>
                {images.length > 0 && <span className="solver-badge">共 {images.length} 张原图</span>}
              </span>
              <div className="panel-card-actions">
                <button
                  type="button"
                  className="btn-tool"
                  onClick={() => fileInputRef.current?.click()}
                  title="上传作业原图 (Ctrl+1)"
                >
                  📁 上传图片
                </button>
                <button
                  type="button"
                  className="btn-tool"
                  onClick={openCamera}
                  title="启动摄像头拍照 (Ctrl+2)"
                >
                  📷 拍照采集
                </button>
              </div>
            </div>

            {/* 如果还没有上传图片：显示拖拽空状态与示例 */}
            {images.length === 0 ? (
              <div
                className={`dropzone-box ${isDragOver ? 'dragover' : ''}`}
                onDragOver={(e) => {
                  e.preventDefault()
                  setIsDragOver(true)
                }}
                onDragLeave={() => setIsDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setIsDragOver(false)
                  handleFiles(e.dataTransfer.files)
                }}
                onClick={() => fileInputRef.current?.click()}
              >
                <div className="drop-icon">📸</div>
                <div className="drop-title">拖拽试卷图片至此，或点击上传</div>
                <div className="drop-desc">
                  支持多张试卷同时解析，支持微信/网页截图直接按 <span className="kbd-key">Ctrl+V</span> 粘贴
                </div>
                <div className="drop-hint">或点击下方快速载入典型例题体验解题：</div>

                <div style={{ display: 'flex', gap: '8px', marginTop: '14px' }}>
                  <button
                    type="button"
                    className="btn-tool"
                    onClick={(e) => {
                      e.stopPropagation()
                      handleSolve('四则混合运算综合练习')
                    }}
                  >
                    🧮 体验小学数学混合运算
                  </button>
                  <button
                    type="button"
                    className="btn-tool"
                    onClick={(e) => {
                      e.stopPropagation()
                      handleSolve('唐诗杜甫春夜喜雨与成语运用')
                    }}
                  >
                    📖 体验语文名句成语辨析
                  </button>
                </div>
              </div>
            ) : (
              /* 如果已有图片：胶卷缩略图 + 视口放大展示 */
              <>
                {images.length > 1 && (
                  <div className="gallery-filmstrip">
                    {images.map((img, idx) => (
                      <div
                        key={idx}
                        className={`filmstrip-thumb ${activeImgIdx === idx ? 'active' : ''}`}
                        onClick={() => setActiveImgIdx(idx)}
                      >
                        <img src={img} alt={`作业图 ${idx + 1}`} />
                        <span className="thumb-idx">{idx + 1}</span>
                        <button
                          type="button"
                          className="thumb-del"
                          onClick={(e) => {
                            e.stopPropagation()
                            const next = images.filter((_, i) => i !== idx)
                            setImages(next)
                            if (activeImgIdx >= next.length) setActiveImgIdx(Math.max(0, next.length - 1))
                          }}
                          title="删除该图"
                        >
                          ✕
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                <div className="gallery-viewer">
                  {images[activeImgIdx] && (
                    <img
                      src={images[activeImgIdx]}
                      alt="试卷原图"
                      className="viewer-canvas"
                      style={{
                        transform: `scale(${zoom}) rotate(${rotation}deg)`,
                      }}
                    />
                  )}

                  <div className="viewer-toolbar">
                    <button
                      type="button"
                      className="viewer-btn"
                      onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))}
                      title="缩小"
                    >
                      🔍-
                    </button>
                    <button
                      type="button"
                      className="viewer-btn"
                      onClick={() => setZoom(1.0)}
                      title="复位缩放"
                    >
                      {Math.round(zoom * 100)}%
                    </button>
                    <button
                      type="button"
                      className="viewer-btn"
                      onClick={() => setZoom((z) => Math.min(2.5, z + 0.2))}
                      title="放大"
                    >
                      🔍+
                    </button>
                    <button
                      type="button"
                      className="viewer-btn"
                      onClick={() => setRotation((r) => (r + 90) % 360)}
                      title="向右旋转90度"
                    >
                      🔄 旋转
                    </button>
                  </div>
                </div>

                <div style={{ marginTop: '14px', display: 'flex', gap: '10px' }}>
                  <button
                    type="button"
                    className="btn-tool primary"
                    style={{ flex: 1, justifyContent: 'center' }}
                    onClick={() => handleSolve()}
                    disabled={loading}
                  >
                    {loading ? loadingTip : '⚡ 开始智能切题与全解 (Ctrl+3)'}
                  </button>
                </div>
              </>
            )}
          </div>
        </section>

        {/* 右侧栏：沉浸式逐题拆解工作台 */}
        <section className="solver-right-panel">
          <div className="panel-card">
            <div className="panel-card-header">
              <span className="panel-card-title">
                <span>💡 题目深度解析与辅导</span>
                {solveResult && (
                  <span className="solver-badge">
                    第 {activeProblemIdx + 1} / {solveResult.total_count} 题
                  </span>
                )}
              </span>
              {solveResult && (
                <span style={{ fontSize: '11px', color: '#94a3b8' }}>
                  {solveResult.is_fallback ? '🌱 离线教学引擎' : `🤖 ${solveResult.model_used}`}
                </span>
              )}
            </div>

            {/* 加载中状态 */}
            {loading && (
              <div
                style={{
                  flex: 1,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  minHeight: '380px',
                  gap: '16px',
                }}
              >
                <div
                  style={{
                    width: '48px',
                    height: '48px',
                    border: '3px solid rgba(0,240,255,0.2)',
                    borderTopColor: 'var(--neon)',
                    borderRadius: '50%',
                    animation: 'spin 1s linear infinite',
                  }}
                />
                <div style={{ fontSize: '15px', color: '#a5f3fc', fontWeight: 600 }}>{loadingTip}</div>
                <div style={{ fontSize: '12px', color: 'var(--text-dim)' }}>
                  多模态视觉模型正在逐行识读公式、符号与文字...
                </div>
              </div>
            )}

            {/* 未解题时的空白占位 */}
            {!loading && !solveResult && (
              <div
                style={{
                  flex: 1,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  minHeight: '380px',
                  textAlign: 'center',
                  padding: '40px 20px',
                  color: 'var(--text-dim)',
                  gap: '12px',
                }}
              >
                <div style={{ fontSize: '42px', opacity: 0.6 }}>🎓</div>
                <div style={{ fontSize: '16px', fontWeight: 600, color: '#fff' }}>等待提交作业试卷</div>
                <div style={{ fontSize: '13px', maxWidth: '360px', lineHeight: 1.6 }}>
                  左侧上传或拍照完成后，点击「开始智能切题与全解」或按 <span className="kbd-key">Ctrl+3</span>。
                  AI 将自动为您还原题号、梳理分步推导、标明易错陷阱。
                </div>
              </div>
            )}

            {/* 解题完成：逐题展示与追问 */}
            {!loading && solveResult && currentProblem && (
              <div className="problem-card-view">
                {/* 题号切换标签栏 */}
                <div className="problem-nav-tabs">
                  {solveResult.problems.map((p, idx) => (
                    <button
                      key={p.id}
                      type="button"
                      className={`prob-tab-btn ${activeProblemIdx === idx ? 'active' : ''}`}
                      onClick={() => setActiveProblemIdx(idx)}
                      title={`按空格键翻看下一题`}
                    >
                      <span className="prob-tab-idx">#{p.index}</span>
                      <span className="prob-tab-subject">
                        {p.subject === 'math' ? '数学' : p.subject === 'chinese' ? '语文' : '综合'}
                      </span>
                    </button>
                  ))}
                </div>

                {/* 题目头部徽标 */}
                <div className="problem-card-header">
                  <div className="problem-num-badge">
                    <span>第 {currentProblem.index} 题</span>
                    <span className={`subject-badge ${currentProblem.subject}`}>
                      {currentProblem.subject === 'math'
                        ? '数学思维'
                        : currentProblem.subject === 'chinese'
                          ? '语文词汇'
                          : '学科综合'}
                    </span>
                  </div>

                  <span style={{ fontSize: '11px', color: '#64748b' }}>
                    提示：可按 <span className="kbd-key">空格</span> 翻下一题，按 <span className="kbd-key">/</span> 追问
                  </span>
                </div>

                {/* 原题还原卡片 */}
                <div className="question-box">{currentProblem.question}</div>

                {/* 权威答案卡片 */}
                <div className="answer-box">
                  <span className="answer-icon">🎯</span>
                  <div className="answer-content">
                    <div className="answer-label">权威参考解答</div>
                    <div className="answer-text">{currentProblem.answer}</div>
                  </div>
                </div>

                {/* 分步推导 */}
                {currentProblem.steps && currentProblem.steps.length > 0 && (
                  <div className="steps-section">
                    <div className="steps-title">
                      <span>📝 逻辑推理与分步拆解</span>
                    </div>
                    {currentProblem.steps.map((step, sIdx) => (
                      <div key={sIdx} className="step-item">
                        {step}
                      </div>
                    ))}
                  </div>
                )}

                {/* 思路与考点分析 */}
                {currentProblem.analysis && (
                  <div className="analysis-box">
                    <div className="analysis-header">
                      <span>💡 核心考点与解题技巧</span>
                    </div>
                    <div className="analysis-text">{currentProblem.analysis}</div>
                    {currentProblem.key_points && currentProblem.key_points.length > 0 && (
                      <div className="keypoints-list">
                        {currentProblem.key_points.map((kp, kIdx) => (
                          <span key={kIdx} className="keypoint-pill">
                            ⚠️ {kp}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* 跨模块生态联动动作 */}
                <div className="cross-actions-row">
                  <button
                    type="button"
                    className="cross-btn"
                    style={{
                      background: 'linear-gradient(135deg, rgba(2, 132, 199, 0.1), rgba(14, 165, 233, 0.15))',
                      color: '#0284c7',
                      border: '1px solid rgba(56, 189, 248, 0.4)',
                      fontWeight: 600,
                    }}
                    onClick={() => {
                      const fallbackTopic = currentProblem.subject === 'physics' ? 'cnp_j001' : 'cnm_221'
                      openKnowledge(fallbackTopic)
                    }}
                    title="在知识图谱中查看本题考点与前置溯源地基"
                  >
                    🌐 知识图谱溯源
                  </button>
                  {currentProblem.can_export_zitie && (
                    <button
                      type="button"
                      className="cross-btn zitie"
                      onClick={() => {
                        window.dispatchEvent(
                          new CustomEvent('sk-ai-apply', {
                            detail: {
                              type: 'fill_zitie',
                              content: currentProblem.export_payload || currentProblem.question,
                            },
                          }),
                        )
                        showToast('✨ 已将题目词句带入字帖，正在为您跳转...')
                        setTimeout(() => navigate('/quiz'), 500)
                      }}
                      title="将题目中的生字词一键转入小学田字格字帖练习"
                    >
                      📥 一键生成配套字帖练字
                    </button>
                  )}

                  {currentProblem.can_export_math && (
                    <button
                      type="button"
                      className="cross-btn math"
                      onClick={() => {
                        window.dispatchEvent(
                          new CustomEvent('sk-ai-apply', {
                            detail: {
                              type: 'fill_math',
                              content: currentProblem.export_payload || currentProblem.question,
                            },
                          }),
                        )
                        showToast('🧮 正在为您跳转题目练习生成巩固卷...')
                        setTimeout(() => navigate('/quiz'), 500)
                      }}
                      title="针对该知识点一键生成 10 道同类变式巩固练习卷"
                    >
                      🧮 一键生成同类口算练习卷
                    </button>
                  )}
                </div>

                {/* 单题即时追问 (Refine Section) */}
                <div className="refine-section">
                  <div className="refine-title">
                    <span>💬 针对本题深度追问 (按 <span className="kbd-key">/</span> 快速激活)</span>
                  </div>

                  {/* 快捷追问灵感芯片 */}
                  <div className="refine-chips">
                    {[
                      '换一种列方程的解法',
                      '第 2 步代入过程没懂，请详细展开',
                      '这道题学生最容易在哪个细节失分？',
                      '总结一下解此类题目的通用口诀',
                    ].map((chip) => (
                      <button
                        key={chip}
                        type="button"
                        className="refine-chip-btn"
                        onClick={() => handleRefine(chip)}
                        disabled={refineLoading}
                      >
                        {chip}
                      </button>
                    ))}
                  </div>

                  {/* 追问输入框 */}
                  <div className="refine-input-row">
                    <input
                      type="text"
                      ref={refineInputRef}
                      className="refine-input"
                      placeholder="向名师追问本题细节（例：可以用画线段图的方法解释吗？）"
                      value={refineInput}
                      onChange={(e) => setRefineInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          handleRefine()
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="refine-submit-btn"
                      onClick={() => handleRefine()}
                      disabled={refineLoading || !refineInput.trim()}
                    >
                      {refineLoading ? '点拨中…' : '追问'}
                    </button>
                  </div>

                  {/* 历史追问对话记录 */}
                  {refineHistory[currentProblem.id] && refineHistory[currentProblem.id].length > 0 && (
                    <div className="refine-history-box">
                      {refineHistory[currentProblem.id].map((qa, hIdx) => (
                        <div key={hIdx} className="refine-qa-item">
                          <div className="refine-q">❓ 学生提问：{qa.q}</div>
                          <div className="refine-a">{qa.a}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </section>
      </div>

      {/* 拍照采集弹窗 */}
      {cameraModalOpen && (
        <div className="camera-modal-backdrop" onClick={closeCamera}>
          <div className="camera-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="camera-header">
              <h3>📷 试卷拍照采集</h3>
              <button type="button" className="viewer-btn" onClick={closeCamera}>
                ✕
              </button>
            </div>
            <div className="camera-preview-wrap">
              <video ref={videoRef} autoPlay playsInline className="camera-video" />
            </div>
            <div className="camera-footer">
              <span style={{ fontSize: '12px', color: '#94a3b8' }}>请将试卷平铺置于光线充足处拍照</span>
              <button type="button" className="btn-capture" onClick={capturePhoto}>
                📸 拍摄此页
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 自定义解题 Prompt 弹窗 (Ctrl+X) */}
      {promptModalOpen && (
        <div className="camera-modal-backdrop" onClick={() => setPromptModalOpen(false)}>
          <div className="prompt-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="camera-header">
              <h3>⚙️ 自定义解题风格 Prompt</h3>
              <button type="button" className="viewer-btn" onClick={() => setPromptModalOpen(false)}>
                ✕
              </button>
            </div>
            <p style={{ fontSize: '13px', color: '#94a3b8', lineHeight: 1.5 }}>
              您可以输入个性化的解题要求（例如：“请用适合初一学生的代数逻辑”、“选择题不需输出步骤，大题只写核心算式”等）。
            </p>
            <textarea
              className="prompt-textarea"
              placeholder="输入您的特别解题指导要求..."
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <button type="button" className="btn-tool" onClick={() => setPromptModalOpen(false)}>
                取消
              </button>
              <button
                type="button"
                className="btn-tool primary"
                onClick={() => {
                  setStyleMode('custom')
                  setPromptModalOpen(false)
                  showToast('已应用自定义解题风格')
                }}
              >
                保存并生效
              </button>
            </div>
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
            zIndex: 9999,
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            animation: 'fadeIn 0.2s ease-out',
          }}
        >
          {toastMsg}
        </div>
      )}
    </div>
  )
}
