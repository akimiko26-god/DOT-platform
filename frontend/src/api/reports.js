import { buildQuery } from '../utils/reports'

const API = import.meta.env.VITE_API_URL || '/api'

function getToken() {
  return localStorage.getItem('dot_token')
}

export async function downloadReport(path, params = {}, filename = 'report.xlsx') {
  const token = getToken()
  const qs = buildQuery(params)
  const res = await fetch(`${API}${path}${qs}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Не удалось скачать отчёт')
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
