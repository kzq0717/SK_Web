import { useState, useMemo, useEffect, useRef } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  annotateText,
  AnnotatedChar,
  AnnotatedParagraph,
  AnnotatorOptions,
  extractUniqueChineseChars,
  generatePairText,
  generatePurePinyinText,
  generateWordHtml,
  pinyinToZhuyin,
  SAMPLE_STORIES,
} from '../utils/pinyinAnnotator'
import './AnnotatorPage.css'

export default function AnnotatorPage() {
  const navigate = useNavigate()

  // 1. 原文内容与选项状态
  const [rawText, setRawText] = useState(SAMPLE_STORIES[0].content)
  const [activeTab, setActiveTab] = useState<'rules' | 'style'>('rules')
  const [options, setOptions] = useState<AnnotatorOptions>({
    toneSandhi: true, // 「一/不」变调
    neutralTone: true, // 轻声自动处理
    erhuaMode: 'char', // 逐字注音
    showHighlight: true, // 易错点高亮
    phoneticType: 'pinyin', // 拼音模式
  })

  // 2. 自定义读音覆盖记录 { [char_id]: 'pinyin' }
  const [customOverrides, setCustomOverrides] = useState<Record<string, string>>({})

  // 3. 排版微调状态
  const [fontSize, setFontSize] = useState(24)
  const [lineHeight, setLineHeight] = useState(2.4)
  const [charGap, setCharGap] = useState(2)
  const [fontFamily, setFontFamily] = useState<'kaiti' | 'songti' | 'heiti'>('kaiti')
  const [pinyinPos, setPinyinPos] = useState<'top' | 'right'>('top')
  const [viewMode, setViewMode] = useState<'paged' | 'continuous'>('paged')
  const [currentPage, setCurrentPage] = useState(1)
  const [isReadingMode, setIsReadingMode] = useState(false)
  const [toastMsg, setToastMsg] = useState('')

  // 4. 浮层修改读音 Popover 状态
  interface PopoverState {
    isOpen: boolean
    x: number
    y: number
    charItem: AnnotatedChar | null
  }
  const [popover, setPopover] = useState<PopoverState>({
    isOpen: false,
    x: 0,
    y: 0,
    charItem: null,
  })
  const [customInputPy, setCustomInputPy] = useState('')

  const fileInputRef = useRef<HTMLInputElement>(null)

  const showToast = (msg: string) => {
    setToastMsg(msg)
    setTimeout(() => setToastMsg(''), 3000)
  }

  // 5. 核心解析与注音生成计算 (Memoized)
  const paragraphs: AnnotatedParagraph[] = useMemo(() => {
    return annotateText(rawText, options, customOverrides)
  }, [rawText, options, customOverrides])

  // 统计字符数
  const totalCharCount = useMemo(() => {
    let cnt = 0
    paragraphs.forEach((p) => {
      cnt += p.chars.filter((c) => c.isZh).length
    })
    return cnt
  }, [paragraphs])

  // 简单估算分页：每页约容纳的段落/字符数（A4 纸张 @ 当前字号）
  const pagesData = useMemo(() => {
    if (viewMode === 'continuous') {
      return [paragraphs]
    }
    // 粗略按字数与行数将段落划分到各 A4 页
    const pages: AnnotatedParagraph[][] = []
    let curPage: AnnotatedParagraph[] = []
    let curWeight = 0
    const maxWeightPerPage = Math.max(180, Math.floor(380 * (24 / fontSize)))

    paragraphs.forEach((p) => {
      const pWeight = Math.max(1, p.chars.length) + 12
      if (curWeight + pWeight > maxWeightPerPage && curPage.length > 0) {
        pages.push(curPage)
        curPage = [p]
        curWeight = pWeight
      } else {
        curPage.push(p)
        curWeight += pWeight
      }
    })
    if (curPage.length > 0 || pages.length === 0) {
      pages.push(curPage)
    }
    return pages
  }, [paragraphs, viewMode, fontSize])

  const totalPages = pagesData.length

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(Math.max(1, totalPages))
    }
  }, [totalPages, currentPage])

  // 监听键盘左右方向键进行阅读翻页
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return
      if (e.key === 'ArrowRight' || e.key === 'PageDown') {
        setCurrentPage((p) => Math.min(totalPages, p + 1))
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        setCurrentPage((p) => Math.max(1, p - 1))
      } else if (e.key === 'Escape' && isReadingMode) {
        setIsReadingMode(false)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [totalPages, isReadingMode])

  // 切换阅读模式的 body class
  useEffect(() => {
    if (isReadingMode) {
      document.body.classList.add('child-reading-active')
    } else {
      document.body.classList.remove('child-reading-active')
    }
    return () => document.body.classList.remove('child-reading-active')
  }, [isReadingMode])

  // 6. 交互式点击修改读音逻辑
  const handleCharClick = (e: React.MouseEvent, charItem: AnnotatedChar) => {
    if (!charItem.isZh || isReadingMode) return
    const rect = e.currentTarget.getBoundingClientRect()
    setPopover({
      isOpen: true,
      x: rect.left + rect.width / 2,
      y: rect.top - 8,
      charItem,
    })
    setCustomInputPy('')
  }

  const applyOverride = (py: string) => {
    if (!popover.charItem) return
    const key = `${popover.charItem.char}_${popover.charItem.id}`
    setCustomOverrides((prev) => ({
      ...prev,
      [key]: py,
      [popover.charItem!.id]: py,
    }))
    setPopover({ isOpen: false, x: 0, y: 0, charItem: null })
    showToast(`已将「${popover.charItem.char}」读音指定为 [${py}]`)
  }

  const resetOverride = () => {
    if (!popover.charItem) return
    const key = `${popover.charItem.char}_${popover.charItem.id}`
    setCustomOverrides((prev) => {
      const next = { ...prev }
      delete next[key]
      delete next[popover.charItem!.id]
      return next
    })
    setPopover({ isOpen: false, x: 0, y: 0, charItem: null })
    showToast(`已重置「${popover.charItem.char}」为系统默认读音`)
  }

  // 7. 导入本地 TXT 文件
  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (evt) => {
      const content = evt.target?.result as string
      if (content) {
        setRawText(content)
        setCustomOverrides({})
        showToast(`成功导入文本「${file.name}」(${content.length}字)`)
      }
    }
    reader.readAsText(file, 'utf-8')
    e.target.value = ''
  }

  // 8. 复制到 Word 富文本
  const copyAsWordRichText = async () => {
    const fontStr =
      fontFamily === 'kaiti'
        ? 'KaiTi, 楷体, STKaiti, serif'
        : fontFamily === 'songti'
          ? 'SimSun, 宋体, serif'
          : 'Microsoft YaHei, 平方, sans-serif'
    const html = generateWordHtml(paragraphs, options, fontSize, fontStr)
    const plain = rawText

    try {
      if (navigator.clipboard && window.ClipboardItem) {
        const item = new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }),
          'text/plain': new Blob([plain], { type: 'text/plain' }),
        })
        await navigator.clipboard.write([item])
        showToast('📋 已复制带注音富文本！可直接粘贴进 Word / WPS 中保留拼音！')
      } else {
        await navigator.clipboard.writeText(plain)
        showToast('已复制纯文本（当前浏览器不支持富文本剪贴板 API）')
      }
    } catch {
      showToast('⚠️ 复制失败，请手动全选复制')
    }
  }

  // 9. 复制字音对照 / 纯拼音
  const copyOtherFormat = (fmt: 'pair' | 'pinyin') => {
    const text =
      fmt === 'pair'
        ? generatePairText(paragraphs, options)
        : generatePurePinyinText(paragraphs, options)
    navigator.clipboard.writeText(text)
    showToast(fmt === 'pair' ? '📋 已复制【字音对照】格式' : '📋 已复制【纯拼音出题】格式')
  }

  // 10. 跨模块生态联动：提取生字一键导入字帖生成练字帖
  const handleExportToQuiz = () => {
    const uniqueChars = extractUniqueChineseChars(paragraphs)
    if (!uniqueChars) {
      showToast('当前文章中没有可提取的汉字')
      return
    }
    // 将提取的汉字暂存并在跳转至 /quiz 时填入
    localStorage.setItem('sk_zitie_prefill', uniqueChars.slice(0, 100))
    window.dispatchEvent(
      new CustomEvent('sk-ai-apply', {
        detail: {
          type: 'fill_zitie',
          content: uniqueChars.slice(0, 80),
        },
      }),
    )
    navigate('/quiz')
  }

  const fontCssFamily =
    fontFamily === 'kaiti'
      ? '"KaiTi", "STKaiti", "楷体", serif'
      : fontFamily === 'songti'
        ? '"SimSun", "Songti SC", "宋体", serif'
        : '"Microsoft YaHei", "PingFang SC", sans-serif'

  return (
    <div className="annotator-page">
      {/* 统一学习中心模式导航栏 */}
      <div className="learning-center-nav">
        <Link to="/quiz?tab=math" className="lc-tab-btn">
          <span>🧮 数学口算练习</span>
        </Link>
        <Link to="/quiz?tab=zitie" className="lc-tab-btn">
          <span>✍️ 语文字帖排版</span>
        </Link>
        <div className="lc-tab-btn active">
          <span>📖 文章注音读物</span>
          <span className="lc-badge">全新</span>
        </div>
      </div>

      {/* 顶栏 Banner */}
      <section className="annotator-hero">
        <div className="annotator-hero-left">
          <span className="hero-icon">📖</span>
          <div className="hero-title-group">
            <h1>
              文章注音读物小助手
              <span className="hero-tag">教材级·纯本地·多音字消歧</span>
            </h1>
            <div className="hero-desc">
              一键为文章加上汉语拼音与注音 · 点字交互改音 · A4 仿真教材排版 · 粘贴至 Word 保留拼音
            </div>
          </div>
        </div>
      </section>

      {/* 退出阅读模式悬浮按钮 */}
      {isReadingMode && (
        <div className="reading-exit-bar">
          <button
            type="button"
            className="btn-exit-reading"
            onClick={() => setIsReadingMode(false)}
            title="退出全屏儿童阅读模式"
          >
            ✕ 退出阅读模式 (Esc)
          </button>
        </div>
      )}

      {/* 双栏工作台 */}
      <main className="annotator-workspace">
        {/* 左侧控制栏 */}
        <aside className="annotator-controls">
          {/* ① 内容与预设卡片 */}
          <div className="ctrl-card">
            <div className="ctrl-card-title">
              <span>① 文章输入与经典选段</span>
              <span className="badge">已载入 {totalCharCount} 个生字</span>
            </div>

            <textarea
              className="input-textarea"
              value={rawText}
              onChange={(e) => {
                setRawText(e.target.value)
                setCustomOverrides({})
              }}
              placeholder="在此粘贴任意文章或课文内容，支持多段落..."
            />

            <div className="textarea-footer">
              <span>共 {rawText.length} 字符</span>
              <span>点击右侧汉字可随时改读音</span>
            </div>

            {/* 经典预设故事 */}
            <div className="story-presets">
              <div className="story-presets-title">🌟 统编教材精选故事一键载入：</div>
              <div className="story-chips">
                {SAMPLE_STORIES.map((story) => (
                  <button
                    key={story.id}
                    type="button"
                    className="story-chip-btn"
                    onClick={() => {
                      setRawText(story.content)
                      setCustomOverrides({})
                      showToast(`已载入《${story.title}》`)
                    }}
                  >
                    {story.title}
                  </button>
                ))}
              </div>
            </div>

            {/* 本地 TXT 上传与清空 */}
            <div className="input-actions">
              <input
                type="file"
                ref={fileInputRef}
                accept=".txt,text/plain"
                onChange={handleFileUpload}
                style={{ display: 'none' }}
              />
              <button
                type="button"
                className="btn-input-act"
                onClick={() => fileInputRef.current?.click()}
              >
                📁 导入本地 TXT
              </button>
              <button
                type="button"
                className="btn-input-act"
                onClick={() => {
                  setRawText('')
                  setCustomOverrides({})
                }}
              >
                🗑️ 清空内容
              </button>
            </div>
          </div>

          {/* ② 注音规则与排版微调卡片 (选项卡收纳，避免扁平化拥挤) */}
          <div className="ctrl-card">
            <div className="tab-switch-row">
              <button
                type="button"
                className={`tab-switch-btn ${activeTab === 'rules' ? 'active' : ''}`}
                onClick={() => setActiveTab('rules')}
              >
                ⚙️ 注音规则
              </button>
              <button
                type="button"
                className={`tab-switch-btn ${activeTab === 'style' ? 'active' : ''}`}
                onClick={() => setActiveTab('style')}
              >
                🎨 排版美化
              </button>
            </div>

            {activeTab === 'rules' ? (
              <div className="tab-content-box">
                <div className="control-item">
                  <label className="switch-lbl">
                    <input
                      type="checkbox"
                      checked={options.toneSandhi}
                      onChange={(e) =>
                        setOptions((prev) => ({ ...prev, toneSandhi: e.target.checked }))
                      }
                    />
                    <span>「一 / 不」变调标注 (一个 yí gè)</span>
                  </label>
                </div>

                <div className="control-item">
                  <label className="switch-lbl">
                    <input
                      type="checkbox"
                      checked={options.neutralTone}
                      onChange={(e) =>
                        setOptions((prev) => ({ ...prev, neutralTone: e.target.checked }))
                      }
                    />
                    <span>常用轻声自动不标调 (妈妈 mā ma)</span>
                  </label>
                </div>

                <div className="control-item">
                  <label className="switch-lbl">
                    <input
                      type="checkbox"
                      checked={options.showHighlight}
                      onChange={(e) =>
                        setOptions((prev) => ({ ...prev, showHighlight: e.target.checked }))
                      }
                    />
                    <span>易错点底纹高亮 (多音字/变调)</span>
                  </label>
                </div>

                <div className="control-item">
                  <span>儿化音标注</span>
                  <select
                    value={options.erhuaMode}
                    onChange={(e) =>
                      setOptions((prev) => ({
                        ...prev,
                        erhuaMode: e.target.value as 'char' | 'standard',
                      }))
                    }
                  >
                    <option value="char">逐字注音 (花儿 huā er)</option>
                    <option value="standard">标准儿化 (花儿 huār)</option>
                  </select>
                </div>

                <div className="control-item">
                  <span>音标类型</span>
                  <select
                    value={options.phoneticType}
                    onChange={(e) =>
                      setOptions((prev) => ({
                        ...prev,
                        phoneticType: e.target.value as 'pinyin' | 'zhuyin',
                      }))
                    }
                  >
                    <option value="pinyin">汉语拼音 (pīn yīn)</option>
                    <option value="zhuyin">注音符号 (ㄅㄆㄇㄈ)</option>
                  </select>
                </div>
              </div>
            ) : (
              <div className="tab-content-box">
                <div className="control-item">
                  <span>汉字字号</span>
                  <input
                    type="range"
                    min="18"
                    max="40"
                    step="2"
                    value={fontSize}
                    onChange={(e) => setFontSize(Number(e.target.value))}
                  />
                  <span className="val-badge">{fontSize}px</span>
                </div>

                <div className="control-item">
                  <span>行间距</span>
                  <input
                    type="range"
                    min="1.8"
                    max="3.4"
                    step="0.2"
                    value={lineHeight}
                    onChange={(e) => setLineHeight(Number(e.target.value))}
                  />
                  <span className="val-badge">{lineHeight.toFixed(1)}</span>
                </div>

                <div className="control-item">
                  <span>字间距</span>
                  <input
                    type="range"
                    min="0"
                    max="8"
                    step="1"
                    value={charGap}
                    onChange={(e) => setCharGap(Number(e.target.value))}
                  />
                  <span className="val-badge">{charGap}px</span>
                </div>

                <div className="control-item">
                  <span>汉字字体</span>
                  <select
                    value={fontFamily}
                    onChange={(e) => setFontFamily(e.target.value as any)}
                  >
                    <option value="kaiti">楷体（贴近课本教材）</option>
                    <option value="songti">宋体（印刷体典雅）</option>
                    <option value="heiti">黑体（清晰醒目）</option>
                  </select>
                </div>

                <div className="control-item">
                  <span>音标位置</span>
                  <select
                    value={pinyinPos}
                    onChange={(e) => setPinyinPos(e.target.value as 'top' | 'right')}
                  >
                    <option value="top">汉字正上方 (标准排版)</option>
                    <option value="right">汉字右侧 (旁落注音)</option>
                  </select>
                </div>
              </div>
            )}
          </div>

          {/* ③ 导出与伴学动作卡片 */}
          <div className="ctrl-card">
            <div className="ctrl-card-title">
              <span>③ 导出与跨模块伴学</span>
            </div>

            <div className="action-grid">
              <button
                type="button"
                className="btn-major-action print"
                onClick={() => window.print()}
                title="A4 标准教材排版直接打印或另存为 PDF"
              >
                <span>🖨️ A4 高清打印 / 导出 PDF</span>
              </button>

              <button
                type="button"
                className="btn-major-action word"
                onClick={copyAsWordRichText}
                title="复制后可直接粘贴至 Microsoft Word 或 WPS，完美保留顶部拼音"
              >
                <span>📋 一键复制到 Word (含注音)</span>
              </button>

              <button
                type="button"
                className="btn-major-action reading"
                onClick={() => setIsReadingMode(true)}
                title="隐藏控制面板，全屏大字交给孩子自主指读"
              >
                <span>📱 进入儿童自主指读模式</span>
              </button>

              <button
                type="button"
                className="btn-major-action quiz-export"
                onClick={handleExportToQuiz}
                title="提取文章中所有不重复的汉字，带入字帖模块练习临摹"
              >
                <span>📥 提取本篇生字 · 生成练字帖</span>
              </button>

              <div className="secondary-copy-row">
                <button
                  type="button"
                  className="btn-sec-action"
                  onClick={() => copyOtherFormat('pair')}
                  title="复制 [汉字 (拼音)] 对照文本，适合导入制卡软件或整理生词表"
                >
                  📝 复制字音对照
                </button>
                <button
                  type="button"
                  className="btn-sec-action"
                  onClick={() => copyOtherFormat('pinyin')}
                  title="仅复制纯拼音文本，适合拼音听写与看拼音写词语出题"
                >
                  🔡 复制纯拼音
                </button>
              </div>
            </div>
          </div>
        </aside>

        {/* 右侧 A4 纸张排版视窗 */}
        <section className="annotator-preview-col">
          {/* 纸张顶部控制栏 */}
          <div className="preview-toolbar">
            <div className="preview-title-wrap">
              <span>📖 A4 仿真教材预览</span>
              {Object.keys(customOverrides).length > 0 && (
                <span className="popover-tag">
                  已手动校正 {Object.keys(customOverrides).length} 个字音
                </span>
              )}
            </div>

            <div className="preview-pager">
              {viewMode === 'paged' && (
                <>
                  <button
                    type="button"
                    className="pager-btn"
                    disabled={currentPage <= 1}
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  >
                    ← 上一页
                  </button>
                  <span className="pager-info">
                    第 {currentPage} / {totalPages} 页
                  </span>
                  <button
                    type="button"
                    className="pager-btn"
                    disabled={currentPage >= totalPages}
                    onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  >
                    下一页 →
                  </button>
                </>
              )}

              <div className="view-mode-switch">
                <button
                  type="button"
                  className={`view-mode-btn ${viewMode === 'paged' ? 'active' : ''}`}
                  onClick={() => setViewMode('paged')}
                >
                  分页翻阅
                </button>
                <button
                  type="button"
                  className={`view-mode-btn ${viewMode === 'continuous' ? 'active' : ''}`}
                  onClick={() => setViewMode('continuous')}
                >
                  连续滚动
                </button>
              </div>
            </div>
          </div>

          {/* 仿真 A4 纸张容器 */}
          <div className="a4-paper-viewport">
            {(viewMode === 'paged'
              ? [pagesData[currentPage - 1] || []]
              : pagesData
            ).map((pageParas, pIdx) => {
              const pageNumber = viewMode === 'paged' ? currentPage : pIdx + 1

              return (
                <div
                  key={pageNumber}
                  className={`a4-paper-sheet ${viewMode === 'continuous' ? 'continuous-mode' : ''}`}
                  style={{
                    fontFamily: fontCssFamily,
                    fontSize: `${fontSize}px`,
                    lineHeight: lineHeight,
                  }}
                >
                  <div className="sheet-content">
                    {pageParas.map((para) => {
                      if (para.chars.length === 0) {
                        return (
                          <p key={para.id} className="annotated-p" style={{ marginBottom: '14px' }}>
                            &nbsp;
                          </p>
                        )
                      }

                      return (
                        <p
                          key={para.id}
                          className="annotated-p"
                          style={{
                            marginBottom: `${Math.round(fontSize * 0.65)}px`,
                            lineHeight: lineHeight,
                          }}
                        >
                          {para.chars.map((item) => {
                            if (!item.isZh) {
                              return (
                                <span key={item.id} className="punct-span">
                                  {item.char}
                                </span>
                              )
                            }

                            const displayPinyin =
                              options.phoneticType === 'zhuyin'
                                ? pinyinToZhuyin(item.pinyin)
                                : item.pinyin

                            const isHighlighted =
                              options.showHighlight &&
                              (item.isPolyphonic || item.isToneSandhi || item.isNeutralTone)

                            return (
                              <span
                                key={item.id}
                                className={`ruby-char-unit ${item.isCustom ? 'custom-fixed' : ''} ${
                                  isHighlighted
                                    ? item.isToneSandhi
                                      ? 'highlight-sandhi'
                                      : 'highlight-poly'
                                    : ''
                                }`}
                                style={{
                                  margin: `0 ${charGap}px`,
                                  flexDirection: pinyinPos === 'right' ? 'row' : 'column',
                                }}
                                onClick={(e) => handleCharClick(e, item)}
                                title={
                                  item.isPolyphonic
                                    ? `多音字 [${item.char}]，点击修改读音`
                                    : `[${item.char}]，点击修改读音`
                                }
                              >
                                <span className="ruby-rt">{displayPinyin}</span>
                                <span className="ruby-rb">{item.char}</span>
                              </span>
                            )
                          })}
                        </p>
                      )
                    })}
                  </div>

                  <div className="sheet-footer">
                    <span>SK 智学伴跑 · 汉语拼音注音读物</span>
                    <span>
                      第 {pageNumber} 页 / 共 {totalPages} 页
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </section>
      </main>

      {/* 交互式点击修改多音字浮层 Popover */}
      {popover.isOpen && popover.charItem && (
        <>
          <div
            className="pinyin-popover-mask"
            onClick={() => setPopover({ isOpen: false, x: 0, y: 0, charItem: null })}
          />
          <div
            className="pinyin-popover-box"
            style={{
              left: `${popover.x}px`,
              top: `${popover.y}px`,
              transform: 'translate(-50%, -100%)',
            }}
          >
            <div className="popover-header">
              <strong>生字「{popover.charItem.char}」</strong>
              <span className="popover-tag">
                {popover.charItem.isPolyphonic ? '多音字' : '修改读音'}
              </span>
            </div>

            <div className="popover-poly-list">
              {popover.charItem.polyphonicList.map((py) => (
                <button
                  key={py}
                  type="button"
                  className={`popover-opt-btn ${popover.charItem!.pinyin === py ? 'current' : ''}`}
                  onClick={() => applyOverride(py)}
                >
                  <span>{py}</span>
                  {popover.charItem!.pinyin === py && <span>✓ 当前</span>}
                </button>
              ))}
            </div>

            <div className="popover-custom-row">
              <input
                type="text"
                className="popover-input"
                placeholder="自定义拼音..."
                value={customInputPy}
                onChange={(e) => setCustomInputPy(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && customInputPy.trim()) {
                    applyOverride(customInputPy.trim())
                  }
                }}
              />
              <button
                type="button"
                className="popover-reset-btn"
                onClick={() => {
                  if (customInputPy.trim()) applyOverride(customInputPy.trim())
                }}
              >
                确定
              </button>
              {popover.charItem.isCustom && (
                <button type="button" className="popover-reset-btn" onClick={resetOverride}>
                  还原
                </button>
              )}
            </div>
          </div>
        </>
      )}

      {/* 提示消息 Toast */}
      {toastMsg && (
        <div
          style={{
            position: 'fixed',
            bottom: '24px',
            left: '50%',
            transform: 'translateX(-50%)',
            background: 'rgba(15, 23, 42, 0.95)',
            border: '1px solid #00e5ff',
            color: '#fff',
            padding: '10px 20px',
            borderRadius: '999px',
            boxShadow: '0 8px 24px rgba(0, 229, 255, 0.3)',
            zIndex: 2000,
            fontSize: '0.88rem',
            fontWeight: 600,
          }}
        >
          {toastMsg}
        </div>
      )}
    </div>
  )
}
