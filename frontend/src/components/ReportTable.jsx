function cellValue(row, col) {
  if (typeof col === 'string') return row[col] ?? '—'
  if (col.key) {
    const val = row[col.key]
    if (col.render) return col.render(val, row)
    return val ?? '—'
  }
  return '—'
}

export default function ReportTable({ columns, rows, emptyText = 'Нет данных за выбранный период' }) {
  if (!rows?.length) {
    return <p className="panel-empty">{emptyText}</p>
  }

  return (
    <div className="report-table-wrap">
      <table className="data-table data-table--wide report-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key || col}>{typeof col === 'string' ? col : col.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.id ?? i}>
              {columns.map((col) => (
                <td key={col.key || col} className={col.className || ''}>
                  {cellValue(row, col)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function ReportKpiGrid({ items }) {
  return (
    <div className="report-kpi-grid">
      {items.map((item) => (
        <div key={item.label} className="card report-kpi-card">
          <p className="stat-label">{item.label}</p>
          <p className="stat-value report-kpi-value">{item.value}</p>
          {item.hint && <p className="emp-meta">{item.hint}</p>}
        </div>
      ))}
    </div>
  )
}
