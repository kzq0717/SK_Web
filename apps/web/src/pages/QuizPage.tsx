import { useEffect, useMemo, useState } from 'react'
import {
  Catalog,
  fetchQuizCatalog,
  generateQuiz,
  listQuizSets,
  pdfUrl,
  printUrl,
  QuizSet,
  QuizSetListItem,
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
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<QuizSet | null>(null)
  const [history, setHistory] = useState<QuizSetListItem[]>([])
  const [showAnswers, setShowAnswers] = useState(false)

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
  }, [])

  const skills = useMemo(() => {
    if (!catalog) return []
    return (catalog.skills[subject] || []).filter((s) => s.grades.includes(grade))
  }, [catalog, subject, grade])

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
      const res = await generateQuiz({
        subject,
        grade,
        skill_code: skillCode,
        count,
        columns,
      })
      setResult(res)
      setShowAnswers(false)
      const list = await listQuizSets()
      setHistory(list)
    } catch (e: any) {
      setError(e?.response?.data?.detail || e.message || '生成失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="quiz-page">
      <section className="hero">
        <h1>题目练习生成</h1>
        <p>选择科目与年级 → 生成练习 → 存档入库 → A4 打印（练习卷 / 答案卷）</p>
      </section>

      <section className="card wizard">
        <div className="card-header">
          <h2>① 选题配置</h2>
          <span className="badge">可扩展 · 当前数学</span>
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
                onClick={() => s.enabled && setSubject(s.code)}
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

        {error && <div className="error-box">{error}</div>}

        <button className="btn-primary" onClick={onGenerate} disabled={loading || !skills.length}>
          {loading ? '生成中…' : '生成练习题'}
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
            <button className="btn-ghost" onClick={() => setShowAnswers((v) => !v)}>
              {showAnswers ? '隐藏答案' : '显示答案'}
            </button>
            <a className="btn-primary" href={printUrl(result.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
              打印练习卷
            </a>
            <a className="btn-primary outline" href={printUrl(result.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
              打印答案卷
            </a>
            <a className="btn-primary" href={pdfUrl(result.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
              导出 PDF 练习卷
            </a>
            <a className="btn-primary outline" href={pdfUrl(result.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
              导出 PDF 答案卷
            </a>
          </div>
          <div className={`preview-grid cols-${result.columns}`}>
            {result.items.map((it) => (
              <div key={it.seq} className="q-item">
                {!noSeq ? <span className="q-no">{it.seq}.</span> : null}
                <span>{it.prompt}</span>
                {showAnswers && <span className="q-ans">→ {it.answer}</span>}
              </div>
            ))}
          </div>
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
    </div>
  )
}
