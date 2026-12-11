import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type ReportContext = { project: string; site: string | null; report: string; report_date: string }
type Worker = { id: string; organization: string; employee_id: string; full_name: string; job_title: string; employment_type: string; status: string; is_active: boolean }
type Deployment = { id: string; project: string; site: string | null; report: string | null; worker: string | null; assignee_display: string; role_title: string; shift: string; deployment_date: string }
type Attendance = { id: string; deployment: string; assignee_display: string; attendance_date: string; status: string; check_in: string | null; check_out: string | null; hours_worked: string }
type Props = { organizationId: string; organizationName: string; projects: Project[]; canManage: boolean }

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The workforce service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

function localDate() {
  const current = new Date()
  return `${current.getFullYear()}-${String(current.getMonth() + 1).padStart(2, '0')}-${String(current.getDate()).padStart(2, '0')}`
}

export function WorkforcePage({ organizationId, organizationName, projects, canManage }: Props) {
  const [workers, setWorkers] = useState<Worker[]>([])
  const [deployments, setDeployments] = useState<Deployment[]>([])
  const [attendance, setAttendance] = useState<Attendance[]>([])
  const [reportContext] = useState<ReportContext | null>(() => {
    try {
      const saved = sessionStorage.getItem('site-workflow-context')
      if (!saved) return null
      sessionStorage.removeItem('site-workflow-context')
      return JSON.parse(saved) as ReportContext
    } catch { return null }
  })
  const [tab, setTab] = useState<'workers' | 'deployments' | 'attendance'>(reportContext ? 'deployments' : 'workers')
  const [showForm, setShowForm] = useState(Boolean(reportContext && canManage))
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const projectScope = projects.map((project) => project.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const [workerRows, deploymentRows, attendanceRows] = await Promise.all([
        apiList<Worker>(`/api/workforce/workers/?organization=${organizationId}&page_size=100`, signal),
        apiList<Deployment>('/api/workforce/deployments/?page_size=100', signal),
        apiList<Attendance>('/api/workforce/attendance/?page_size=100', signal),
      ])
      const projectIds = new Set(projectScope.split(',').filter(Boolean))
      const scopedDeployments = unwrapList(deploymentRows).filter((deployment) => projectIds.has(deployment.project))
      const deploymentIds = new Set(scopedDeployments.map((deployment) => deployment.id))
      setWorkers(unwrapList(workerRows)); setDeployments(scopedDeployments); setAttendance(unwrapList(attendanceRows).filter((record) => deploymentIds.has(record.deployment))); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projectScope])

  // oxlint-disable-next-line react/set-state-in-effect -- Workforce records are committed after the API request resolves.
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- The async requests resolve before state changes.
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = tab === 'workers' ? { ...values, organization: organizationId }
      : tab === 'deployments' ? { ...values, user: null, report: values.report || null, site: values.site || null, worker: values.worker }
        : { ...values, report: values.report || null, hours_worked: values.hours_worked || undefined }
    const path = tab === 'workers' ? '/api/workforce/workers/' : tab === 'deployments' ? '/api/workforce/deployments/' : '/api/workforce/attendance/'
    try {
      await apiRequest(path, { method: 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setNotice(tab === 'workers' ? 'Worker added.' : tab === 'deployments' ? 'Worker deployed.' : 'Attendance recorded.')
      if (tab === 'deployments' && reportContext) setTab('attendance')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  const rows = tab === 'workers' ? workers : tab === 'deployments' ? deployments : attendance
  const projectName = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Workforce</h1><p>Maintain the worker register, project deployments, and attendance records.</p></div>{canManage && <button className="button-primary" onClick={() => setShowForm((visible) => !visible)} type="button">{showForm ? 'Close form' : tab === 'workers' ? 'Add worker' : tab === 'deployments' ? 'Deploy worker' : 'Record attendance'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Workforce sections" className="module-tabs" role="tablist">{(['workers', 'deployments', 'attendance'] as const).map((item) => <button aria-selected={tab === item} className={tab === item ? 'active' : ''} key={item} onClick={() => { setTab(item); setShowForm(false) }} role="tab" type="button">{item[0].toUpperCase() + item.slice(1)}</button>)}</div>
    {showForm && canManage && <form className="panel api-form" onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">{organizationName}</span><h2>{tab === 'workers' ? 'Worker details' : tab === 'deployments' ? 'Deployment details' : 'Attendance details'}</h2></div></div>
      <div className="api-form-grid">
        {tab === 'workers' && <>
          <label>First name<input name="first_name" required /></label><label>Last name<input name="last_name" required /></label><label>Employee ID<input name="employee_id" /></label><label>Job title<input name="job_title" /></label>
          <label>Employment type<select name="employment_type" defaultValue="casual"><option value="permanent">Permanent</option><option value="contract">Contract</option><option value="casual">Casual</option><option value="subcontract">Subcontract</option></select></label><label>Phone<input name="phone" /></label><label>Email<input name="email" type="email" /></label>
        </>}
        {tab === 'deployments' && <>
          <label>Project<select name="project" required defaultValue={reportContext?.project ?? ''}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
          {reportContext && <><input name="report" type="hidden" value={reportContext.report} /><input name="site" type="hidden" value={reportContext.site ?? ''} /></>}
          <label>Worker<select name="worker" required defaultValue=""><option value="">Select worker</option>{workers.filter((worker) => worker.is_active).map((worker) => <option key={worker.id} value={worker.id}>{worker.full_name}{worker.employee_id ? ` · ${worker.employee_id}` : ''}</option>)}</select></label>
          <label>Role / trade<input name="role_title" placeholder="e.g. Mason" /></label><label>Shift<input name="shift" placeholder="e.g. Day" /></label><label>Deployment date<input name="deployment_date" required type="date" defaultValue={reportContext?.report_date ?? localDate()} /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label>
        </>}
        {tab === 'attendance' && <>
          {reportContext && <input name="report" type="hidden" value={reportContext.report} />}
          <label>Deployment<select name="deployment" required defaultValue=""><option value="">Select deployment</option>{deployments.filter((item) => !reportContext || item.report === reportContext.report).map((item) => <option key={item.id} value={item.id}>{item.assignee_display} · {item.deployment_date} · {projectName(item.project)}</option>)}</select></label>
          <label>Status<select name="status" defaultValue="present"><option value="present">Present</option><option value="absent">Absent</option><option value="late">Late</option><option value="half_day">Half day</option><option value="excused">Excused</option></select></label>
          <label>Attendance date<input name="attendance_date" required type="date" defaultValue={reportContext?.report_date ?? localDate()} /></label><label>Check in<input name="check_in" type="time" /></label><label>Check out<input name="check_out" type="time" /></label><label>Hours worked<input name="hours_worked" min="0" step="0.25" type="number" /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label>
        </>}
      </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div>
    </form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>{tab === 'workers' ? 'Worker register' : tab === 'deployments' ? 'Project deployments' : 'Attendance'}</h2></div><span className="record-count">{rows.length} records</span></div>
      {loading ? <p className="api-loading">Loading workforce records…</p> : rows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>{tab === 'workers' ? <tr><th>Worker</th><th>Employee ID</th><th>Job title</th><th>Employment</th><th>Status</th></tr> : tab === 'deployments' ? <tr><th>Worker</th><th>Project</th><th>Role</th><th>Shift</th><th>Date</th></tr> : <tr><th>Worker</th><th>Date</th><th>Status</th><th>Check in</th><th>Check out</th><th>Hours</th></tr>}</thead><tbody>
        {tab === 'workers' && workers.map((worker) => <tr key={worker.id}><td>{worker.full_name}</td><td>{worker.employee_id || '—'}</td><td>{worker.job_title || '—'}</td><td>{worker.employment_type}</td><td>{worker.status}</td></tr>)}
        {tab === 'deployments' && deployments.map((item) => <tr key={item.id}><td>{item.assignee_display}</td><td>{projectName(item.project)}</td><td>{item.role_title || '—'}</td><td>{item.shift || '—'}</td><td>{item.deployment_date}</td></tr>)}
        {tab === 'attendance' && attendance.map((item) => <tr key={item.id}><td>{item.assignee_display}</td><td>{item.attendance_date}</td><td>{item.status.replaceAll('_', ' ')}</td><td>{item.check_in || '—'}</td><td>{item.check_out || '—'}</td><td>{item.hours_worked}</td></tr>)}
      </tbody></table></div> : <EmptyState description="Records are loaded from the workforce and site operations APIs." icon="workforce" title="No records yet" />}
    </section>
  </div>
}
