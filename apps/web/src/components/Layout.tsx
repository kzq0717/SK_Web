import { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import './Layout.css'

export default function Layout({ children }: { children: ReactNode }) {
  const loc = useLocation()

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
          <span className="nav-disabled">翻译（即将上线）</span>
        </nav>
        <div className="header-status">
          <span className="status-dot" />
          <span>系统在线</span>
        </div>
      </header>
      <main className="main">{children}</main>
    </div>
  )
}
