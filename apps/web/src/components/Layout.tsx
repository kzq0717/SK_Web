import { ReactNode, useState, useRef, useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import AIAssistant from './AIAssistant'
import AuthModal from './AuthModal'
import { useAuth } from '../context/AuthContext'
import './Layout.css'

export default function Layout({ children }: { children: ReactNode }) {
  const loc = useLocation()
  const { isLoggedIn, user, openLoginModal, logout } = useAuth()
  const [toolsOpen, setToolsOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  const closeTimerRef = useRef<number | null>(null)

  const handleMouseEnter = () => {
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current)
      closeTimerRef.current = null
    }
    setToolsOpen(true)
  }

  const handleMouseLeave = () => {
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current)
    }
    closeTimerRef.current = window.setTimeout(() => {
      setToolsOpen(false)
    }, 200)
  }

  // 监听点击外部关闭下拉框
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setToolsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      if (closeTimerRef.current) {
        window.clearTimeout(closeTimerRef.current)
      }
    }
  }, [])

  const isQuizActive =
    loc.pathname === '/' ||
    loc.pathname.startsWith('/quiz') ||
    loc.pathname.startsWith('/annotator') ||
    loc.pathname.startsWith('/pinyin')
  const isKnowledgeActive = loc.pathname.startsWith('/knowledge')
  const isCommunityActive = loc.pathname.startsWith('/community')
  const isSolverActive = loc.pathname.startsWith('/solver')
  const isGrowthAlbumActive = loc.pathname.startsWith('/growth-album')
  const isToolsActive =
    loc.pathname.startsWith('/convert') ||
    loc.pathname.startsWith('/translate') ||
    loc.pathname.startsWith('/annotator')
  const mainClasses = [
    'main',
    isKnowledgeActive ? 'main-knowledge' : '',
    isGrowthAlbumActive ? 'main-wide' : '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={`layout ${isKnowledgeActive ? 'layout-knowledge' : ''}`}>
      <header className="header">
        <Link to="/" className="logo">
          <span className="logo-icon">⬡</span>
          <span className="logo-text">
            <span className="logo-main">SK</span>
            <span className="logo-sub"> 智学伴跑</span>
          </span>
        </Link>
        <nav className="nav">
          <Link to="/quiz" className={isQuizActive ? 'active' : ''}>
            ✍️ 题目练习
          </Link>
          <Link to="/knowledge" className={isKnowledgeActive ? 'active' : ''}>
            🌐 知识图谱
          </Link>
          <Link to="/community" className={isCommunityActive ? 'active' : ''}>
            💬 家长社区
          </Link>
          <Link to="/solver" className={isSolverActive ? 'active' : ''}>
            ⚡ 智能解题
          </Link>
          <Link to="/growth-album" className={isGrowthAlbumActive ? 'active' : ''}>
            📔 成长纪念册
          </Link>

          {/* 独立实用工具下拉模块 */}
          <div
            className={`nav-dropdown ${isToolsActive ? 'active' : ''}`}
            ref={dropdownRef}
            onMouseEnter={handleMouseEnter}
            onMouseLeave={handleMouseLeave}
          >
            <button
              type="button"
              className={`nav-dropdown-btn ${isToolsActive ? 'active' : ''} ${toolsOpen ? 'open' : ''}`}
              onClick={() => {
                if (closeTimerRef.current) {
                  window.clearTimeout(closeTimerRef.current)
                  closeTimerRef.current = null
                }
                setToolsOpen((prev) => !prev)
              }}
            >
              <span>🛠️ 实用工具</span>
              <span className={`dropdown-arrow ${toolsOpen ? 'up' : ''}`}>▾</span>
            </button>

            {toolsOpen && (
              <div className="nav-dropdown-menu" onClick={() => setToolsOpen(false)}>
                <Link
                  to="/convert"
                  className={`dropdown-item ${loc.pathname.startsWith('/convert') ? 'active' : ''}`}
                >
                  <span className="dropdown-item-icon">📄</span>
                  <div className="dropdown-item-info">
                    <span className="dropdown-item-title">文件转换</span>
                    <span className="dropdown-item-desc">PDF / Word / 格式处理与排版提取</span>
                  </div>
                </Link>
                <Link
                  to="/translate"
                  className={`dropdown-item ${loc.pathname.startsWith('/translate') ? 'active' : ''}`}
                >
                  <span className="dropdown-item-icon">🌐</span>
                  <div className="dropdown-item-info">
                    <span className="dropdown-item-title">文档翻译</span>
                    <span className="dropdown-item-desc">双语对比 / 原版式还原与翻译</span>
                  </div>
                </Link>
                <Link
                  to="/annotator"
                  className={`dropdown-item ${loc.pathname.startsWith('/annotator') ? 'active' : ''}`}
                >
                  <span className="dropdown-item-icon">📖</span>
                  <div className="dropdown-item-info">
                    <span className="dropdown-item-title">文章注音</span>
                    <span className="dropdown-item-desc">一键教材级注音读物与排版打印</span>
                  </div>
                </Link>
              </div>
            )}
          </div>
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
      <main className={mainClasses}>{children}</main>
      <AIAssistant />
      <AuthModal />
    </div>
  )
}
