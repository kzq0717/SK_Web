import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 300000, // OCR for multi-page scans may take longer
})

export interface UploadResult {
  record_id: string
  original_filename: string
  page_count: number
  amount: number
  target_format: string
  status: string
  is_scanned?: boolean
  quality_warning?: string | null
  payment_required?: boolean
  message: string
}

export interface StatusResult {
  record_id: string
  status: string
  page_count: number
  amount: number
  original_filename: string
  target_format: string
  is_scanned?: boolean
  quality_warning?: string | null
  markdown_preview?: string
  result_filename?: string
  error_message?: string
  progress_logs?: string[]
  created_at: string
  paid_at?: string
  finished_at?: string
}

export async function uploadFile(file: File, targetFormat: string): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', file)
  form.append('target_format', targetFormat)
  const { data } = await client.post<UploadResult>('/convert/upload', form)
  return data
}

export async function pay(recordId: string) {
  const { data } = await client.post('/convert/pay', { record_id: recordId })
  return data
}

export async function getStatus(recordId: string): Promise<StatusResult> {
  const { data } = await client.get<StatusResult>(`/convert/status/${recordId}`)
  return data
}

export function getDownloadUrl(recordId: string) {
  return `/api/convert/download/${recordId}`
}
