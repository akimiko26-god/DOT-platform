import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { downloadReport } from '../api/reports'
import PageShell from '../components/PageShell'
import ReportTable, { ReportKpiGrid } from '../components/ReportTable'
import { useCompany } from '../hooks/useCompany'
import { useUser } from '../hooks/useUser'
import {
  defaultReportFilters,
  fmtReportDate,
  SOURCE_OPTIONS,
  STATUS_OPTIONS,
} from '../utils/reports'

const TABS = [
  ['summary', 'Сводка для руководства'],
  ['leads', 'Заявки'],
  ['customers', 'Клиенты CRM'],
  ['team', 'Команда'],
]

export default function Reports() {
  const { companies, companyId, select, loading, error, company } = useCompany()
  const { isAdmin, permsFor } = useUser()
  const perms = permsFor(companyId)
  const canView = isAdmin || perms.role === 'owner' || perms.leads

  const [tab, setTab] = useState('summary')
  const [filters, setFilters] = useState(defaultReportFilters())
  const [dataByTab, setDataByTab] = useState({})
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false)

  const data = dataByTab[tab]

  const queryParams = {
    date_from: filters.date_from,
    date_to: filters.date_to,
    status: filters.status,
    source: filters.source,
  }

  const load = useCallback(() => {
    if (!companyId || !canView) return
    setBusy(true)
    setLoadError('')
    const qs = new URLSearchParams()
    Object.entries(queryParams).forEach(([k, v]) => { if (v) qs.set(k, v) })
    const q = qs.toString()
    const path = tab === 'summary'
      ? `/companies/${companyId}/reports/summary${q ? `?${q}` : ''}`
      : `/companies/${companyId}/reports/${tab}${q ? `?${q}` : ''}`
    api(path)
      .then((result) => setDataByTab((prev) => ({ ...prev, [tab]: result })))
      .catch((e) => setLoadError(e.message))
      .finally(() => setBusy(false))
  }, [companyId, canView, tab, filters.date_from, filters.date_to, filters.status, filters.source])

  useEffect(() => {
    setDataByTab({})
  }, [companyId])

  useEffect(load, [load])

  const resetFilters = () => setFilters(defaultReportFilters())

  const exportXlsx = async () => {
    try {
      await downloadReport(
        `/companies/${companyId}/reports/export.xlsx`,
        { report: tab, ...queryParams },
        `${tab}_${company?.slug || companyId}.xlsx`,
      )
    } catch (e) {
      alert(e.message)
    }
  }

  const noModule = company && (!company.module_leads || perms.leads === false) && !isAdmin && perms.role !== 'owner'

  const leadColumns = [
    { key: 'id', label: 'ID' },
    { key: 'client_name', label: 'Клиент' },
    { key: 'client_phone', label: 'Телефон' },
    { key: 'status_label', label: 'Статус' },
    { key: 'cancel_reason', label: 'Причина отмены', className: 'cell-break' },
    { key: 'source_label', label: 'Источник' },
    { key: 'comments_count', label: 'Коммент.' },
    { key: 'created_at', label: 'Создана', render: fmtReportDate },
    { key: 'message', label: 'Сообщение', className: 'cell-break' },
  ]

  const customerColumns = [
    { key: 'name', label: 'Имя' },
    { key: 'phone', label: 'Телефон' },
    { key: 'email', label: 'Email' },
    { key: 'is_vip', label: 'VIP', render: (v) => (v ? 'Да' : 'Нет') },
    { key: 'visit_count', label: 'Визитов' },
    { key: 'leads_count', label: 'Заявок' },
    { key: 'created_at', label: 'Создан', render: fmtReportDate },
  ]

  const teamColumns = [
    { key: 'full_name', label: 'Сотрудник' },
    { key: 'email', label: 'Email' },
    { key: 'job_title', label: 'Должность' },
    { key: 'comments_count', label: 'Комментариев' },
    { key: 'is_active', label: 'Активен', render: (v) => (v ? 'Да' : 'Нет') },
  ]

  const hasTabData = (() => {
    if (!data) return false
    if (tab === 'summary') return !!data.kpis
    if (tab === 'team') return true
    return Array.isArray(data.rows)
  })()

  return (
    <PageShell
      title="Отчёты"
      loading={loading}
      error={error}
      companies={companies}
      companyId={companyId}
      onSelect={select}
      moduleDisabled={noModule}
      moduleName="Заявки"
    >
      {!canView ? (
        <div className="card">
          <p className="panel-empty">Отчёты доступны владельцу компании или сотрудникам с правом «Заявки».</p>
        </div>
      ) : (
        <>
          <p className="text-muted page-intro">
            Сводные показатели для руководства: заявки, отработанные запросы, клиенты и активность команды.
          </p>

          <div className="report-toolbar card">
            <div className="report-filters">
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
              {(tab === 'summary' || tab === 'leads') && (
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
                </>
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
              <>
                <ReportKpiGrid items={[
                  { label: 'Всего заявок', value: data.kpis.total },
                  { label: 'Отработано', value: data.kpis.processed, hint: 'в работе + ожидание + выполнено' },
                  { label: 'Выполнено', value: data.kpis.done },
                  { label: 'Новые', value: data.kpis.new },
                  { label: 'Доля выполненных', value: `${data.kpis.completion_rate}%` },
                  { label: 'Клиентов CRM', value: data.kpis.customers_total },
                  { label: 'Конверсия', value: `${data.kpis.conversion_rate}%` },
                  { label: 'На витрине', value: data.kpis.catalog_published },
                ]} />
                <div className="grid-2" style={{ marginTop: '1rem' }}>
                  <div className="card">
                    <h3>По статусам</h3>
                    <ReportTable
                      columns={[{ key: 'status', label: 'Статус' }, { key: 'count', label: 'Кол-во' }]}
                      rows={data.by_status || []}
                    />
                  </div>
                  <div className="card">
                    <h3>По источникам</h3>
                    <ReportTable
                      columns={[{ key: 'source', label: 'Источник' }, { key: 'count', label: 'Кол-во' }]}
                      rows={data.by_source || []}
                    />
                  </div>
                </div>
              </>
            )}

            {tab === 'leads' && data?.rows && (
              <div className="card card-padded report-section">
                <h3>Реестр заявок ({data.rows.length})</h3>
                <ReportTable columns={leadColumns} rows={data.rows} />
              </div>
            )}

            {tab === 'customers' && data?.rows && (
              <div className="card card-padded report-section">
                <h3>Клиентская база ({data.rows.length})</h3>
                <ReportTable columns={customerColumns} rows={data.rows} />
              </div>
            )}

            {tab === 'team' && data && (
              <div className="card card-padded report-section">
                <h3>Сотрудники и активность</h3>
                <ReportTable columns={teamColumns} rows={data.members || []} />
                {(data.activity?.length > 0) && (
                  <>
                    <h4 style={{ marginTop: '1.25rem' }}>Комментарии к заявкам</h4>
                    <ReportTable
                      columns={[
                        { key: 'author', label: 'Менеджер' },
                        { key: 'job_title', label: 'Должность' },
                        { key: 'comments_count', label: 'Комментариев' },
                      ]}
                      rows={data.activity}
                    />
                  </>
                )}
              </div>
            )}
          </div>

          <p className="emp-meta" style={{ marginTop: '1rem' }}>
            <Link to="/app">← Обзор</Link>
            {' · '}
            <Link to="/app/leads">Заявки</Link>
          </p>
        </>
      )}
    </PageShell>
  )
}
