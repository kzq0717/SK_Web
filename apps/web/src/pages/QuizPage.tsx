import { useEffect, useMemo, useState } from 'react'
import {
  Catalog,
  fetchQuizCatalog,
  fetchPdfBlobUrl,
  fetchQuizFonts,
  generateQuiz,
  listQuizSets,
  pdfUrl,
  printUrl,
  QuizSet,
  QuizSetListItem,
  SystemFont,
} from '../api/quiz'
import './QuizPage.css'

export default function QuizPage() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [subject, setSubject] = useState('math')
  const [grade, setGrade] = useState('g2')
  const [skillCode, setSkillCode] = useState('add_sub_within_100')
  const [count, setCount] = useState(30)
  const [columns, setColumns] = useState(2)
  const [noSeq, setNoSeq] = useState(true)
  const [zitieContent, setZitieContent] = useState('春眠不觉晓，处处闻啼鸟。')
  const [gridType, setGridType] = useState('tian')
  const [trace, setTrace] = useState(true)
  const [cellsPerRow, setCellsPerRow] = useState(10)
  const [fonts, setFonts] = useState<SystemFont[]>([])
  const [fontPath, setFontPath] = useState('')
  const [zitieStyle, setZitieStyle] = useState<'trace' | 'stroke'>('trace')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<QuizSet | null>(null)
  const [history, setHistory] = useState<QuizSetListItem[]>([])
  const [showAnswers, setShowAnswers] = useState(false)
  const [previewSrc, setPreviewSrc] = useState<string | null>(null)

  useEffect(() => {
    fetchQuizCatalog()
      .then((c) => {
        setCatalog(c)
        const mathSkills = c.skills.math || []
        const fit = mathSkills.find((s) => s.grades.includes('g2'))
        if (fit) {
          setSkillCode(fit.code)
          setCount(fit.default_count)
        }
      })
      .catch((e) => setError(e.message || '加载目录失败'))
    listQuizSets()
      .then(setHistory)
      .catch(() => {})
    fetchQuizFonts()
      .then((list) => {
        setFonts(list)
        const cjk = list.filter((f) => f.cjk)
        const prefer =
          cjk.find((f) => /楷体|simkai|kai/i.test(f.name + f.path)) ||
          cjk.find((f) => /宋体|simsun|song/i.test(f.name + f.path)) ||
          cjk.find((f) => /微软雅黑|msyh|yahei/i.test(f.name + f.path)) ||
          cjk[0] ||
          list[0]
        if (prefer) setFontPath(prefer.path)
      })
      .catch(() => {})
  }, [])

  const skills = useMemo(() => {
    if (!catalog) return []
    return (catalog.skills[subject] || []).filter((s) => s.grades.includes(grade))
  }, [catalog, subject, grade])

  const isZitie = skillCode === 'zitie'
  const isChinese = subject === 'chinese'

  useEffect(() => {
    if (skills.length && !skills.find((s) => s.code === skillCode)) {
      setSkillCode(skills[0].code)
      setCount(skills[0].default_count)
    }
  }, [skills, skillCode])

  const onGenerate = async () => {
    setLoading(true)
    setError('')
    try {
      const payload = isZitie
        ? {
            subject,
            grade,
            skill_code: 'zitie',
            count: Math.max(1, (zitieContent || '').replace(/\s/g, '').length || 1),
            columns: Math.min(12, Math.max(4, cellsPerRow || 10)),
            content: zitieContent || '',
            grid_type: gridType || 'tian',
            trace: trace !== false,
            font_path: fontPath || undefined,
            style: zitieStyle || 'trace',
          }
        : {
            subject,
            grade,
            skill_code: skillCode,
            count: Math.max(1, count || 30),
            columns: Math.min(4, Math.max(1, columns || 2)),
          }
      const res = await generateQuiz(payload)
      setResult(res)
      setShowAnswers(false)
      const list = await listQuizSets()
      setHistory(list)
    } catch (e: any) {
      const d = e?.response?.data?.detail
      const msg = Array.isArray(d)
        ? d.map((x: any) => (x.loc ? x.loc.join('.') + ': ' : '') + (x.msg || JSON.stringify(x))).join('; ')
        : typeof d === 'string'
          ? d
          : e.message || '生成失败'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="quiz-page">
      <section className="hero">
        <h1>题目练习生成</h1>
        <p>数学口算 / 语文字帖 → 生成 → 存档 → A4 打印或导出 PDF</p>
      </section>

      <section className="card wizard">
        <div className="card-header">
          <h2>① 选题配置</h2>
          <span className="badge">{isChinese ? "语文字帖" : "数学习题"}</span>
        </div>

        <div className="field-row">
          <label>科目</label>
          <div className="chip-group">
            {(catalog?.subjects || []).map((s) => (
              <button
                key={s.code}
                type="button"
                className={`chip ${subject === s.code ? 'active' : ''} ${!s.enabled ? 'disabled' : ''}`}
                disabled={!s.enabled}
                onClick={() => {
                  if (!s.enabled) return
                  setSubject(s.code)
                  if (s.code === 'chinese') setSkillCode('zitie')
                  if (s.code === 'math') setSkillCode('add_sub_within_100')
                }}
                title={s.enabled ? s.label : '即将支持'}
              >
                {s.icon} {s.label}
                {!s.enabled && <em>即将推出</em>}
              </button>
            ))}
          </div>
        </div>

        <div className="field-row">
          <label>年级</label>
          <div className="chip-group">
            {(catalog?.grades || []).map((g) => (
              <button
                key={g.code}
                type="button"
                className={`chip ${grade === g.code ? 'active' : ''}`}
                onClick={() => setGrade(g.code)}
              >
                {g.label}
              </button>
            ))}
          </div>
        </div>

        <div className="field-row">
          <label>题型</label>
          <div className="skill-list">
            {skills.length === 0 && <p className="hint">该年级暂无可用题型</p>}
            {skills.map((sk) => (
              <label key={sk.code} className={`skill-opt ${skillCode === sk.code ? 'on' : ''}`}>
                <input
                  type="radio"
                  name="skill"
                  checked={skillCode === sk.code}
                  onChange={() => {
                    setSkillCode(sk.code)
                    setCount(sk.default_count)
                  }}
                />
                <span>{sk.label}</span>
              </label>
            ))}
          </div>
        </div>


        {isZitie && (
          <>
            <div className="field-row">
              <label>练习文字</label>
              <textarea
                className="zitie-input"
                rows={4}
                value={zitieContent}
                onChange={(e) => setZitieContent(e.target.value)}
                placeholder="输入要练习的汉字、词语或古诗，将按字生成田字格字帖"
              />
              <p className="hint">将按字符生成格子；空格与换行会忽略。适合描红临写。</p>
            </div>
            <div className="field-row inline">
              <div>
                <label>格子类型</label>
                <select value={gridType} onChange={(e) => setGridType(e.target.value)}>
                  <option value="tian">田字格</option>
                  <option value="mi">米字格</option>
                  <option value="fang">方格</option>
                </select>
              </div>
              <div>
                <label>每行格数</label>
                <select value={cellsPerRow} onChange={(e) => setCellsPerRow(Number(e.target.value))}>
                  {[6, 8, 9, 10, 11, 12].map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="check-row">
                <label className="check-label">
                  <input
                    type="checkbox"
                    checked={trace}
                    onChange={(e) => setTrace(e.target.checked)}
                    disabled={zitieStyle === 'stroke'}
                  />
                  描红（浅灰范字）
                </label>
              </div>
            </div>
            <div className="field-row">
              <label>字体样式</label>
              <select value={zitieStyle} onChange={(e) => setZitieStyle(e.target.value as 'trace' | 'stroke')}>
                <option value="trace">描红（完整字浅灰）</option>
                <option value="stroke">按笔画逐步到完整字</option>
              </select>
              <p className="hint">
                「笔画渐进」会为每个字生成多格：第 1 笔 → 第 1～2 笔 → … → 完整字（需联网拉取笔画数据，首次较慢）。
              </p>
            </div>
            <div className="field-row">
              <label>字体（本机）</label>
              <select
                className="font-select"
                value={fontPath}
                onChange={(e) => setFontPath(e.target.value)}
              >
                <option value="">系统默认</option>
                {(fonts.filter((f) => f.cjk).length ? fonts.filter((f) => f.cjk) : fonts).map((f) => (
                  <option key={f.id} value={f.path}>
                    {f.name}
                  </option>
                ))}
              </select>
              <p className="hint">
                优先列出本机中文字体（宋体/楷体/仿宋/微软雅黑等）。列表来自运行后端的电脑 Fonts 目录。
              </p>
            </div>
          </>
        )}

        {!isZitie && (
        <div className="field-row inline">
          <div>
            <label>题量</label>
            <input
              type="number"
              min={1}
              max={200}
              value={count}
              onChange={(e) => setCount(Number(e.target.value) || 10)}
            />
          </div>
          <div>
            <label>A4 分栏</label>
            <select value={columns} onChange={(e) => setColumns(Number(e.target.value))}>
              <option value={1}>1 栏</option>
              <option value={2}>2 栏</option>
              <option value={3}>3 栏</option>
              <option value={4}>4 栏</option>
            </select>
          </div>
          <div className="check-row">
            <label className="check-label">
              <input
                type="checkbox"
                checked={noSeq}
                onChange={(e) => setNoSeq(e.target.checked)}
              />
              不需要序号
            </label>
          </div>
        </div>
        )}

        {error && <div className="error-box">{error}</div>}

        <button className="btn-primary" onClick={onGenerate} disabled={loading || !skills.length}>
          {loading ? '生成中…' : isZitie ? '生成字帖' : '生成练习题'}
        </button>
      </section>

      {result && (
        <section className="card">
          <div className="card-header">
            <h2>② 预览 · {result.title}</h2>
            <span className="badge">{result.set_id}</span>
          </div>
          <p className="meta-line">
            {result.skill_label} · 共 {result.count} 题 · 已写入数据库
          </p>
          <div className="actions">
            {result.skill_code !== 'zitie' && (
              <button className="btn-ghost" onClick={() => setShowAnswers((v) => !v)}>
                {showAnswers ? '隐藏答案' : '显示答案'}
              </button>
            )}
            <button
              className="btn-primary"
              type="button"
              onClick={async () => {
                try {
                  if (result.skill_code === 'zitie') {
                    const blobUrl = await fetchPdfBlobUrl(result.set_id, false, false)
                    setPreviewSrc(blobUrl)
                  } else {
                    setPreviewSrc(printUrl(result.set_id, false, !noSeq))
                  }
                } catch (e: any) {
                  setError(e?.message || '预览加载失败')
                }
              }}
            >
              打印预览
            </button>
            {result.skill_code !== 'zitie' && (
              <>
                <a className="btn-primary outline" href={printUrl(result.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
                  打印练习卷
                </a>
                <a className="btn-primary outline" href={printUrl(result.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
                  打印答案卷
                </a>
              </>
            )}
            <a
              className="btn-primary"
              href={pdfUrl(result.set_id, false, !noSeq)}
              target="_blank"
              rel="noreferrer"
            >
              {result.skill_code === 'zitie' ? '导出字帖 PDF' : '导出 PDF 练习卷'}
            </a>
            {result.skill_code !== 'zitie' && (
              <a className="btn-primary outline" href={pdfUrl(result.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
                导出 PDF 答案卷
              </a>
            )}
          </div>
          {result.skill_code === 'zitie' ? (
            <div className="zitie-preview" style={{ gridTemplateColumns: `repeat(${result.columns || 10}, 1fr)` }}>
              {result.items.map((it) => {
                const meta = Object.fromEntries(
                  (it.analysis || '')
                    .split(';')
                    .filter(Boolean)
                    .map((p) => {
                      const i = p.indexOf('=')
                      return i >= 0 ? [p.slice(0, i), p.slice(i + 1)] : [p, '']
                    }),
                )
                const isStroke = meta.style === 'stroke'
                const stepLabel =
                  isStroke && meta.step && meta.total
                    ? `${meta.step}/${meta.total}`
                    : isStroke && meta.step
                      ? `第${meta.step}笔`
                      : ''
                return (
                  <div key={it.seq} className={`zitie-cell ${isStroke ? 'stroke-step' : ''}`}>
                    <span className="zitie-char">{it.prompt}</span>
                    {stepLabel ? <span className="zitie-step">{stepLabel}</span> : null}
                  </div>
                )
              })}
            </div>
          ) : (
          <div className={`preview-grid cols-${result.columns}`}>
            {result.items.map((it) => (
              <div key={it.seq} className="q-item">
                {!noSeq ? <span className="q-no">{it.seq}.</span> : null}
                <span>{it.prompt}</span>
                {showAnswers && <span className="q-ans">→ {it.answer}</span>}
              </div>
            ))}
          </div>
          )}
        </section>
      )}

      {history.length > 0 && (
        <section className="card">
          <div className="card-header">
            <h2>③ 历史练习</h2>
          </div>
          <ul className="history-list">
            {history.map((h) => (
              <li key={h.set_id}>
                <div>
                  <strong>{h.title}</strong>
                  <span className="sub">
                    {h.skill_label} · {h.count} 题 · {new Date(h.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="hist-actions">
                  <a href={printUrl(h.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
                    打印
                  </a>
                  <a href={pdfUrl(h.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
                    PDF
                  </a>
                  <a href={pdfUrl(h.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
                    答案PDF
                  </a>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {previewSrc && (
        <div
          className="preview-modal"
          onClick={() => {
            if (previewSrc && previewSrc.startsWith('blob:')) {
              URL.revokeObjectURL(previewSrc)
            }
            setPreviewSrc(null)
          }}
        >
          <div className="preview-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="preview-toolbar">
              <strong>打印预览</strong>
              <div className="preview-toolbar-actions">
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => {
                    const frame = document.getElementById('sk-print-frame') as
                      | HTMLIFrameElement
                      | HTMLEmbedElement
                      | null
                    try {
                      const win = (frame as HTMLIFrameElement)?.contentWindow
                      if (win) {
                        win.focus()
                        win.print()
                        return
                      }
                    } catch {
                      /* ignore */
                    }
                    // PDF embed：新窗口打开后用户可 Ctrl+P
                    window.open(previewSrc || '', '_blank')
                  }}
                >
                  打印
                </button>
                <a className="btn-primary outline" href={previewSrc || '#'} target="_blank" rel="noreferrer">
                  新窗口打开
                </a>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => {
                    if (previewSrc && previewSrc.startsWith('blob:')) {
                      URL.revokeObjectURL(previewSrc)
                    }
                    setPreviewSrc(null)
                  }}
                >
                  关闭
                </button>
              </div>
            </div>
            {previewSrc?.startsWith('blob:') || previewSrc?.includes('/pdf') ? (
              <embed
                id="sk-print-frame"
                title="print-preview"
                src={previewSrc || undefined}
                type="application/pdf"
                className="preview-frame"
              />
            ) : (
              <iframe
                id="sk-print-frame"
                title="print-preview"
                src={previewSrc || undefined}
                className="preview-frame"
              />
            )}
          </div>
        </div>
      )}
    </div>
  )
}
