import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { downloadReport } from '../api/reports'
import ReportTable, { ReportKpiGrid } from '../components/ReportTable'
import {
  ACTIVE_OPTIONS,
  defaultAdminReportFilters,
  fmtReportDate,
  SOURCE_OPTIONS,
  STATUS_OPTIONS,
} from '../utils/reports'

const TABS = [
  ['summary', 'Сводка платформы'],
  ['owners', 'Владельцы'],
  ['companies', 'Компании'],
  ['employees', 'Сотрудники'],
  ['leads', 'Заявки'],
]

export default function AdminReports({ companies = [] }) {
  const [tab, setTab] = useState('summary')
  const [filters, setFilters] = useState(defaultAdminReportFilters())
  const [dataByTab, setDataByTab] = useState({})
  const [busy, setBusy] = useState(false)
  const [loadError, setLoadError] = useState('')

  const data = dataByTab[tab]

  const queryParams = {
    date_from: filters.date_from,
    date_to: filters.date_to,
    status: filters.status,
    source: filters.source,
    company_id: filters.company_id,
    is_active: filters.is_active,
  }

  const load = useCallback(() => {
    setBusy(true)
    setLoadError('')
    const qs = new URLSearchParams()
    Object.entries(queryParams).forEach(([k, v]) => { if (v) qs.set(k, v) })
    const q = qs.toString()
    const path = `/admin/reports/${tab}${q ? `?${q}` : ''}`
    api(path)
      .then((result) => setDataByTab((prev) => ({ ...prev, [tab]: result })))
      .catch((e) => setLoadError(e.message))
      .finally(() => setBusy(false))
  }, [tab, filters.date_from, filters.date_to, filters.status, filters.source, filters.company_id, filters.is_active])

  useEffect(load, [load])

  const resetFilters = () => setFilters(defaultAdminReportFilters())

  const exportXlsx = async () => {
    try {
      await downloadReport('/admin/reports/export.xlsx', { report: tab, ...queryParams }, `admin_${tab}.xlsx`)
    } catch (e) {
      alert(e.message)
    }
  }

  const ownerColumns = [
    { key: 'full_name', label: 'Владелец' },
    { key: 'email', label: 'Email' },
    { key: 'companies_count', label: 'Компаний' },
    { key: 'companies_active', label: 'Активных' },
    { key: 'leads_total', label: 'Заявок' },
    { key: 'is_online', label: 'Онлайн', render: (v) => (v ? 'Да' : 'Нет') },
    { key: 'company_names', label: 'Компании', className: 'cell-break' },
  ]

  const companyColumns = [
    { key: 'name', label: 'Компания' },
    { key: 'owner_name', label: 'Владелец' },
    { key: 'leads_total', label: 'Заявок' },
    { key: 'leads_done', label: 'Выполнено' },
    { key: 'customers_total', label: 'Клиентов' },
    { key: 'employees_total', label: 'Сотрудников' },
    { key: 'modules', label: 'Модули' },
    { key: 'is_active', label: 'Активна', render: (v) => (v ? 'Да' : 'Нет') },
  ]

  const employeeColumns = [
    { key: 'full_name', label: 'Сотрудник' },
    { key: 'email', label: 'Email' },
    { key: 'company_name', label: 'Компания' },
    { key: 'job_title', label: 'Должность' },
    { key: 'role', label: 'Роль' },
    { key: 'perm_leads', label: 'Заявки', render: (v) => (v ? 'Да' : 'Нет') },
    { key: 'perm_crm', label: 'CRM', render: (v) => (v ? 'Да' : 'Нет') },
    { key: 'is_active', label: 'Активен', render: (v) => (v ? 'Да' : 'Нет') },
  ]

  const leadColumns = [
    { key: 'id', label: 'ID' },
    { key: 'company_name', label: 'Компания' },
    { key: 'client_name', label: 'Клиент' },
    { key: 'status_label', label: 'Статус' },
    { key: 'cancel_reason', label: 'Причина отмены', className: 'cell-break' },
    { key: 'source_label', label: 'Источник' },
    { key: 'comments_count', label: 'Коммент.' },
    { key: 'created_at', label: 'Создана', render: fmtReportDate },
    { key: 'message', label: 'Сообщение', className: 'cell-break' },
  ]

  const hasTabData = (() => {
    if (!data) return false
    if (tab === 'summary') return !!data.kpis
    return Array.isArray(data.rows)
  })()

  return (
    <div>
      <p className="text-muted page-intro">
        Отчётность платформы: владельцы, компании, сотрудники и заявки. Экспорт в Excel для руководства.
      </p>

      <div className="report-toolbar card">
        <div className="report-filters">
          {(tab === 'summary' || tab === 'leads') && (
            <>
              <div className="field">
                <label>С</label>
                <input type="date" className="input-unified" value={filters.date_from}
                  onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))} />
              </div>
              <div className="field">
                <label>По</label>
                <input type="date" className="input-unified" value={filters.date_to}
                  onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))} />
              </div>
              {tab === 'leads' && (
                <>
                  <div className="field">
                    <label>Статус</label>
                    <select className="input-unified" value={filters.status}
                      onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))}>
                      {STATUS_OPTIONS.map(([v, l]) => <option key={v || 'all'} value={v}>{l}</option>)}
                    </select>
                  </div>
                  <div className="field">
                    <label>Источник</label>
                    <select className="input-unified" value={filters.source}
                      onChange={(e) => setFilters((f) => ({ ...f, source: e.target.value }))}>
                      {SOURCE_OPTIONS.map(([v, l]) => <option key={v || 'all'} value={v}>{l}</option>)}
                    </select>
                  </div>
                  <div className="field">
                    <label>Компания</label>
                    <select className="input-unified" value={filters.company_id}
                      onChange={(e) => setFilters((f) => ({ ...f, company_id: e.target.value }))}>
                      <option value="">Все компании</option>
                      {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                    </select>
                  </div>
                </>
              )}
            </>
          )}
          {(tab === 'owners' || tab === 'companies' || tab === 'employees') && (
            <div className="field">
              <label>Активность</label>
              <select className="input-unified" value={filters.is_active}
                onChange={(e) => setFilters((f) => ({ ...f, is_active: e.target.value }))}>
                {ACTIVE_OPTIONS.map(([v, l]) => <option key={v || 'all'} value={v}>{l}</option>)}
              </select>
            </div>
          )}
          {tab === 'employees' && (
            <div className="field">
              <label>Компания</label>
              <select className="input-unified" value={filters.company_id}
                onChange={(e) => setFilters((f) => ({ ...f, company_id: e.target.value }))}>
                <option value="">Все компании</option>
                {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
          )}
        </div>
        <div className="report-actions">
          {busy && <span className="report-busy-hint" aria-live="polite">Обновление…</span>}
          <button type="button" className="btn btn-outline" onClick={resetFilters}>
            Сброс фильтров
          </button>
          <button type="button" className="btn" onClick={exportXlsx} disabled={busy || !hasTabData}>
            Скачать XLSX
          </button>
        </div>
      </div>

      <div className="toolbar-row report-tabs">
        {TABS.map(([t, label]) => (
          <button key={t} type="button" className={tab === t ? 'btn' : 'btn btn-outline'} onClick={() => setTab(t)}>
            {label}
          </button>
        ))}
      </div>

      {loadError && <p className="report-error">{loadError}</p>}

      <div className={busy ? 'report-content report-content--busy' : 'report-content'}>
        {!hasTabData && busy && <p className="panel-empty">Загрузка отчёта…</p>}

        {tab === 'summary' && data?.kpis && (
          <ReportKpiGrid items={[
            { label: 'Пользователей', value: data.kpis.users_total },
            { label: 'Компаний', value: data.kpis.companies_total },
            { label: 'Сотрудников', value: data.kpis.employees_total },
            { label: 'Клиентов CRM', value: data.kpis.customers_total },
            { label: 'Заявок за период', value: data.kpis.total },
            { label: 'Отработано', value: data.kpis.processed },
            { label: 'Выполнено', value: data.kpis.done },
            { label: 'Доля выполненных', value: `${data.kpis.completion_rate}%` },
          ]} />
        )}

        {tab === 'owners' && data?.rows && (
          <div className="card card-padded report-section">
            <h3>Владельцы ({data.rows.length})</h3>
            <ReportTable columns={ownerColumns} rows={data.rows} />
          </div>
        )}

        {tab === 'companies' && data?.rows && (
          <div className="card card-padded report-section">
            <h3>Компании ({data.rows.length})</h3>
            <ReportTable columns={companyColumns} rows={data.rows} />
          </div>
        )}

        {tab === 'employees' && data?.rows && (
          <div className="card card-padded report-section">
            <h3>Сотрудники ({data.rows.length})</h3>
            <ReportTable columns={employeeColumns} rows={data.rows} />
          </div>
        )}

        {tab === 'leads' && data?.rows && (
          <div className="card card-padded report-section">
            <h3>Заявки платформы ({data.rows.length})</h3>
            <ReportTable columns={leadColumns} rows={data.rows} />
          </div>
        )}
      </div>
    </div>
  )
}
