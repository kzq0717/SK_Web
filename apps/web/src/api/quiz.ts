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

export function printUrl(setId: string, withAnswers = false, showSeq = false): string {
  return `/api/quiz/sets/${setId}/print?answers=${withAnswers ? 1 : 0}&show_seq=${showSeq ? 1 : 0}`
}

export function pdfUrl(setId: string, withAnswers = false, showSeq = false, preview = false): string {
  return `/api/quiz/sets/${setId}/pdf?answers=${withAnswers ? 1 : 0}&show_seq=${showSeq ? 1 : 0}&preview=${preview ? 1 : 0}`
}

/** 打印预览地址：字帖用 inline PDF，数学用 HTML 打印页 */
export function previewUrl(setId: string, skillCode?: string, withAnswers = false, showSeq = false): string {
  if (skillCode === 'zitie') {
    return pdfUrl(setId, false, false, true)
  }
  return printUrl(setId, withAnswers, showSeq)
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
