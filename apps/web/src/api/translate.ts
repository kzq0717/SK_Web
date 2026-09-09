import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 300000,
})

export interface TranslateUploadResult {
  record_id: string
  original_filename: string
  page_count: number
  amount: number
  source_lang: string
  target_lang: string
  target_format: string
  status: string
  preserve_layout: boolean
  message: string
}

export interface TranslateStatusResult {
  record_id: string
  status: string
  page_count: number
  amount: number
  original_filename: string
  source_lang: string
  target_lang: string
  target_format: string
  preserve_layout: boolean
  preview_text?: string
  result_filename?: string
  error_message?: string
  progress_logs?: string[]
  created_at: string
  paid_at?: string
  finished_at?: string
}

export async function uploadTranslateFile(
  file: File,
  sourceLang: string,
  targetLang: string,
  targetFormat: string,
  preserveLayout = true,
): Promise<TranslateUploadResult> {
  const form = new FormData()
  form.append('file', file)
  form.append('source_lang', sourceLang)
  form.append('target_lang', targetLang)
  form.append('target_format', targetFormat)
  form.append('preserve_layout', String(preserveLayout))
  const { data } = await client.post<TranslateUploadResult>('/translate/upload', form)
  return data
}

export async function payTranslate(recordId: string) {
  const { data } = await client.post('/translate/pay', { record_id: recordId })
  return data
}

export async function getTranslateStatus(recordId: string): Promise<TranslateStatusResult> {
  const { data } = await client.get<TranslateStatusResult>(`/translate/status/${recordId}`)
  return data
}

export function getTranslateDownloadUrl(recordId: string) {
  return `/api/translate/download/${recordId}`
}
