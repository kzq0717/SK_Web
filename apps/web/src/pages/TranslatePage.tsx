import { useCallback, useEffect, useRef, useState } from 'react'
import {
  uploadTranslateFile,
  payTranslate,
  getTranslateStatus,
  getTranslateDownloadUrl,
  TranslateStatusResult,
} from '../api/translate'
import TechLog from '../components/TechLog'
import { fetchPublicConfig, formatPricePerPage, PublicConfig } from '../api/config'
import './ConvertPage.css'
import '../components/TechLog.css'

const FORMATS = [
  { value: 'docx', label: 'Word (DOCX)' },
  { value: 'html', label: 'HTML' },
  { value: 'markdown', label: 'Markdown' },
  { value: 'pdf', label: 'PDF' },
  { value: 'txt', label: '纯文本 TXT' },
]

const LANGS = [
  { value: 'auto', label: '自动检测' },
  { value: 'zh-CN', label: '中文（简体）' },
  { value: 'en', label: '英语' },
  { value: 'ja', label: '日语' },
  { value: 'ko', label: '韩语' },
  { value: 'fr', label: '法语' },
  { value: 'de', label: '德语' },
  { value: 'es', label: '西班牙语' },
  { value: 'ru', label: '俄语' },
]

type Step = 'upload' | 'config' | 'paying' | 'processing' | 'done' | 'error'

