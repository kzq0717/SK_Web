import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

// 自动拦截注入 Bearer Token
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('sk_auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export interface UserOut {
  user_id: string
  username?: string | null
  nickname: string
  avatar_url: string
  phone?: string | null
  email?: string | null
  role_tag: string
  bio: string
  created_at: string
}

export interface AuthResponse {
  token: string
  user: UserOut
}

export interface SendCodeResponse {
  success: boolean
  message: string
  demo_code?: string | null
}

export interface WeChatQRCodeResponse {
  ticket: string
  qrcode_data: string
  expires_in: number
}

export interface WeChatCheckResponse {
  status: 'pending' | 'scanned' | 'confirmed' | 'expired'
  token?: string | null
  user?: UserOut | null
}

export async function sendVerificationCode(target: string, codeType: 'sms' | 'email' = 'sms'): Promise<SendCodeResponse> {
  const res = await client.post<SendCodeResponse>('/auth/send-code', { target, code_type: codeType })
  return res.data
}

export async function loginByCode(target: string, code: string, codeType: 'sms' | 'email' = 'sms'): Promise<AuthResponse> {
  const res = await client.post<AuthResponse>('/auth/login-code', { target, code, code_type: codeType })
  return res.data
}

export async function loginByPassword(account: string, password: string): Promise<AuthResponse> {
  const res = await client.post<AuthResponse>('/auth/login-password', { account, password })
  return res.data
}

export async function registerAccount(account: string, password: string, nickname?: string, roleTag?: string): Promise<AuthResponse> {
  const res = await client.post<AuthResponse>('/auth/register', { account, password, nickname, role_tag: roleTag })
  return res.data
}

export async function getWeChatQRCode(): Promise<WeChatQRCodeResponse> {
  const res = await client.post<WeChatQRCodeResponse>('/auth/wechat-qrcode')
  return res.data
}

export async function checkWeChatScan(ticket: string): Promise<WeChatCheckResponse> {
  const res = await client.get<WeChatCheckResponse>(`/auth/wechat-check?ticket=${encodeURIComponent(ticket)}`)
  return res.data
}

export async function mockWeChatConfirm(ticket: string, nickname = '微信扫码家长'): Promise<{ success: boolean }> {
  const res = await client.post<{ success: boolean }>(`/auth/wechat-mock-confirm?ticket=${encodeURIComponent(ticket)}&nickname=${encodeURIComponent(nickname)}`)
  return res.data
}

export async function quickDemoLogin(demoRole = '二年级家长'): Promise<AuthResponse> {
  const res = await client.post<AuthResponse>('/auth/quick-demo', { demo_role: demoRole })
  return res.data
}

export async function fetchCurrentUser(): Promise<UserOut> {
  const res = await client.get<UserOut>('/auth/me')
  return res.data
}
