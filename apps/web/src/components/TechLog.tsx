import { useEffect, useRef } from 'react'
import './TechLog.css'

export default function TechLog({ lines, title = 'SYSTEM LOG' }: { lines: string[]; title?: string }) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [lines])

  return (
    <div className="tech-log">
      <div className="tech-log-header">
        <span className="tech-log-dot" />
        <span>{title}</span>
        <span className="tech-log-count">{lines.length} lines</span>
      </div>
      <div className="tech-log-body">
        {lines.length === 0 ? (
          <div className="tech-log-line muted">// waiting for pipeline events…</div>
        ) : (
          lines.map((line, i) => (
            <div key={i} className="tech-log-line">
              <span className="tech-log-prefix">›</span>
              {line}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
