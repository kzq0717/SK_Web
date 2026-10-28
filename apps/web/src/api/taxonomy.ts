import axios from 'axios'
import { getGlobalAIConfig } from './ai'

const client = axios.create({
  baseURL: '/api/taxonomy',
  timeout: 30000,
})

export interface EditionMeta {
  id: string
  label: string
  status: string
  subject: string
  description: string
}

export interface EditionInfo {
  edition_id: string
  edition_label: string
  grade?: number
  term?: string
  unit?: string
  chapter?: string
  is_mapped: boolean
  note?: string
}

export interface TopicSummary {
  id: string
  name: string
  subject: string
  stage: 'p' | 'j' | 'h'
  grade: number
  semester: string
  chapter: string
  domain: string
  type?: string
  prerequisite_count: number
  dependent_count: number
  edition_info?: EditionInfo
}

export interface TopicEdgeInfo {
  topic: TopicSummary
  strength: 'hard' | 'soft'
  reason?: string
}

export interface TopicDetail {
  id: string
  name: string
  subject: string
  stage: 'p' | 'j' | 'h'
  grade: number
  semester: string
  chapter: string
  domain: string
  type?: string
  description?: string
  mastery_criteria: string[]
  diagnostic_question?: {
    question: string
    answer?: string
    options?: string[]
    steps?: string[]
  }
  standards: Array<{
    id: string
    confidence?: string
    note?: string
    text?: string
    title?: string
    domain?: string
    page_or_ref?: string
  }>
  root_reason?: string
  prerequisites: TopicEdgeInfo[]
  dependents: TopicEdgeInfo[]
  edition_info: EditionInfo
}

export interface GraphNode {
  id: string
  name: string
  subject: string
  stage: 'p' | 'j' | 'h'
  grade: number
  semester: string
  domain: string
  chapter: string
  is_current: boolean
  edition_chapter?: string
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  strength: 'hard' | 'soft'
  reason?: string
}

export interface GraphResponse {
  center_id: string
  nodes: GraphNode[]
  edges: GraphEdge[]
  total_nodes: number
  total_edges: number
}

export interface MetaResponse {
  subjects: Array<{ id: string; name: string; icon: string }>
  editions: EditionMeta[]
  domains_by_subject: Record<string, string[]>
  total_topics: number
  total_dependencies: number
}

export interface AIExpandRequest {
  topic_id: string
  edition?: string
  expand_type: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom'
  custom_prompt?: string
  api_key?: string
  base_url?: string
  model?: string
  temperature?: number
}

export interface AIExpandResponse {
  topic_id: string
  topic_name: string
  expand_type: string
  content: string
  model_used: string
  is_fallback: boolean
}

export async function fetchTaxonomyMeta(): Promise<MetaResponse> {
  const res = await client.get<MetaResponse>('/meta')
  return res.data
}

export async function fetchTaxonomyTopics(params: {
  subject?: string
  stage?: string
  grade?: number
  domain?: string
  keyword?: string
  edition?: string
  limit?: number
}): Promise<TopicSummary[]> {
  const res = await client.get<TopicSummary[]>('/topics', { params })
  return res.data
}

export async function fetchTopicDetail(topicId: string, edition = 'renjiao_math'): Promise<TopicDetail> {
  const res = await client.get<TopicDetail>(`/topic/${encodeURIComponent(topicId)}`, {
    params: { edition },
  })
  return res.data
}

export async function fetchTopicGraph(
  topicId: string,
  upDepth = 2,
  downDepth = 1,
  edition = 'renjiao_math'
): Promise<GraphResponse> {
  const res = await client.get<GraphResponse>(`/graph/${encodeURIComponent(topicId)}`, {
    params: { up_depth: upDepth, down_depth: downDepth, edition },
  })
  return res.data
}

export async function expandTopicWithAI(payload: {
  topic_id: string
  edition?: string
  expand_type: 'intuitive_explain' | 'prerequisite_analysis' | 'exam_pitfalls' | 'practice_generator' | 'custom'
  custom_prompt?: string
}): Promise<AIExpandResponse> {
  const aiConfig = getGlobalAIConfig()
  const body: AIExpandRequest = {
    ...payload,
    api_key: aiConfig.apiKey,
    base_url: aiConfig.baseUrl,
    model: aiConfig.model,
  }
  const res = await client.post<AIExpandResponse>('/ai-expand', body)
  return res.data
}
