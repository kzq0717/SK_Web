import axios from 'axios'
import { getGlobalAIConfig, AIChatMessage } from './ai'

const client = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

export interface ProblemItem {
  id: string
  index: number
  subject: 'math' | 'chinese' | 'english' | 'physics' | 'chemistry' | 'general'
  question: string
  answer: string
  steps: string[]
  analysis: string
  key_points: string[]
  can_export_zitie: boolean
  can_export_math: boolean
  export_payload?: string | null
}

export interface HomeworkSolveRequest {
  images?: string[]
  text_prompt?: string
  style?: 'quick_check' | 'detailed_step' | 'heuristic' | 'custom'
  custom_prompt?: string
  api_key?: string
  base_url?: string
  model?: string
  temperature?: number
}

export interface HomeworkSolveResponse {
  problems: ProblemItem[]
  total_count: number
  summary: string
  is_fallback: boolean
  model_used: string
}

export interface ProblemRefineRequest {
  problem: ProblemItem
  user_query: string
  history?: AIChatMessage[]
  api_key?: string
  base_url?: string
  model?: string
}

export interface ProblemRefineResponse {
  reply: string
  updated_steps?: string[] | null
  is_fallback: boolean
  model_used: string
}

export async function solveHomework(req: HomeworkSolveRequest): Promise<HomeworkSolveResponse> {
  const globalCfg = getGlobalAIConfig()
  const payload: HomeworkSolveRequest = {
    ...req,
    api_key: req.api_key || globalCfg.apiKey || undefined,
    base_url: req.base_url || globalCfg.baseUrl || undefined,
    model: req.model || globalCfg.model || undefined,
  }
  const res = await client.post<HomeworkSolveResponse>('/ai/solve-homework', payload)
  return res.data
}

export async function refineProblem(req: ProblemRefineRequest): Promise<ProblemRefineResponse> {
  const globalCfg = getGlobalAIConfig()
  const payload: ProblemRefineRequest = {
    ...req,
    api_key: req.api_key || globalCfg.apiKey || undefined,
    base_url: req.base_url || globalCfg.baseUrl || undefined,
    model: req.model || globalCfg.model || undefined,
  }
  const res = await client.post<ProblemRefineResponse>('/ai/refine-problem', payload)
  return res.data
}
