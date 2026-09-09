import { useCallback, useEffect, useRef, useState } from 'react'
import { uploadFile, pay, getStatus, getDownloadUrl, StatusResult } from '../api/convert'
import { fetchPublicConfig, formatPricePerPage, PublicConfig } from '../api/config'
import TechLog from '../components/TechLog'
import './ConvertPage.css'
import '../components/TechLog.css'

const FORMATS = [
  { value: 'markdown', label: 'Markdown' },
  { value: 'pdf', label: 'PDF' },
  { value: 'docx', label: 'Word (DOCX)' },
  { value: 'html', label: 'HTML' },
  { value: 'txt', label: '纯文本 TXT' },
]

type Step = 'upload' | 'config' | 'paying' | 'processing' | 'done' | 'error'

export default function ConvertPage() {
  const [file, setFile] = useState<File | null>(null)
  const [targetFormat, setTargetFormat] = useState('markdown')
  const [recordId, setRecordId] = useState<string | null>(null)
  const [pageCount, setPageCount] = useState(0)
  const [amount, setAmount] = useState(0)
  const [step, setStep] = useState<Step>('upload')
  const [progress, setProgress] = useState(0)
  const [progressText, setProgressText] = useState('')
  const [preview, setPreview] = useState('')
  const [errorMsg, setErrorMsg] = useState('')
  const [qualityWarning, setQualityWarning] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [logs, setLogs] = useState<string[]>([])
  const [showModal, setShowModal] = useState(false)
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
    setQualityWarning('')
    setLogs([])
    setShowModal(false)
    if (pollRef.current) window.clearInterval(pollRef.current)
  }

  const onFile = (f: File | null) => {
    if (!f) return
    setFile(f)
    setStep('config')
    // 本地先估算，真正页数/金额以上传接口返回为准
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

  const startUploadAndPay = async () => {
    if (!file) return
    setStep('paying')
    setProgress(5)
    setProgressText('正在上传文件…')
    try {
      const res = await uploadFile(file, targetFormat)
      setRecordId(res.record_id)
      setPageCount(res.page_count)
      setAmount(res.amount)
      if (res.is_scanned && res.quality_warning) {
        setQualityWarning(res.quality_warning)
        setProgressText('检测到扫描件，将使用 OCR…')
      } else if (res.payment_required === false) {
        setProgressText('上传完成，支付已关闭，直接开始转换…')
      } else {
        setProgressText('上传完成，等待支付确认…')
      }
      setProgress(20)

      await pay(res.record_id)
      setStep('processing')
      setShowModal(true)
      setLogs((prev) => [...prev, '[local] 已提交转换任务，等待引擎回报…'])
      setProgress(30)
      setProgressText(
        res.is_scanned
          ? '正在 OCR 识别扫描件…'
          : res.payment_required === false
            ? '已开始转换…'
            : '支付成功，开始转换…',
      )

      pollRef.current = window.setInterval(async () => {
        try {
          const st: StatusResult = await getStatus(res.record_id)
          if (st.progress_logs?.length) {
            setLogs(st.progress_logs)
          }
          if (st.status === 'processing') {
            setProgress((p) => Math.min(p + 6, 88))
            const last = st.progress_logs?.[st.progress_logs.length - 1]
            setProgressText(last || (st.is_scanned ? '扫描件 OCR 识别中…' : '管线转换中…'))
          } else if (st.status === 'success') {
            if (pollRef.current) window.clearInterval(pollRef.current)
            setProgress(100)
            setProgressText('转换完成')
            setPreview(st.markdown_preview || '')
            if (st.quality_warning) setQualityWarning(st.quality_warning)
            if (st.progress_logs?.length) setLogs(st.progress_logs)
            setStep('done')
            setTimeout(() => setShowModal(false), 600)
          } else if (st.status === 'failed') {
            if (pollRef.current) window.clearInterval(pollRef.current)
            setErrorMsg(st.error_message || '转换失败')
            if (st.progress_logs?.length) setLogs(st.progress_logs)
            setStep('error')
            setShowModal(false)
          }
        } catch {
          // ignore transient
        }
      }, 700)
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || err.message || '请求失败')
      setStep('error')
    }
  }

  return (
    <div className="convert-page">
      <section className="hero">
        <h1>智能文件格式转换</h1>
        <p>上传 → 识别页数 → 支付 → 转换 → 下载 · {cfg ? formatPricePerPage(cfg) : "…"}</p>
      </section>

      {/* Upload */}
      {step === 'upload' && (
        <section className="card">
          <div className="card-header">
            <h2>① 上传文件</h2>
            <span className="badge">PDF / DOCX / MD / TXT / HTML</span>
          </div>
          <div
            className={`upload-zone ${dragOver ? 'dragover' : ''}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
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
            <p>拖拽文件至此处，或 <span className="link">点击选择</span></p>
            <p className="hint">单文件最大 50MB</p>
          </div>
        </section>
      )}

      {/* Config */}
      {(step === 'config' || step === 'paying') && file && (
        <section className="card">
          <div className="card-header">
            <h2>② 确认并支付</h2>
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

          <div className="format-grid">
            {FORMATS.map((f) => (
              <label key={f.value} className="format-opt">
                <input
                  type="radio"
                  name="fmt"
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
              <span>识别页数</span>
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

          <button
            className="btn-primary"
            onClick={startUploadAndPay}
            disabled={step === 'paying'}
          >
            {step === 'paying' ? '处理中…' : '开始转换'}
          </button>
        </section>
      )}

      {/* Progress / Result */}
      {(step === 'processing' || step === 'done' || step === 'error') && (
        <section className="card">
          <div className="card-header">
            <h2>③ 转换进度</h2>
            {recordId && <span className="badge">Record: {recordId}</span>}
          </div>
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
          <p className="progress-text">{progressText}</p>
          <TechLog lines={logs} title="CONVERT PIPELINE" />

          {qualityWarning && (
            <div className="scan-warning" role="alert">
              <strong>扫描件提示</strong>
              <p>{qualityWarning}</p>
            </div>
          )}

          {step === 'done' && (
            <>
              {preview && (
                <div className="preview">
                  <h3>预览</h3>
                  <pre>{preview}</pre>
                </div>
              )}
              <div className="actions">
                <a className="btn-primary" href={getDownloadUrl(recordId!)} download>
                  下载转换后文件
                </a>
                <button className="btn-ghost" onClick={reset}>
                  继续转换
                </button>
              </div>
            </>
          )}

          {step === 'error' && (
            <div className="error-box">
              <p>{errorMsg}</p>
              <TechLog lines={logs} title="ERROR TRACE" />
              <button className="btn-ghost" onClick={reset}>重试</button>
            </div>
          )}
        </section>
      )}

      {showModal && (
        <div className="convert-modal-mask">
          <div className="convert-modal">
            <h3>◈ 实时转换中</h3>
            <p className="modal-sub">管线 intermediate · 请稍候，日志同步刷新</p>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
            <p className="progress-text">{progressText}</p>
            <TechLog lines={logs} title="LIVE STREAM" />
          </div>
        </div>
      )}
    </div>
  )
}
