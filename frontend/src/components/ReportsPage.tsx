import { useEffect, useState } from 'react'
import { apiDownload, apiRequest, ApiError } from '../api'
import { EmptyState } from './Feedback'

type ReportType = 'project-status' | 'procurement' | 'finance' | 'risk' | 'delay'
type Option = { id: string; code?: string; name: string }
type FilterOptions = { projects: Option[]; phases: Option[]; departments: Option[]; contractors: Option[]; statuses: string[]; can_view_planning: boolean }
type ReportData = { report_type: string; as_of: string; data_notice?: string; rows: Record<string, unknown>[] }

const reports: { id: ReportType; label: string; permissions: string[] }[] = [
  { id: 'project-status', label: 'Project status', permissions: ['projects-view', 'projects-manage'] },
  { id: 'procurement', label: 'Procurement', permissions: ['procurement-view', 'procurement-manage', 'purchase-requests-submit', 'purchase-requests-approve'] },
  { id: 'finance', label: 'Finance', permissions: ['finance-view', 'finance-manage', 'payments-submit', 'payments-approve', 'budgets-approve'] },
  { id: 'risk', label: 'Issues & risks', permissions: ['issues-view', 'issues-manage'] },
  { id: 'delay', label: 'Delays', permissions: ['planning-view', 'planning-manage'] },
]
function humanize(value: string) { return value.replaceAll('_', ' ').replaceAll('-', ' ') }
function message(cause: unknown) { return cause instanceof ApiError ? cause.message : 'The report request could not be completed.' }
function csvSafe(value: unknown) { return value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value) }

export function ReportsPage({ organizationId, permissions, activeProjectId }: { organizationId: string; permissions: Set<string>; activeProjectId?: string }) {
  const availableReports = reports.filter((item) => item.permissions.some((permission) => permissions.has(permission)))
  const [type, setType] = useState<ReportType>(availableReports[0]?.id ?? 'project-status')
  const [options, setOptions] = useState<FilterOptions | null>(null)
  const [report, setReport] = useState<ReportData | null>(null)
  const [filters, setFilters] = useState<Record<string, string>>({ project: activeProjectId ?? '', phase: '', department: '', contractor: '', status: '', date_from: '', date_to: '' })
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setOptions(null); setReport(null); setError('')
    apiRequest<FilterOptions>(`/api/reports/filter-options/?report_type=${type}&organization=${encodeURIComponent(organizationId)}`)
      .then((value) => { if (active) setOptions(value) })
      .catch((cause: unknown) => { if (active) setError(message(cause)) })
    return () => { active = false }
  }, [type, organizationId])

  useEffect(() => {
    if (activeProjectId) setFilters((current) => ({ ...current, project: activeProjectId }))
  }, [activeProjectId])

  function reportUrl(format?: string) {
    const query = new URLSearchParams({ organization: organizationId })
    Object.entries(filters).forEach(([key, value]) => { if (value) query.set(key, value) })
    if (format) query.set('format', format)
    return `/api/reports/${type}/?${query.toString()}`
  }

  async function loadReport() {
    setLoading(true); setError('')
    try { setReport(await apiRequest<ReportData>(reportUrl())) }
    catch (cause) { setError(message(cause)); setReport(null) }
    finally { setLoading(false) }
  }

  async function exportReport(format: 'pdf' | 'xlsx') {
    setExporting(format); setError('')
    try {
      const blob = await apiDownload(reportUrl(format))
      const url = URL.createObjectURL(blob); const anchor = window.document.createElement('a')
      anchor.href = url; anchor.download = `${report?.data_notice ? 'synthetic_demo_' : ''}${type}.${format}`; anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) { setError(message(cause)) }
    finally { setExporting('') }
  }

  const rows = report?.rows ?? []
  const columns = rows.length ? Object.keys(rows[0]) : []
  const showPlanning = type === 'delay' && options?.can_view_planning
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">MANAGEMENT INSIGHTS</span><h1>Reports</h1><p>Build a permission-scoped report, narrow it to a project or period, and export the results.</p></div></div>
    {error && <div className="api-alert" role="alert">{error}</div>}
    <section className="panel reports-controls">
      <div className="reports-control-grid">
        <label className="filter-control">Report<select value={type} onChange={(event) => { setType(event.target.value as ReportType); setFilters({ project: activeProjectId ?? '', phase: '', department: '', contractor: '', status: '', date_from: '', date_to: '' }) }}>{availableReports.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        <label className="filter-control">Project<select value={filters.project} onChange={(event) => setFilters((current) => ({ ...current, project: event.target.value }))}><option value="">All available projects</option>{options?.projects.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name}</option>)}</select></label>
        <label className="filter-control">Phase<select value={filters.phase} onChange={(event) => setFilters((current) => ({ ...current, phase: event.target.value }))}><option value="">All phases</option>{options?.phases.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        {options?.departments.length ? <label className="filter-control">Department<select value={filters.department} onChange={(event) => setFilters((current) => ({ ...current, department: event.target.value }))}><option value="">All departments</option>{options.departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label> : null}
        {options?.contractors.length ? <label className="filter-control">Contractor<select value={filters.contractor} onChange={(event) => setFilters((current) => ({ ...current, contractor: event.target.value }))}><option value="">All contractors</option>{options.contractors.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label> : null}
        {(type !== 'delay' || showPlanning) && <label className="filter-control">Status<select value={filters.status} onChange={(event) => setFilters((current) => ({ ...current, status: event.target.value }))}><option value="">All statuses</option>{options?.statuses.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}</select></label>}
        <label className="filter-control">From<input type="date" value={filters.date_from} onChange={(event) => setFilters((current) => ({ ...current, date_from: event.target.value }))} /></label>
        <label className="filter-control">To<input type="date" value={filters.date_to} onChange={(event) => setFilters((current) => ({ ...current, date_to: event.target.value }))} /></label>
      </div>
      <div className="api-form-actions"><button className="button-primary" disabled={!options || loading} onClick={() => void loadReport()} type="button">{loading ? 'Building report…' : 'Run report'}</button>{report && <><button className="button-secondary" disabled={Boolean(exporting)} onClick={() => void exportReport('pdf')} type="button">{exporting === 'pdf' ? 'Preparing PDF…' : 'Export PDF'}</button><button className="button-secondary" disabled={Boolean(exporting)} onClick={() => void exportReport('xlsx')} type="button">{exporting === 'xlsx' ? 'Preparing workbook…' : 'Export XLSX'}</button></>}</div>
    </section>
    {report && <section className="panel reports-results"><div className="panel-heading"><div><span className="eyebrow">AS OF {report.as_of}</span><h2>{reports.find((item) => item.id === type)?.label} report</h2></div><span className="record-count">{rows.length} records</span></div>
      {report.data_notice && <div className="demo-data-notice" role="note">{report.data_notice}</div>}
      {rows.length ? <div className="table-scroll"><table className="project-table expanded"><thead><tr>{columns.map((column) => <th key={column}>{humanize(column)}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={index}>{columns.map((column) => <td key={column}>{csvSafe(row[column])}</td>)}</tr>)}</tbody></table></div> : <EmptyState description="No records match the selected filters. Try widening the project or date range." icon="reports" title="No report rows" />}
    </section>}
  </div>
}
