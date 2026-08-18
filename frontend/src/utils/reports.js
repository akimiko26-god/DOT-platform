export function buildQuery(params) {
  const q = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== '' && v != null && v !== undefined) q.set(k, v)
  })
  const s = q.toString()
  return s ? `?${s}` : ''
}

export function fmtReportDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('ru')
}

export function defaultDateFrom() {
  const d = new Date()
  d.setDate(d.getDate() - 30)
  return d.toISOString().slice(0, 10)
}

export function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

export function defaultReportFilters() {
  return {
    date_from: defaultDateFrom(),
    date_to: todayIso(),
    status: '',
    source: '',
  }
}

export function defaultAdminReportFilters() {
  return {
    ...defaultReportFilters(),
    company_id: '',
    is_active: '',
  }
}

export const STATUS_OPTIONS = [
  ['', 'Все статусы'],
  ['new', 'Новая'],
  ['in_progress', 'В работе'],
  ['waiting', 'Ожидает ответа'],
  ['done', 'Выполнена'],
  ['cancelled', 'Отменена'],
]

export const SOURCE_OPTIONS = [
  ['', 'Все источники'],
  ['website', 'Сайт'],
  ['landing', 'Лендинг'],
  ['qr', 'QR'],
  ['form', 'Форма'],
  ['whatsapp', 'WhatsApp'],
  ['telegram', 'Telegram'],
  ['other', 'Другое'],
]

export const ACTIVE_OPTIONS = [
  ['', 'Все'],
  ['true', 'Активные'],
  ['false', 'Неактивные'],
]
