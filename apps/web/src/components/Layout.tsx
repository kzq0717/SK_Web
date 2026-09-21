import { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import AIAssistant from './AIAssistant'
import AuthModal from './AuthModal'
import { useAuth } from '../context/AuthContext'
import './Layout.css'

export default function Layout({ children }: { children: ReactNode }) {
  const loc = useLocation()
  const { isLoggedIn, user, openLoginModal, logout } = useAuth()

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
          <Link to="/solver" className={loc.pathname.startsWith('/solver') ? 'active' : ''}>
            智能解题
          </Link>
          <Link to="/community" className={loc.pathname.startsWith('/community') ? 'active' : ''}>
            家长社区
          </Link>
        </nav>
        <div className="header-actions">
          <button
            type="button"
            className="header-ai-btn"
            onClick={() => window.dispatchEvent(new CustomEvent('sk-ai-open'))}
            title="唤出 SK AI 智脑助手"
          >
            <span className="ai-btn-sparkle">✨</span>
            <span className="ai-btn-text">AI 智脑</span>
            <span className="ai-btn-dot" />
          </button>

          {isLoggedIn && user ? (
            <div className="header-user-badge">
              <img src={user.avatar_url} alt={user.nickname} className="header-user-avatar" />
              <div className="header-user-info">
                <span className="header-user-name">{user.nickname}</span>
                <span className="header-user-tag">{user.role_tag}</span>
              </div>
              <button type="button" className="btn-logout" onClick={logout} title="退出当前账号">
                退出
              </button>
            </div>
          ) : (
            <button type="button" className="header-login-btn" onClick={openLoginModal}>
              👤 登录 / 注册
            </button>
          )}

          <div className="header-status">
            <span className="status-dot" />
            <span>系统在线</span>
          </div>
        </div>
      </header>
      <main className="main">{children}</main>
      <AIAssistant />
      <AuthModal />
    </div>
  )
}
