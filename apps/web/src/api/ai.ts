import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 45000,
})

export interface AIChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
}

export interface SuggestedAction {
  type: 'fill_zitie' | 'fill_math' | 'copy' | 'custom'
  label: string
  payload: string
}

export interface AIChatRequest {
  messages: AIChatMessage[]
  page_context?: 'solver' | 'quiz' | 'translate' | 'convert' | 'community' | 'general'
  api_key?: string
  base_url?: string
  model?: string
  temperature?: number
}

export interface AIChatResponse {
  content: string
  suggested_actions: SuggestedAction[]
  is_fallback: boolean
  model_used: string
}

export interface AITestConnectionRequest {
  api_key: string
  base_url: string
  model: string
}

export interface AITestConnectionResponse {
  success: boolean
  latency_ms: number
  message: string
  model: string
}

export interface AIConfig {
  apiKey: string
  baseUrl: string
  model: string
}

export const DEFAULT_AI_CONFIG: AIConfig = {
  apiKey: '',
  baseUrl: 'https://api.deepseek.com/v1',
  model: 'deepseek-chat',
}

export function getGlobalAIConfig(): AIConfig {
  return {
    apiKey: localStorage.getItem('sk_llm_api_key') || '',
    baseUrl: localStorage.getItem('sk_llm_base_url') || DEFAULT_AI_CONFIG.baseUrl,
    model: localStorage.getItem('sk_llm_model') || DEFAULT_AI_CONFIG.model,
  }
}

export function saveGlobalAIConfig(cfg: AIConfig): void {
  localStorage.setItem('sk_llm_api_key', cfg.apiKey.trim())
  localStorage.setItem('sk_llm_base_url', cfg.baseUrl.trim())
  localStorage.setItem('sk_llm_model', cfg.model.trim())
  window.dispatchEvent(new CustomEvent('sk-ai-config-changed', { detail: cfg }))
}

export async function chatWithAI(req: AIChatRequest): Promise<AIChatResponse> {
  const globalCfg = getGlobalAIConfig()
  const payload: AIChatRequest = {
    ...req,
    api_key: req.api_key || globalCfg.apiKey || undefined,
    base_url: req.base_url || globalCfg.baseUrl || undefined,
    model: req.model || globalCfg.model || undefined,
  }
  const res = await client.post<AIChatResponse>('/ai/chat', payload)
  return res.data
}

export async function testAIConnection(req: AITestConnectionRequest): Promise<AITestConnectionResponse> {
  const res = await client.post<AITestConnectionResponse>('/ai/test-connection', req)
  return res.data
}
