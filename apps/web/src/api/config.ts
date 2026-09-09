import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

export interface PublicConfig {
  app_name: string
  app_version: string
  price_per_page: number
  payment_enabled: boolean
  currency: string
  currency_symbol: string
}

let cached: PublicConfig | null = null

export async function fetchPublicConfig(force = false): Promise<PublicConfig> {
  if (cached && !force) return cached
  const { data } = await client.get<PublicConfig>('/config')
  cached = data
  return data
}

export function formatPricePerPage(cfg: PublicConfig): string {
  const n = Number(cfg.price_per_page)
  const price = Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/\.?0+$/, '')
  return `${cfg.currency_symbol}${price} / 页`
}
