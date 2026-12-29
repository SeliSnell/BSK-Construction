import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'
import { DetailModal, type DetailField } from './DetailModal'

type Project = { id: string; code: string; name: string }
type ReportContext = { project: string; site: string | null; report: string; report_date: string }
type Worker = { id: string; organization: string; employee_id: string; first_name?: string; last_name?: string; full_name: string; job_title: string; employment_type: string; status: string; phone?: string; email?: string; is_active: boolean }
type Deployment = { id: string; project: string; site: string | null; report: string | null; worker: string | null; assignee_display: string; role_title: string; shift: string; deployment_date: string; notes?: string }
type Attendance = { id: string; deployment: string; report: string | null; assignee_display: string; attendance_date: string; status: string; check_in: string | null; check_out: string | null; hours_worked: string; notes?: string }
type Props = { organizationId: string; organizationName: string; projects: Project[]; canManage: boolean; activeProjectId?: string }

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The workforce service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

function localDate() {
  const current = new Date()
  return `${current.getFullYear()}-${String(current.getMonth() + 1).padStart(2, '0')}-${String(current.getDate()).padStart(2, '0')}`
}

function suggestedWorkerId(workers: Worker[]) {
  const numbers = workers
    .map((worker) => /^WKR-(\d+)$/i.exec(worker.employee_id.trim()))
    .filter((match): match is RegExpExecArray => Boolean(match))
    .map((match) => Number(match[1]))
  const next = (numbers.length ? Math.max(...numbers) : 0) + 1
  return `WKR-${String(next).padStart(3, '0')}`
}

function elapsedHours(checkIn: string, checkOut: string) {
  if (!checkIn || !checkOut) return ''
  const [inHour, inMinute] = checkIn.split(':').map(Number)
  const [outHour, outMinute] = checkOut.split(':').map(Number)
  const minutes = (outHour * 60 + outMinute) - (inHour * 60 + inMinute)
  return minutes > 0 ? (minutes / 60).toFixed(2).replace(/\.?0+$/, '') : ''
}