export default function TranslatePage() {
  const [file, setFile] = useState<File | null>(null)
  const [sourceLang, setSourceLang] = useState('auto')
  const [targetLang, setTargetLang] = useState('en')
  const [targetFormat, setTargetFormat] = useState('docx')
  const [recordId, setRecordId] = useState<string | null>(null)
  const [pageCount, setPageCount] = useState(0)
  const [amount, setAmount] = useState(0)
  const [step, setStep] = useState<Step>('upload')
  const [progress, setProgress] = useState(0)
  const [progressText, setProgressText] = useState('')
  const [preview, setPreview] = useState('')
  const [errorMsg, setErrorMsg] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [logs, setLogs] = useState<string[]>([])
  const [cfg, setCfg] = useState<PublicConfig | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const pollRef = useRef<number | null>(null)

  useEffect(() => {
    fetchPublicConfig().then(setCfg).catch(() => setCfg(null))
  }, [])

  const reset = () => {
    setFile(null)
    setRecordId(null)
    setPageCount(0)
    setAmount(0)
    setStep('upload')
    setProgress(0)
    setProgressText('')
    setPreview('')
    setErrorMsg('')
    setLogs([])
    if (pollRef.current) window.clearInterval(pollRef.current)
  }

  const onFile = (f: File | null) => {
    if (!f) return
    setFile(f)
    setStep('config')
    const est = Math.max(1, Math.ceil(f.size / 40000))
    setPageCount(est)
    const unit = cfg?.price_per_page ?? 1
    setAmount(Math.round(est * unit * 100) / 100)
  }

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const f = e.dataTransfer.files?.[0]
    if (f) onFile(f)
  }, [])

  const start = async () => {
    if (!file) return
    if (targetLang === 'auto') {
      setErrorMsg('请选择具体的目标语言')
      setStep('error')
      return
    }
    setStep('paying')
    setProgress(5)
    setProgressText('正在上传文件…')
    try {
      const res = await uploadTranslateFile(file, sourceLang, targetLang, targetFormat, true)
      setRecordId(res.record_id)
      setPageCount(res.page_count)
      setAmount(res.amount)
      setProgress(20)
      setProgressText('上传完成，保持版式翻译准备中…')

      await payTranslate(res.record_id)
      setStep('processing')
      setProgress(30)
      setLogs(['[local] 翻译任务已提交…'])
      setProgressText('正在翻译…')

      pollRef.current = window.setInterval(async () => {
        try {
          const st: TranslateStatusResult = await getTranslateStatus(res.record_id)
          const serverLogs = st.progress_logs || []
          if (serverLogs.length) setLogs(serverLogs)
          if (st.status === 'processing' || st.status === 'paid') {
            setProgress((p) => Math.min(p + 4, 90))
            const last = serverLogs[serverLogs.length - 1]
            setProgressText(last || `状态 ${st.status}，处理中…`)
          } else if (st.status === 'success') {
            if (pollRef.current) window.clearInterval(pollRef.current)
            setProgress(100)
            setProgressText('翻译完成')
            setPreview(st.preview_text || '')
            if (st.progress_logs?.length) setLogs(st.progress_logs)
            setStep('done')
          } else if (st.status === 'failed') {
            if (pollRef.current) window.clearInterval(pollRef.current)
            setErrorMsg(st.error_message || '翻译失败')
            if (st.progress_logs?.length) setLogs(st.progress_logs)
            setStep('error')
          }
        } catch {
          /* ignore */
        }
      }, 1200)
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || err.message || '请求失败')
      setStep('error')
    }
  }

  return (
    <div className="convert-page">
      <section className="hero">
        <h1>智能文档翻译</h1>
        <p>上传文档 → 选择语言 → 尽量保持原版式翻译 → 下载 · {cfg ? formatPricePerPage(cfg) : "…"}</p>
      </section>

      {step === 'upload' && (
        <section className="card">
          <div className="card-header">
            <h2>① 上传文件</h2>
            <span className="badge">PDF / DOCX / MD / HTML / TXT</span>
          </div>
          <div
            className={`upload-zone ${dragOver ? 'dragover' : ''}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,.doc,.md,.markdown,.txt,.html,.htm"
              hidden
              onChange={(e) => onFile(e.target.files?.[0] || null)}
            />
            <div className="upload-icon">⬆</div>
            <p>
              拖拽文件至此处，或 <span className="link">点击选择</span>
            </p>
            <p className="hint">将解析文档结构并分段翻译，以尽量保留标题、列表与排版</p>
          </div>
        </section>
      )}

      {(step === 'config' || step === 'paying') && file && (
        <section className="card">
          <div className="card-header">
            <h2>② 语言与输出</h2>
          </div>
          <div className="file-row">
            <div>
              <div className="fname">{file.name}</div>
              <div className="fsize">{(file.size / 1024).toFixed(1)} KB</div>
            </div>
            <button className="btn-ghost" onClick={reset} disabled={step === 'paying'}>
              重新选择
            </button>
          </div>

          <div className="stats" style={{ marginBottom: '1rem' }}>
            <div className="stat">
              <span>源语言</span>
              <select
                value={sourceLang}
                onChange={(e) => setSourceLang(e.target.value)}
                disabled={step === 'paying'}
                style={selectStyle}
              >
                {LANGS.map((l) => (
                  <option key={l.value} value={l.value}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="stat">
              <span>目标语言</span>
              <select
                value={targetLang}
                onChange={(e) => setTargetLang(e.target.value)}
                disabled={step === 'paying'}
                style={selectStyle}
              >
                {LANGS.filter((l) => l.value !== 'auto').map((l) => (
                  <option key={l.value} value={l.value}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="format-grid">
            {FORMATS.map((f) => (
              <label key={f.value} className="format-opt">
                <input
                  type="radio"
                  name="tfmt"
                  value={f.value}
                  checked={targetFormat === f.value}
                  onChange={() => setTargetFormat(f.value)}
                  disabled={step === 'paying'}
                />
                <span>{f.label}</span>
              </label>
            ))}
          </div>

          <div className="stats">
            <div className="stat">
              <span>估算页数</span>
              <strong>{pageCount}</strong>
            </div>
            <div className="stat">
              <span>单价</span>
              <strong>{cfg ? formatPricePerPage(cfg) : '…'}</strong>
            </div>
            <div className="stat highlight">
              <span>应付金额</span>
              <strong>{cfg?.currency_symbol ?? '¥'}{amount}</strong>
            </div>
          </div>

          <button className="btn-primary" onClick={start} disabled={step === 'paying'}>
            {step === 'paying' ? '处理中…' : '开始翻译'}
          </button>
        </section>
      )}

      {(step === 'processing' || step === 'done' || step === 'error') && (
        <section className="card">
          <div className="card-header">
            <h2>③ 翻译进度</h2>
            {recordId && <span className="badge">Record: {recordId}</span>}
          </div>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
          <p className="progress-text">{progressText}</p>
          <TechLog lines={logs} title="TRANSLATE PIPELINE" />

          {step === 'done' && (
            <>
              {preview && (
                <div className="preview">
                  <h3>译文预览</h3>
                  <pre>{preview}</pre>
                </div>
              )}
              <div className="actions">
                <a className="btn-primary" href={getTranslateDownloadUrl(recordId!)} download>
                  下载翻译结果
                </a>
                <button className="btn-ghost" onClick={reset}>
                  继续翻译
                </button>
              </div>
            </>
          )}

          {step === 'error' && (
            <div className="error-box">
              <p>{errorMsg}</p>
              <TechLog lines={logs} title="ERROR TRACE" />
              <button className="btn-ghost" onClick={reset}>
                重试
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

const selectStyle: React.CSSProperties = {
  marginTop: 6,
  width: '100%',
  padding: '0.35rem 0.4rem',
  borderRadius: 8,
  border: '1px solid rgba(0,240,255,0.25)',
  background: 'rgba(0,0,0,0.35)',
  color: '#e2e8f0',
  fontSize: '0.9rem',
}
