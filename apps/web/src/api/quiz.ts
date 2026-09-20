import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

export interface Catalog {
  subjects: { code: string; label: string; enabled: boolean; icon?: string }[]
  grades: { code: string; label: string; level: number }[]
  skills: Record<
    string,
    {
      code: string
      label: string
      grades: string[]
      default_count: number
      category?: string
      ui?: string
    }[]
  >
}

export interface QuizItem {
  seq: number
  prompt: string
  answer: string
  analysis?: string
}

export interface QuizSet {
  set_id: string
  subject: string
  grade: string
  skill_code: string
  skill_label: string
  title: string
  count: number
  columns: number
  created_at: string
  items: QuizItem[]
}

export interface QuizSetListItem {
  set_id: string
  subject: string
  grade: string
  skill_label: string
  title: string
  count: number
  created_at: string
}

export async function fetchQuizCatalog(): Promise<Catalog> {
  const { data } = await client.get<Catalog>('/quiz/catalog')
  return data
}

export interface StrokeData {
  strokes: string[]
  medians?: number[][][]
}

export async function fetchStrokeData(chars: string): Promise<Record<string, StrokeData | null>> {
  if (!chars) return {}
  const { data } = await client.get<{ data: Record<string, StrokeData | null> }>('/quiz/stroke-data', {
    params: { chars },
  })
  return data.data || {}
}

export async function generateQuiz(body: {
  subject: string
  grade: string
  skill_code: string
  count: number
  columns?: number
  title?: string
  content?: string
  grid_type?: string
  trace?: boolean
  font_path?: string
  style?: string
  dedup?: boolean
  sort_by_strokes?: boolean
  color?: string
  copy_reps?: number
  ignore_punctuation?: boolean
  poem_title?: string
  poem_author?: string
  layout_mode?: string
  layout_format?: string
  fill_page?: string
  bg_style?: string
  font_color?: string
  font_size_scale?: number
  publisher?: string
  semester?: string
}): Promise<QuizSet> {
  const { data } = await client.post<QuizSet>('/quiz/generate', body)
  return data
}

export async function listQuizSets(): Promise<QuizSetListItem[]> {
  const { data } = await client.get<QuizSetListItem[]>('/quiz/sets')
  return data
}

export async function getQuizSet(setId: string): Promise<QuizSet> {
  const { data } = await client.get<QuizSet>(`/quiz/sets/${setId}`)
  return data
}

export function printUrl(
  setId: string,
  withAnswers = false,
  showSeq = false,
  offsetX = 0,
  offsetY = 0,
  fontColor?: string,
  layoutConfig?: string,
  fontSizeScale?: number,
): string {
  let url = `/api/quiz/sets/${setId}/print?answers=${withAnswers ? 1 : 0}&show_seq=${showSeq ? 1 : 0}`
  if (offsetX) url += `&offset_x=${offsetX.toFixed(1)}`
  if (offsetY) url += `&offset_y=${offsetY.toFixed(1)}`
  if (fontColor) url += `&font_color=${encodeURIComponent(fontColor)}`
  if (layoutConfig) url += `&layout_config=${encodeURIComponent(layoutConfig)}`
  if (fontSizeScale) url += `&font_size_scale=${fontSizeScale.toFixed(2)}`
  return url
}

export function pdfUrl(
  setId: string,
  withAnswers = false,
  showSeq = false,
  preview = false,
  offsetX = 0,
  offsetY = 0,
  fontColor?: string,
  layoutConfig?: string,
  fontSizeScale?: number,
): string {
  let url = `/api/quiz/sets/${setId}/pdf?answers=${withAnswers ? 1 : 0}&show_seq=${showSeq ? 1 : 0}&preview=${preview ? 1 : 0}`
  if (offsetX) url += `&offset_x=${offsetX.toFixed(1)}`
  if (offsetY) url += `&offset_y=${offsetY.toFixed(1)}`
  if (fontColor) url += `&font_color=${encodeURIComponent(fontColor)}`
  if (layoutConfig) url += `&layout_config=${encodeURIComponent(layoutConfig)}`
  if (fontSizeScale) url += `&font_size_scale=${fontSizeScale.toFixed(2)}`
  return url
}

/** 拉取 PDF 为 Blob URL，供 iframe 内嵌预览（避免 attachment 触发下载） */
export async function fetchPdfBlobUrl(
  setId: string,
  withAnswers = false,
  showSeq = false,
  offsetX = 0,
  offsetY = 0,
  fontColor?: string,
  layoutConfig?: string,
  fontSizeScale?: number,
): Promise<string> {
  const url = pdfUrl(setId, withAnswers, showSeq, true, offsetX, offsetY, fontColor, layoutConfig, fontSizeScale)
  const res = await fetch(url, { method: 'GET', credentials: 'same-origin' })
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(text || `PDF 加载失败 (${res.status})`)
  }
  const buf = await res.arrayBuffer()
  const blob = new Blob([buf], { type: 'application/pdf' })
  return URL.createObjectURL(blob)
}

export interface SystemFont {
  id: string
  name: string
  path: string
  cjk?: boolean
}

export async function fetchQuizFonts(): Promise<SystemFont[]> {
  const { data } = await client.get<{ fonts: SystemFont[] }>('/quiz/fonts')
  return data.fonts || []
}

export interface TextbookData {
  publisher: string
  publisher_name: string
  grade: string
  semester: string
  title: string
  recognize_chars: string[]
  recognize_text: string
  write_chars: string[]
  write_text: string
  units: Array<{ name: string; chars: string }>
  poems: Array<{ title: string; author: string; content: string }>
  total_recognize: number
  total_write: number
  publishers: Array<{ code: string; name: string; badge: string }>
  semesters: Array<{ code: string; name: string; season: string }>
}

export async function fetchTextbookVocab(
  publisher = 'pep',
  grade = 'g2',
  semester = 'term2',
): Promise<TextbookData> {
  const { data } = await client.get<TextbookData>('/quiz/textbook-vocab', {
    params: { publisher, grade, semester },
  })
  return data
}

export interface AIQueryResult {
  title: string
  content: string
  words: string[]
  explanation: string
  recommended_grid: string
  recommended_style: string
  is_fallback: boolean
  source?: string
}

export async function queryAIWords(params: {
  query: string
  grade?: string
  publisher?: string
  semester?: string
  api_key?: string
  base_url?: string
  model?: string
}): Promise<AIQueryResult> {
  const { data } = await client.post<AIQueryResult>('/quiz/ai-query', params)
  return data
}