export function WorkforcePage({ organizationId, organizationName, projects, canManage, activeProjectId }: Props) {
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
  const [editingWorker, setEditingWorker] = useState<Worker | null>(null)
  const [selectedWorker, setSelectedWorker] = useState<Worker | null>(null)
  const [editingDeployment, setEditingDeployment] = useState<Deployment | null>(null)
  const [selectedDeployment, setSelectedDeployment] = useState<Deployment | null>(null)
  const [editingAttendance, setEditingAttendance] = useState<Attendance | null>(null)
  const [selectedAttendance, setSelectedAttendance] = useState<Attendance | null>(null)
  const projectScope = projects.map((project) => project.id).join(',')
  const [attendanceCheckIn, setAttendanceCheckIn] = useState('07:00')
  const [attendanceCheckOut, setAttendanceCheckOut] = useState('16:00')
  const [attendanceHours, setAttendanceHours] = useState('9')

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
    const payload = tab === 'workers' ? { ...values, organization: organizationId, is_active: values.status === 'active' }
      : tab === 'deployments' ? { ...values, user: null, report: values.report || null, site: values.site || null, worker: values.worker }
        : { ...values, report: values.report || null, hours_worked: values.hours_worked || undefined }
    const editing = tab === 'workers' ? editingWorker : tab === 'deployments' ? editingDeployment : editingAttendance
    const path = tab === 'workers'
      ? (editingWorker ? `/api/workforce/workers/${editingWorker.id}/` : '/api/workforce/workers/')
      : tab === 'deployments'
        ? (editingDeployment ? `/api/workforce/deployments/${editingDeployment.id}/` : '/api/workforce/deployments/')
        : (editingAttendance ? `/api/workforce/attendance/${editingAttendance.id}/` : '/api/workforce/attendance/')
    try {
      await apiRequest(path, { method: editing ? 'PATCH' : 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setEditingWorker(null); setEditingDeployment(null); setEditingAttendance(null)
      setNotice(tab === 'workers' ? (editingWorker ? 'Worker updated.' : 'Worker added.') : tab === 'deployments' ? (editingDeployment ? 'Deployment updated.' : 'Worker deployed.') : (editingAttendance ? 'Attendance updated.' : 'Attendance recorded.'))
      if (tab === 'deployments' && reportContext) setTab('attendance')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  async function deleteWorker(worker: Worker) {
    if (!window.confirm(`Delete ${worker.full_name}? This cannot be undone.`)) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`/api/workforce/workers/${worker.id}/`)
      setSelectedWorker(null); setNotice('Worker deleted.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  function editWorker(worker: Worker) {
    setEditingWorker(worker)
    setTab('workers')
    setShowForm(true)
    setSelectedWorker(null)
  }

  function editDeployment(deployment: Deployment) {
    setEditingDeployment(deployment)
    setTab('deployments')
    setShowForm(true)
    setSelectedDeployment(null)
  }

  function editAttendance(record: Attendance) {
    setEditingAttendance(record)
    setAttendanceCheckIn(record.check_in ?? '')
    setAttendanceCheckOut(record.check_out ?? '')
    setAttendanceHours(record.hours_worked || '')
    setTab('attendance')
    setShowForm(true)
    setSelectedAttendance(null)
  }

  async function deleteDeployment(deployment: Deployment) {
    if (!window.confirm(`Delete deployment for ${deployment.assignee_display}?`)) return
    setSaving(true); setError('')
    try {
      await apiDelete(`/api/workforce/deployments/${deployment.id}/`)
      setSelectedDeployment(null); setNotice('Deployment deleted.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  async function deleteAttendance(record: Attendance) {
    if (!window.confirm(`Delete attendance for ${record.assignee_display}?`)) return
    setSaving(true); setError('')
    try {
      await apiDelete(`/api/workforce/attendance/${record.id}/`)
      setSelectedAttendance(null); setNotice('Attendance deleted.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  function resetEditors() {
    setEditingWorker(null); setEditingDeployment(null); setEditingAttendance(null)
    setAttendanceCheckIn('07:00')
    setAttendanceCheckOut('16:00')
    setAttendanceHours('9')
  }

  const rows = tab === 'workers' ? workers : tab === 'deployments' ? deployments : attendance
  const projectName = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Workforce</h1><p>Maintain the worker register, project deployments, and attendance records.</p></div>{canManage && <button className="button-primary" onClick={() => { resetEditors(); setShowForm((visible) => !visible) }} type="button">{showForm ? 'Close form' : tab === 'workers' ? 'Add worker' : tab === 'deployments' ? 'Deploy worker' : 'Record attendance'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Workforce sections" className="module-tabs" role="tablist">{(['workers', 'deployments', 'attendance'] as const).map((item) => <button aria-selected={tab === item} className={tab === item ? 'active' : ''} key={item} onClick={() => { setTab(item); setShowForm(false); resetEditors() }} role="tab" type="button">{item[0].toUpperCase() + item.slice(1)}</button>)}</div>
    {showForm && canManage && <form className="panel api-form" onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">{organizationName}</span><h2>{tab === 'workers' ? (editingWorker ? 'Edit worker' : 'Worker details') : tab === 'deployments' ? (editingDeployment ? 'Edit deployment' : 'Deployment details') : (editingAttendance ? 'Edit attendance' : 'Attendance details')}</h2></div></div>
      <div className="api-form-grid">
        {tab === 'workers' && <>
          <label>First name<input name="first_name" defaultValue={editingWorker?.first_name ?? editingWorker?.full_name.split(' ')[0] ?? ''} required /></label>
          <label>Last name<input name="last_name" defaultValue={editingWorker?.last_name ?? editingWorker?.full_name.split(' ').slice(1).join(' ') ?? ''} required /></label>
          <label>Worker ID<input name="employee_id" defaultValue={editingWorker?.employee_id ?? suggestedWorkerId(workers)} /></label>
          <label>Job title<select name="job_title" defaultValue={editingWorker?.job_title || 'General Labourer'}><option value="General Labourer">General Labourer</option><option value="Mason">Mason</option><option value="Carpenter">Carpenter</option><option value="Steel Worker">Steel Worker</option><option value="Electrician">Electrician</option><option value="Plumber">Plumber</option><option value="Equipment Operator">Equipment Operator</option><option value="Driver">Driver</option><option value="">Other / not specified</option></select></label>
          <label>Employment type<select name="employment_type" defaultValue={editingWorker?.employment_type ?? 'casual'}><option value="permanent">Permanent</option><option value="contract">Contract</option><option value="casual">Casual</option><option value="subcontract">Subcontract</option></select></label>
          <label>Phone<input name="phone" defaultValue={editingWorker?.phone ?? ''} /></label><label>Email<input name="email" type="email" defaultValue={editingWorker?.email ?? ''} /></label>
          <label>Status<select name="status" defaultValue={editingWorker?.status ?? 'active'}><option value="active">Active</option><option value="inactive">Inactive</option><option value="suspended">Suspended</option></select></label>
        </>}
        {tab === 'deployments' && <>
          <label>Project<select name="project" required disabled={Boolean(editingDeployment)} defaultValue={editingDeployment?.project ?? reportContext?.project ?? activeProjectId ?? ''}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
          {(editingDeployment || reportContext) && <><input name="report" type="hidden" value={editingDeployment?.report ?? reportContext?.report ?? ''} /><input name="site" type="hidden" value={editingDeployment?.site ?? reportContext?.site ?? ''} /></>}
          <label>Worker<select name="worker" required disabled={Boolean(editingDeployment)} defaultValue={editingDeployment?.worker ?? ''}><option value="">Select worker</option>{workers.filter((worker) => worker.is_active).map((worker) => <option key={worker.id} value={worker.id}>{worker.full_name}{worker.employee_id ? ` · ${worker.employee_id}` : ''}</option>)}</select></label>
          <label>Role / trade<select name="role_title" defaultValue={editingDeployment?.role_title || 'General Labourer'}><option value="General Labourer">General Labourer</option><option value="Mason">Mason</option><option value="Carpenter">Carpenter</option><option value="Steel Worker">Steel Worker</option><option value="Equipment Operator">Equipment Operator</option><option value="Supervisor">Supervisor</option></select></label>
          <label>Shift<select name="shift" defaultValue={editingDeployment?.shift || 'Day'}><option value="Day">Day</option><option value="Night">Night</option><option value="Split">Split</option></select></label>
          <label>Deployment date<input name="deployment_date" required type="date" defaultValue={editingDeployment?.deployment_date ?? reportContext?.report_date ?? localDate()} /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} defaultValue={editingDeployment?.notes ?? ''} /></label>
        </>}
        {tab === 'attendance' && <>
          {(editingAttendance || reportContext) && <input name="report" type="hidden" value={editingAttendance?.report ?? reportContext?.report ?? ''} />}
          <label>Deployment<select name="deployment" required disabled={Boolean(editingAttendance)} defaultValue={editingAttendance?.deployment ?? (() => { const options = deployments.filter((item) => !reportContext || item.report === reportContext.report); return options.length === 1 ? options[0].id : '' })()}><option value="">Select deployment</option>{deployments.filter((item) => !reportContext || item.report === reportContext.report).map((item) => <option key={item.id} value={item.id}>{item.assignee_display} · {item.deployment_date} · {projectName(item.project)}</option>)}</select></label>
          <label>Status<select name="status" defaultValue={editingAttendance?.status ?? 'present'}><option value="present">Present</option><option value="absent">Absent</option><option value="late">Late</option><option value="half_day">Half day</option><option value="excused">Excused</option></select></label>
          <label>Attendance date<input name="attendance_date" required type="date" defaultValue={editingAttendance?.attendance_date ?? reportContext?.report_date ?? localDate()} /></label>
          <label>Check in<input name="check_in" type="time" value={attendanceCheckIn} onChange={(event) => { const value = event.target.value; setAttendanceCheckIn(value); setAttendanceHours(elapsedHours(value, attendanceCheckOut)) }} /></label>
          <label>Check out<input name="check_out" type="time" value={attendanceCheckOut} onChange={(event) => { const value = event.target.value; setAttendanceCheckOut(value); setAttendanceHours(elapsedHours(attendanceCheckIn, value)) }} /></label>
          <label>Hours worked<input name="hours_worked" min="0" step="0.25" type="number" value={attendanceHours} onChange={(event) => setAttendanceHours(event.target.value)} /><span className="project-meta">Calculated from check-in/check-out; override if a break or adjustment applies.</span></label>
          <label className="api-form-wide">Notes<textarea name="notes" rows={2} defaultValue={editingAttendance?.notes ?? ''} /></label>
        </>}
      </div><div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); resetEditors() }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div>
    </form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>{tab === 'workers' ? 'Worker register' : tab === 'deployments' ? 'Project deployments' : 'Attendance'}</h2></div><span className="record-count">{rows.length} records</span></div>
      {loading ? <p className="api-loading">Loading workforce records…</p> : rows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>{tab === 'workers' ? <tr><th>Worker</th><th>Employee ID</th><th>Job title</th><th>Employment</th><th>Status</th><th>Actions</th></tr> : tab === 'deployments' ? <tr><th>Worker</th><th>Project</th><th>Role</th><th>Shift</th><th>Date</th><th>Actions</th></tr> : <tr><th>Worker</th><th>Date</th><th>Status</th><th>Check in</th><th>Check out</th><th>Hours</th><th>Actions</th></tr>}</thead><tbody>
        {tab === 'workers' && workers.map((worker) => <tr key={worker.id}><td><button className="project-link" onClick={() => setSelectedWorker(worker)} type="button">{worker.full_name}</button></td><td>{worker.employee_id || '—'}</td><td>{worker.job_title || '—'}</td><td>{worker.employment_type}</td><td>{worker.status}</td><td>{canManage && <div className="row-actions"><button className="text-button" onClick={() => setSelectedWorker(worker)} type="button">View</button><button className="text-button" onClick={() => editWorker(worker)} type="button">Edit</button><button className="text-button danger-text" onClick={() => void deleteWorker(worker)} type="button">Delete</button></div>}</td></tr>)}
        {tab === 'deployments' && deployments.map((item) => <tr key={item.id}><td><button className="project-link" onClick={() => setSelectedDeployment(item)} type="button">{item.assignee_display}</button></td><td>{projectName(item.project)}</td><td>{item.role_title || '—'}</td><td>{item.shift || '—'}</td><td>{item.deployment_date}</td><td>{canManage && <div className="row-actions"><button className="text-button" onClick={() => setSelectedDeployment(item)} type="button">View</button><button className="text-button" onClick={() => editDeployment(item)} type="button">Edit</button><button className="text-button danger-text" onClick={() => void deleteDeployment(item)} type="button">Delete</button></div>}</td></tr>)}
        {tab === 'attendance' && attendance.map((item) => <tr key={item.id}><td><button className="project-link" onClick={() => setSelectedAttendance(item)} type="button">{item.assignee_display}</button></td><td>{item.attendance_date}</td><td>{item.status.replaceAll('_', ' ')}</td><td>{item.check_in || '—'}</td><td>{item.check_out || '—'}</td><td>{item.hours_worked}</td><td>{canManage && <div className="row-actions"><button className="text-button" onClick={() => setSelectedAttendance(item)} type="button">View</button><button className="text-button" onClick={() => editAttendance(item)} type="button">Edit</button><button className="text-button danger-text" onClick={() => void deleteAttendance(item)} type="button">Delete</button></div>}</td></tr>)}
      </tbody></table></div> : <EmptyState description="Records are loaded from the workforce and site operations APIs." icon="workforce" title="No records yet" />}
    </section>
    <DetailModal
      open={Boolean(selectedWorker)}
      eyebrow="WORKFORCE"
      title={selectedWorker?.full_name ?? ''}
      subtitle={selectedWorker?.employee_id ? `Worker ID: ${selectedWorker.employee_id}` : undefined}
      fields={(() => {
        if (!selectedWorker) return [] as DetailField[]
        return [
          { label: 'Job title', value: selectedWorker.job_title || 'Not specified' },
          { label: 'Employment', value: selectedWorker.employment_type },
          { label: 'Status', value: selectedWorker.status },
          { label: 'Phone', value: selectedWorker.phone || '—' },
          { label: 'Email', value: selectedWorker.email || '—' },
        ]
      })()}
      actions={canManage && selectedWorker ? <>
        <button className="button-secondary" onClick={() => editWorker(selectedWorker)} type="button">Edit</button>
        <button className="button-secondary danger-text" onClick={() => void deleteWorker(selectedWorker)} type="button">Delete</button>
      </> : undefined}
      onClose={() => setSelectedWorker(null)}
    />
    <DetailModal
      open={Boolean(selectedDeployment)}
      eyebrow="WORKFORCE DEPLOYMENT"
      title={selectedDeployment?.assignee_display ?? ''}
      subtitle={selectedDeployment ? `${projectName(selectedDeployment.project)} · ${selectedDeployment.deployment_date}` : undefined}
      fields={(() => {
        if (!selectedDeployment) return [] as DetailField[]
        return [
          { label: 'Role / trade', value: selectedDeployment.role_title || 'Not specified' },
          { label: 'Shift', value: selectedDeployment.shift || 'Not specified' },
          { label: 'Project', value: projectName(selectedDeployment.project) },
          { label: 'Date', value: selectedDeployment.deployment_date },
          { label: 'Notes', value: selectedDeployment.notes || '—' },
        ]
      })()}
      actions={canManage && selectedDeployment ? <>
        <button className="button-secondary" onClick={() => editDeployment(selectedDeployment)} type="button">Edit</button>
        <button className="button-secondary danger-text" onClick={() => void deleteDeployment(selectedDeployment)} type="button">Delete</button>
      </> : undefined}
      onClose={() => setSelectedDeployment(null)}
    />
    <DetailModal
      open={Boolean(selectedAttendance)}
      eyebrow="ATTENDANCE"
      title={selectedAttendance?.assignee_display ?? ''}
      subtitle={selectedAttendance?.attendance_date}
      fields={(() => {
        if (!selectedAttendance) return [] as DetailField[]
        return [
          { label: 'Status', value: selectedAttendance.status.replaceAll('_', ' ') },
          { label: 'Check in', value: selectedAttendance.check_in || '—' },
          { label: 'Check out', value: selectedAttendance.check_out || '—' },
          { label: 'Hours worked', value: selectedAttendance.hours_worked || '—' },
          { label: 'Notes', value: selectedAttendance.notes || '—' },
        ]
      })()}
      actions={canManage && selectedAttendance ? <>
        <button className="button-secondary" onClick={() => editAttendance(selectedAttendance)} type="button">Edit</button>
        <button className="button-secondary danger-text" onClick={() => void deleteAttendance(selectedAttendance)} type="button">Delete</button>
      </> : undefined}
      onClose={() => setSelectedAttendance(null)}
    />
  </div>
}
