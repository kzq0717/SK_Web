import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import {
  getWeChatQRCode,
  checkWeChatScan,
  mockWeChatConfirm,
  sendVerificationCode,
  loginByCode,
  loginByPassword,
  registerAccount,
  quickDemoLogin,
} from '../api/auth'
import './AuthModal.css'

export default function AuthModal() {
  const { loginModalOpen, closeLoginModal, loginWithData } = useAuth()
  const [tab, setTab] = useState<'wechat' | 'phone' | 'email' | 'password' | 'demo'>('phone')

  // 手机号状态
  const [phone, setPhone] = useState('')
  const [phoneCode, setPhoneCode] = useState('')
  const [phoneCountdown, setPhoneCountdown] = useState(0)

  // 邮箱状态
  const [email, setEmail] = useState('')
  const [emailCode, setEmailCode] = useState('')
  const [emailCountdown, setEmailCountdown] = useState(0)

  // 账号密码状态
  const [account, setAccount] = useState('')
  const [password, setPassword] = useState('')
  const [isRegisterMode, setIsRegisterMode] = useState(false)
  const [nickname, setNickname] = useState('')
  const [roleTag, setRoleTag] = useState('二年级家长')

  // 微信状态
  const [wechatTicket, setWechatTicket] = useState('')
  const [wechatLoading, setWechatLoading] = useState(false)
  const pollTimerRef = useRef<number | null>(null)

  // 提示与加载
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [successMsg, setSuccessMsg] = useState('')

  // 倒计时计时器
  useEffect(() => {
    let t: any = null
    if (phoneCountdown > 0) {
      t = setInterval(() => setPhoneCountdown((c) => c - 1), 1000)
    }
    return () => {
      if (t) clearInterval(t)
    }
  }, [phoneCountdown])

  useEffect(() => {
    let t: any = null
    if (emailCountdown > 0) {
      t = setInterval(() => setEmailCountdown((c) => c - 1), 1000)
    }
    return () => {
      if (t) clearInterval(t)
    }
  }, [emailCountdown])

  // 微信二维码拉取与轮询
  useEffect(() => {
    if (loginModalOpen && tab === 'wechat') {
      setWechatLoading(true)
      getWeChatQRCode()
        .then((res) => {
          setWechatTicket(res.ticket)
        })
        .catch(() => setErrorMsg('获取微信二维码失败'))
        .finally(() => setWechatLoading(false))
    } else {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current)
    }
  }, [loginModalOpen, tab])

  // 微信轮询
  useEffect(() => {
    if (tab === 'wechat' && wechatTicket) {
      pollTimerRef.current = window.setInterval(async () => {
        try {
          const res = await checkWeChatScan(wechatTicket)
          if (res.status === 'confirmed' && res.token && res.user) {
            clearInterval(pollTimerRef.current!)
            loginWithData({ token: res.token, user: res.user })
          }
        } catch {
          // ignore
        }
      }, 2000)
    }
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current)
    }
  }, [tab, wechatTicket, loginWithData])

  if (!loginModalOpen) return null

  // 发送手机验证码
  const handleSendPhoneCode = async () => {
    if (!/^1\d{10}$/.test(phone.trim())) {
      setErrorMsg('请输入正确的 11 位手机号码')
      return
    }
    setErrorMsg('')
    try {
      const res = await sendVerificationCode(phone.trim(), 'sms')
      setPhoneCountdown(60)
      if (res.demo_code) {
        setPhoneCode(res.demo_code)
        setSuccessMsg(`验证码已自动填入: ${res.demo_code} (开发测试便捷模式)`)
      } else {
        setSuccessMsg(res.message)
      }
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '发送失败')
    }
  }

  // 发送邮箱验证码
  const handleSendEmailCode = async () => {
    if (!email.includes('@')) {
      setErrorMsg('请输入正确的邮箱地址')
      return
    }
    setErrorMsg('')
    try {
      const res = await sendVerificationCode(email.trim(), 'email')
      setEmailCountdown(60)
      if (res.demo_code) {
        setEmailCode(res.demo_code)
        setSuccessMsg(`验证码已自动填入: ${res.demo_code} (开发测试便捷模式)`)
      } else {
        setSuccessMsg(res.message)
      }
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '发送失败')
    }
  }

  // 手机登录
  const handlePhoneLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!phone || !phoneCode) {
      setErrorMsg('请填写手机号和验证码')
      return
    }
    setLoading(true)
    setErrorMsg('')
    try {
      const res = await loginByCode(phone.trim(), phoneCode.trim(), 'sms')
      loginWithData(res)
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '登录失败')
    } finally {
      setLoading(false)
    }
  }

  // 邮箱登录
  const handleEmailLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!email || !emailCode) {
      setErrorMsg('请填写邮箱和验证码')
      return
    }
    setLoading(true)
    setErrorMsg('')
    try {
      const res = await loginByCode(email.trim(), emailCode.trim(), 'email')
      loginWithData(res)
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '登录失败')
    } finally {
      setLoading(false)
    }
  }

  // 密码登录 / 注册
  const handlePasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!account || !password) {
      setErrorMsg('请填写账号和密码')
      return
    }
    setLoading(true)
    setErrorMsg('')
    try {
      if (isRegisterMode) {
        const res = await registerAccount(account.trim(), password.trim(), nickname.trim() || undefined, roleTag)
        loginWithData(res)
      } else {
        const res = await loginByPassword(account.trim(), password.trim())
        loginWithData(res)
      }
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '操作失败')
    } finally {
      setLoading(false)
    }
  }

  // 一键快捷体验登录
  const handleQuickDemo = async (role: string) => {
    setLoading(true)
    setErrorMsg('')
    try {
      const res = await quickDemoLogin(role)
      loginWithData(res)
    } catch (e: any) {
      setErrorMsg(e?.response?.data?.detail || e.message || '体验登录失败')
    } finally {
      setLoading(false)
    }
  }

  // 模拟微信扫码成功
  const handleMockWeChat = async () => {
    if (!wechatTicket) return
    try {
      await mockWeChatConfirm(wechatTicket, '微信伴学家长')
      setSuccessMsg('已模拟扫码成功，正在同步登录状态...')
    } catch {
      setErrorMsg('模拟扫码失败')
    }
  }

  return (
    <div className="auth-modal-backdrop" onClick={closeLoginModal}>
      <div className="auth-modal-dialog" onClick={(e) => e.stopPropagation()}>
        <button type="button" className="auth-close-btn" onClick={closeLoginModal}>
          ✕
        </button>

        {/* 头部 */}
        <div className="auth-header">
          <div className="auth-logo-badge">⬡</div>
          <div className="auth-title">登录 SK 伴学空间</div>
          <div className="auth-subtitle">加入家长互助社区 · 共享自制字帖与伴学心得</div>
        </div>

        {/* 选项卡切换 */}
        <div className="auth-nav-tabs">
          <button
            type="button"
            className={`auth-tab-btn ${tab === 'phone' ? 'active' : ''}`}
            onClick={() => {
              setTab('phone')
              setErrorMsg('')
              setSuccessMsg('')
            }}
          >
            📱 手机动态码
          </button>
          <button
            type="button"
            className={`auth-tab-btn ${tab === 'wechat' ? 'active' : ''}`}
            onClick={() => {
              setTab('wechat')
              setErrorMsg('')
              setSuccessMsg('')
            }}
          >
            💬 微信扫码
          </button>
          <button
            type="button"
            className={`auth-tab-btn ${tab === 'email' ? 'active' : ''}`}
            onClick={() => {
              setTab('email')
              setErrorMsg('')
              setSuccessMsg('')
            }}
          >
            ✉️ 邮箱登录
          </button>
          <button
            type="button"
            className={`auth-tab-btn ${tab === 'password' ? 'active' : ''}`}
            onClick={() => {
              setTab('password')
              setErrorMsg('')
              setSuccessMsg('')
            }}
          >
            🔑 密码账号
          </button>
          <button
            type="button"
            className={`auth-tab-btn ${tab === 'demo' ? 'active' : ''}`}
            onClick={() => {
              setTab('demo')
              setErrorMsg('')
              setSuccessMsg('')
            }}
          >
            ⚡ 一键体验
          </button>
        </div>

        {/* 提示消息 */}
        {errorMsg && <div className="auth-msg-box error">⚠️ {errorMsg}</div>}
        {successMsg && <div className="auth-msg-box success">✨ {successMsg}</div>}

        {/* 微信扫码 Tab */}
        {tab === 'wechat' && (
          <div className="wechat-box">
            <div className="wechat-qr-frame">
              {wechatLoading ? (
                <div style={{ color: '#64748b', fontSize: '13px' }}>正在生成微信二维码...</div>
              ) : (
                <svg className="wechat-qr-svg" viewBox="0 0 100 100">
                  <rect width="100" height="100" fill="#ffffff" />
                  <path
                    d="M10 10h30v30h-30z M15 15h20v20h-20z M60 10h30v30h-30z M65 15h20v20h-20z M10 60h30v30h-30z M15 65h20v20h-20z M45 45h10v10h-10z M60 60h10v10h-10z M75 75h10v10h-10z M60 80h10v10h-10z M80 60h10v10h-10z M45 20h10v10h-10z M20 45h10v10h-10z"
                    fill="#10b981"
                  />
                  <circle cx="50" cy="50" r="10" fill="#10b981" />
                </svg>
              )}
            </div>
            <div className="wechat-scan-hint">请打开微信「扫一扫」授权登录</div>
            <button type="button" className="wechat-mock-btn" onClick={handleMockWeChat}>
              ⚡ 点击模拟微信扫码成功 (开发环境即测)
            </button>
          </div>
        )}

        {/* 手机动态码 Tab */}
        {tab === 'phone' && (
          <form className="auth-form" onSubmit={handlePhoneLogin}>
            <div className="auth-field">
              <label className="auth-label">手机号码</label>
              <input
                type="tel"
                className="auth-input"
                placeholder="请输入11位大陆手机号"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                maxLength={11}
              />
            </div>

            <div className="auth-field">
              <label className="auth-label">动态验证码</label>
              <div className="auth-input-group">
                <input
                  type="text"
                  className="auth-input"
                  placeholder="6位短信验证码"
                  value={phoneCode}
                  onChange={(e) => setPhoneCode(e.target.value)}
                  maxLength={6}
                />
                <button
                  type="button"
                  className="auth-code-btn"
                  onClick={handleSendPhoneCode}
                  disabled={phoneCountdown > 0}
                >
                  {phoneCountdown > 0 ? `${phoneCountdown}s 后重发` : '获取验证码'}
                </button>
              </div>
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? '正在登录…' : '登 录 / 自动注册'}
            </button>
            <p style={{ fontSize: '11px', color: '#64748b', textAlign: 'center', marginTop: '4px' }}>
              未注册手机验证后将自动创建 SK 伴学账号
            </p>
          </form>
        )}

        {/* 邮箱登录 Tab */}
        {tab === 'email' && (
          <form className="auth-form" onSubmit={handleEmailLogin}>
            <div className="auth-field">
              <label className="auth-label">电子邮箱</label>
              <input
                type="email"
                className="auth-input"
                placeholder="example@domain.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div className="auth-field">
              <label className="auth-label">邮箱验证码</label>
              <div className="auth-input-group">
                <input
                  type="text"
                  className="auth-input"
                  placeholder="6位数字验证码"
                  value={emailCode}
                  onChange={(e) => setEmailCode(e.target.value)}
                  maxLength={6}
                />
                <button
                  type="button"
                  className="auth-code-btn"
                  onClick={handleSendEmailCode}
                  disabled={emailCountdown > 0}
                >
                  {emailCountdown > 0 ? `${emailCountdown}s 后重发` : '获取验证码'}
                </button>
              </div>
            </div>

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? '正在验证…' : '邮箱免密登录'}
            </button>
          </form>
        )}

        {/* 账号密码 Tab */}
        {tab === 'password' && (
          <form className="auth-form" onSubmit={handlePasswordSubmit}>
            <div className="auth-field">
              <label className="auth-label">账号 / 手机号 / 邮箱</label>
              <input
                type="text"
                className="auth-input"
                placeholder="请输入用户名、手机或邮箱"
                value={account}
                onChange={(e) => setAccount(e.target.value)}
              />
            </div>

            <div className="auth-field">
              <label className="auth-label">登录密码</label>
              <input
                type="password"
                className="auth-input"
                placeholder="至少 6 位密码"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {isRegisterMode && (
              <>
                <div className="auth-field">
                  <label className="auth-label">家长昵称 (选填)</label>
                  <input
                    type="text"
                    className="auth-input"
                    placeholder="例: 轩轩妈妈"
                    value={nickname}
                    onChange={(e) => setNickname(e.target.value)}
                  />
                </div>
                <div className="auth-field">
                  <label className="auth-label">年级身份标签</label>
                  <select
                    className="auth-input"
                    value={roleTag}
                    onChange={(e) => setRoleTag(e.target.value)}
                  >
                    <option value="幼小衔接">幼小衔接家长</option>
                    <option value="一年级家长">一年级家长</option>
                    <option value="二年级家长">二年级家长</option>
                    <option value="三年级家长">三年级家长</option>
                    <option value="四至六年级">中高年级家长</option>
                    <option value="资深教师">一线教研教师</option>
                  </select>
                </div>
              </>
            )}

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? '提交中…' : isRegisterMode ? '立即注册并登录' : '立即登录'}
            </button>

            <div style={{ display: 'flex', justifyContent: 'center', marginTop: '6px' }}>
              <button
                type="button"
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--neon)',
                  fontSize: '12px',
                  cursor: 'pointer',
                }}
                onClick={() => {
                  setIsRegisterMode(!isRegisterMode)
                  setErrorMsg('')
                }}
              >
                {isRegisterMode ? '已有账号？返回直接登录' : '没有账号？点击快速注册'}
              </button>
            </div>
          </form>
        )}

        {/* 一键体验 Tab */}
        {tab === 'demo' && (
          <div className="demo-role-list">
            <p style={{ fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>
              无需手机号与验证码，选择以下示例身份一键登录，立即畅享社区互动发帖与字帖共享：
            </p>

            <div className="demo-role-card" onClick={() => handleQuickDemo('二年级家长')}>
              <div className="demo-role-info">
                <img
                  src="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_01"
                  alt="辰辰妈妈"
                  className="demo-role-avatar"
                />
                <div>
                  <div className="demo-role-name">辰辰妈妈</div>
                  <div className="demo-role-tag">🏷️ 二年级家长</div>
                </div>
              </div>
              <div className="demo-role-desc">专注力与打卡实战心得分享者</div>
            </div>

            <div className="demo-role-card" onClick={() => handleQuickDemo('特级语文教师')}>
              <div className="demo-role-info">
                <img
                  src="https://api.dicebear.com/7.x/bottts/svg?seed=USR_SEED_02"
                  alt="林老师"
                  className="demo-role-avatar"
                />
                <div>
                  <div className="demo-role-name">林老师</div>
                  <div className="demo-role-tag">🏷️ 特级语文教研员</div>
                </div>
              </div>
              <div className="demo-role-desc">二十年教学、字帖与古诗词研究</div>
            </div>

            <div className="demo-role-card" onClick={() => handleQuickDemo('一年级家长')}>
              <div className="demo-role-info">
                <img
                  src="https://api.dicebear.com/7.x/adventurer/svg?seed=USR_SEED_03"
                  alt="浩浩爸爸"
                  className="demo-role-avatar"
                />
                <div>
                  <div className="demo-role-name">浩浩爸爸</div>
                  <div className="demo-role-tag">🏷️ 一年级家长</div>
                </div>
              </div>
              <div className="demo-role-desc">趣味数学与幼小衔接探讨者</div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
