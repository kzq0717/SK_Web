import { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import './Layout.css'

export default function Layout({ children }: { children: ReactNode }) {
  const loc = useLocation()
  const isWidePage = loc.pathname.startsWith('/growth-album')

  return (
    <div className="layout">
      <header className="header">
        <div className="logo">
          <span className="logo-icon">⬡</span>
          <span className="logo-text">
            <span className="logo-main">SK</span>
            <span className="logo-sub"> PLATFORM</span>
          </span>
        </div>
        <nav className="nav">
          <Link to="/convert" className={loc.pathname.startsWith('/convert') ? 'active' : ''}>
            文件转换
          </Link>
          <Link to="/translate" className={loc.pathname.startsWith('/translate') ? 'active' : ''}>
            文档翻译
          </Link>
          <Link to="/quiz" className={loc.pathname.startsWith('/quiz') ? 'active' : ''}>
            题目练习
          </Link>
          <Link to="/growth-album" className={loc.pathname.startsWith('/growth-album') ? 'active' : ''}>
            成长纪念册
          </Link>
        </nav>
        <div className="header-status">
          <span className="status-dot" />
          <span>系统在线</span>
        </div>
      </header>
      <main className={`main${isWidePage ? ' main-wide' : ''}`}>{children}</main>
    </div>
  )
}
