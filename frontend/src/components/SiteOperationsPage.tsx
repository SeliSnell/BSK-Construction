import { Fragment, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { apiDelete, apiDownload, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type ProjectOption = { id: string; name: string; code: string }
type SiteReport = {
  id: string; project: string; report_type: string; report_date: string; period_start: string | null; period_end: string | null
  weather: string; work_summary: string; work_in_progress: string; challenges: string; delays: string
  safety_observations: string; quality_observations: string; supervisor_comment: string; status: string
}
type MaterialAllocation = {
  id: string; project: string; material_name: string; material_code: string; unit_of_measure: string
  destination_location_name: string; allocated_quantity: string; remaining_quantity: string
}
type MaterialConsumption = {
  id: string; project: string; report: string | null; allocation: string | null; material_name: string
  material_identifier: string; consumption_date: string; quantity: string; unit: string; notes: string
}
type ReportAttachment = {
  id: string; report: string; kind: 'photo' | 'document'; file_name: string; file_size: number
  description: string; created_at: string
}
type Props = { projects: ProjectOption[]; canSubmit: boolean; canReview: boolean; canViewConsumption: boolean; canManageConsumption: boolean }

function messageFor(error: unknown) {
  if (!(error instanceof ApiError)) return 'The site report service could not be reached.'
  const details = error.details
  if (details && typeof details === 'object') return Object.values(details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof details === 'string' ? details : error.message
}

function today() {
  const current = new Date()
  return `${current.getFullYear()}-${String(current.getMonth() + 1).padStart(2, '0')}-${String(current.getDate()).padStart(2, '0')}`
}

function formatFileSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

export function SiteOperationsPage({ projects, canSubmit, canReview, canViewConsumption, canManageConsumption }: Props) {
  const [reports, setReports] = useState<SiteReport[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [filter, setFilter] = useState('all')
  const [editing, setEditing] = useState<SiteReport | null>(null)
  const [creating, setCreating] = useState(false)
  const [reviewingId, setReviewingId] = useState('')
  const [reviewComment, setReviewComment] = useState('')
  const [transitioningId, setTransitioningId] = useState('')
  const [expandedReportId, setExpandedReportId] = useState('')
  const [attachments, setAttachments] = useState<ReportAttachment[]>([])
  const [attachmentsLoading, setAttachmentsLoading] = useState(false)
  const [attachmentKind, setAttachmentKind] = useState<'photo' | 'document'>('photo')
  const [attachmentSaving, setAttachmentSaving] = useState(false)
  const [attachmentActionId, setAttachmentActionId] = useState('')
  const attachmentController = useRef<AbortController | null>(null)
  const projectScope = projects.map((project) => project.id).join(',')

  const loadReports = useCallback(async (signal?: AbortSignal) => {
    if (!canSubmit && !canReview) {
      setReports([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const projectIds = projectScope.split(',').filter(Boolean)
      const rows = await Promise.all(projectIds.map(async (projectId) => {
        const data = await apiList<SiteReport>(`/api/site/reports/?project=${encodeURIComponent(projectId)}&page_size=100`, signal)
        return unwrapList(data)
      }))
      setReports(rows.flat()); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [projectScope, canSubmit, canReview])

  // oxlint-disable-next-line react/set-state-in-effect -- The report list is updated only after the API request resolves.
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- The async request resolves before state changes.
    void loadReports(controller.signal)
    return () => controller.abort()
  }, [loadReports])

  useEffect(() => () => attachmentController.current?.abort(), [])

  async function loadAttachments(report: SiteReport) {
    attachmentController.current?.abort()
    const controller = new AbortController()
    attachmentController.current = controller
    setAttachmentsLoading(true)
    setError('')
    try {
      const result = await apiList<ReportAttachment>(`/api/site/attachments/?report=${encodeURIComponent(report.id)}&page_size=100`, controller.signal)
      setAttachments(unwrapList(result))
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause))
    } finally {
      if (!controller.signal.aborted) setAttachmentsLoading(false)
    }
  }

  function toggleAttachments(report: SiteReport) {
    if (expandedReportId === report.id) {
      attachmentController.current?.abort()
      setExpandedReportId('')
      setAttachments([])
      return
    }

    setExpandedReportId(report.id)
    setAttachments([])
    void loadAttachments(report)
  }

  function retry() {
    const report = reports.find((item) => item.id === expandedReportId)
    if (report) void loadAttachments(report)
    else void loadReports()
  }

  async function uploadAttachment(report: SiteReport, event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    setAttachmentSaving(true); setError(''); setNotice('')
    try {
      const body = new FormData(form)
      body.set('report', report.id)
      const saved = await apiRequest<ReportAttachment>('/api/site/attachments/', {
        method: 'POST',
        body,
      })
      setAttachments((current) => [saved, ...current])
      form.reset()
      setAttachmentKind('photo')
      setNotice(`${saved.file_name} uploaded to the report.`)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentSaving(false) }
  }

  async function downloadAttachment(attachment: ReportAttachment) {
    setAttachmentActionId(attachment.id)
    setError('')
    try {
      const file = await apiDownload(`/api/site/attachments/${attachment.id}/download/`)
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url
      link.download = attachment.file_name
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentActionId('') }
  }

  async function deleteAttachment(attachment: ReportAttachment) {
    setAttachmentActionId(attachment.id)
    setError(''); setNotice('')
    try {
      await apiDelete(`/api/site/attachments/${attachment.id}/`)
      setAttachments((current) => current.filter((item) => item.id !== attachment.id))
      setNotice(`${attachment.file_name} removed from the draft.`)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentActionId('') }
  }

  async function saveReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      ...values,
      period_start: values.period_start || null,
      period_end: values.period_end || null,
    }
    try {
      const saved = await apiRequest<SiteReport>(editing ? `/api/site/reports/${editing.id}/` : '/api/site/reports/', {
        method: editing ? 'PATCH' : 'POST', body: JSON.stringify(payload),
      })
      setReports((current) => editing ? current.map((item) => item.id === saved.id ? saved : item) : [saved, ...current])
      setCreating(false); setEditing(null); setNotice(editing?.status === 'returned' ? 'Report corrections saved.' : editing ? 'Draft report updated.' : 'Draft report saved.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setSaving(false) }
  }

  async function transition(report: SiteReport, action: 'submit' | 'review', decision?: 'approved' | 'returned') {
    setTransitioningId(report.id)
    setError(''); setNotice('')
    try {
      const updated = await apiRequest<SiteReport>(`/api/site/reports/${report.id}/${action}/`, {
        method: 'POST',
        body: JSON.stringify(action === 'review' ? { decision, supervisor_comment: reviewComment } : {}),
      })
      setReports((current) => current.map((item) => item.id === updated.id ? updated : item))
      if (action === 'submit' && editing?.id === report.id) {
        setCreating(false)
        setEditing(null)
      }
      if (action === 'review') {
        setReviewingId('')
        setReviewComment('')
      }
      setNotice(decision === 'returned' ? 'Report returned to the submitter.' : decision === 'approved' ? 'Report approved.' : 'Report submitted for review.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setTransitioningId('') }
  }

  const scopedProjectIds = new Set(projects.map((project) => project.id))
  const visibleReports = reports.filter((report) => scopedProjectIds.has(report.project) && (filter === 'all' || report.status === filter))
  const projectLabel = (id: string) => {
    const project = projects.find((item) => item.id === id)
    return project ? `${project.code} · ${project.name}` : 'Project'
  }

  return <div className="site-page">
    <div className="page-heading"><div><span className="eyebrow">FIELD WORKSPACE</span><h1>Site operations</h1><p>Capture daily site conditions and work progress, then submit reports for review.</p></div>{canSubmit && <button className="button-primary" onClick={() => { setEditing(null); setCreating((open) => !open); setNotice('') }} type="button">{creating ? 'Close form' : 'New site report'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={retry} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    {creating && <form className="panel api-form" onSubmit={saveReport}>
      <div className="panel-heading"><div><span className="eyebrow">{editing ? 'EDIT REPORT' : 'NEW REPORT'}</span><h2>{editing ? 'Update site report' : 'Create site report'}</h2></div></div>
      <div className="api-form-grid">
        <label>Project<select name="project" required defaultValue={editing?.project ?? ''} disabled={Boolean(editing)}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
        <label>Report type<select name="report_type" defaultValue={editing?.report_type ?? 'daily'}><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="periodic">Periodic</option></select></label>
        <label>Report date<input name="report_date" required type="date" defaultValue={editing?.report_date ?? today()} /></label>
        <label>Weather<input name="weather" maxLength={100} defaultValue={editing?.weather ?? ''} placeholder="e.g. Clear, light rain" /></label>
        <label>Period start (for weekly/monthly)<input name="period_start" type="date" defaultValue={editing?.period_start ?? ''} /></label>
        <label>Period end (for weekly/monthly)<input name="period_end" type="date" defaultValue={editing?.period_end ?? ''} /></label>
        <label className="api-form-wide">Work summary<textarea name="work_summary" rows={3} defaultValue={editing?.work_summary ?? ''} /></label>
        <label className="api-form-wide">Work in progress<textarea name="work_in_progress" rows={2} defaultValue={editing?.work_in_progress ?? ''} /></label>
        <label>Challenges<textarea name="challenges" rows={2} defaultValue={editing?.challenges ?? ''} /></label>
        <label>Delays<textarea name="delays" rows={2} defaultValue={editing?.delays ?? ''} /></label>
        <label>Safety observations<textarea name="safety_observations" rows={2} defaultValue={editing?.safety_observations ?? ''} /></label>
        <label>Quality observations<textarea name="quality_observations" rows={2} defaultValue={editing?.quality_observations ?? ''} /></label>
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={() => { setCreating(false); setEditing(null) }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save draft'}</button></div>
    </form>}
    <section className="panel projects-directory">
      <div className="panel-heading"><div><span className="eyebrow">REPORT REGISTER</span><h2>Site reports</h2></div><label className="filter-control">Status<select aria-label="Filter reports by status" onChange={(event) => setFilter(event.target.value)} value={filter}><option value="all">All reports</option><option value="draft">Draft</option><option value="submitted">Submitted</option><option value="returned">Returned</option><option value="approved">Approved</option></select></label></div>
      {loading ? <p className="api-loading">Loading reports…</p> : visibleReports.length ? <div className="table-scroll"><table className="project-table expanded site-report-table">
        <thead><tr><th>Project</th><th>Date</th><th>Type</th><th>Status</th><th>Work summary</th><th>Review comment</th><th>Evidence</th><th>Actions</th></tr></thead>
        <tbody>{visibleReports.map((report) => <Fragment key={report.id}>
          <tr>
            <td data-label="Project">{projectLabel(report.project)}</td>
            <td data-label="Date">{report.report_date}</td>
            <td data-label="Type">{report.report_type}</td>
            <td data-label="Status"><span className={`status-badge ${report.status}`}>{report.status}</span></td>
            <td data-label="Work summary">{report.work_summary || '—'}</td>
            <td data-label="Review comment">{report.supervisor_comment || '—'}</td>
            <td data-label="Evidence"><button aria-controls={`report-evidence-${report.id}`} aria-expanded={expandedReportId === report.id} className="text-button" onClick={() => toggleAttachments(report)} type="button">Evidence</button></td>
            <td data-label="Actions">
              <div className="row-actions">
                {canSubmit && ['draft', 'returned'].includes(report.status) && <>
                  <button className="text-button" disabled={transitioningId === report.id} onClick={() => { setEditing(report); setCreating(true); setNotice('') }} type="button">Edit</button>
                  <button className="text-button" disabled={transitioningId === report.id} onClick={() => void transition(report, 'submit')} type="button">Submit</button>
                </>}
                {canReview && report.status === 'submitted' && <button className="text-button" onClick={() => { setReviewingId((current) => current === report.id ? '' : report.id); setReviewComment(report.supervisor_comment); setNotice('') }} type="button">{reviewingId === report.id ? 'Close review' : 'Review'}</button>}
              </div>
              {canReview && reviewingId === report.id && report.status === 'submitted' && <div className="review-controls">
                <label>Supervisor comment<textarea onChange={(event) => setReviewComment(event.target.value)} rows={2} value={reviewComment} /></label>
                <div className="row-actions">
                  <button className="text-button" disabled={transitioningId === report.id} onClick={() => void transition(report, 'review', 'approved')} type="button">{transitioningId === report.id ? 'Saving…' : 'Approve'}</button>
                  <button className="text-button danger-text" disabled={transitioningId === report.id} onClick={() => void transition(report, 'review', 'returned')} type="button">Return for correction</button>
                </div>
              </div>}
            </td>
          </tr>
          {expandedReportId === report.id && <tr className="site-evidence-row"><td colSpan={8}>
            <section aria-labelledby={`report-evidence-${report.id}-title`} className="attachment-panel" id={`report-evidence-${report.id}`}>
              <div className="attachment-panel-heading">
                <div><span className="eyebrow">FIELD EVIDENCE</span><h3 id={`report-evidence-${report.id}-title`}>Attachments for {projectLabel(report.project)}</h3></div>
                <button className="text-button" onClick={() => toggleAttachments(report)} type="button">Close</button>
              </div>
              {attachmentsLoading ? <p className="api-loading">Loading evidence…</p> : attachments.length ? <ul className="attachment-list">
                {attachments.map((attachment) => <li key={attachment.id}>
                  <div className="attachment-file-copy">
                    <strong>{attachment.file_name}</strong>
                    <span>{attachment.kind === 'photo' ? 'Photograph' : 'Supporting document'} · {formatFileSize(attachment.file_size)}{attachment.description ? ` · ${attachment.description}` : ''}</span>
                  </div>
                  <div className="row-actions">
                    <button className="text-button" disabled={attachmentActionId === attachment.id} onClick={() => void downloadAttachment(attachment)} type="button">{attachmentActionId === attachment.id ? 'Working…' : 'Download'}</button>
                    {canSubmit && report.status === 'draft' && <button className="text-button danger-text" disabled={attachmentActionId === attachment.id} onClick={() => void deleteAttachment(attachment)} type="button">Remove</button>}
                  </div>
                </li>)}
              </ul> : <p className="attachment-empty">No evidence has been attached to this report yet.</p>}
              {canSubmit && report.status === 'draft' ? <form className="attachment-upload-form" onSubmit={(event) => void uploadAttachment(report, event)}>
                <input name="report" type="hidden" value={report.id} />
                <label>Evidence type<select name="kind" onChange={(event) => { if (event.target.value === 'photo' || event.target.value === 'document') setAttachmentKind(event.target.value) }} value={attachmentKind}><option value="photo">Photograph</option><option value="document">Supporting document</option></select></label>
                <label>Choose file<input accept={attachmentKind === 'photo' ? 'image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp' : 'application/pdf,image/jpeg,image/png,image/webp,.pdf,.jpg,.jpeg,.png,.webp'} name="file" required type="file" /></label>
                <label>Description (optional)<input maxLength={500} name="description" placeholder="What does this evidence show?" /></label>
                <button className="button-primary" disabled={attachmentSaving} type="submit">{attachmentSaving ? 'Uploading…' : 'Upload evidence'}</button>
              </form> : <p className="attachment-readonly">Evidence is read-only after report submission.</p>}
            </section>
          </td></tr>}
        </Fragment>)}</tbody>
      </table></div> : <EmptyState description={canSubmit ? 'Create a draft report to start tracking site activity.' : 'No reports are available in your assigned scope.'} icon="site" title="No site reports" />}
    </section>
    {canViewConsumption && <MaterialConsumptionSection projects={projects} reports={reports} canManage={canManageConsumption} />}
  </div>
}

function MaterialConsumptionSection({ projects, reports, canManage }: { projects: ProjectOption[]; reports: SiteReport[]; canManage: boolean }) {
  const [allocations, setAllocations] = useState<MaterialAllocation[]>([])
  const [consumptions, setConsumptions] = useState<MaterialConsumption[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [projectId, setProjectId] = useState(projects[0]?.id ?? '')
  const [allocationId, setAllocationId] = useState('')
  const [consumptionDate, setConsumptionDate] = useState(today)
  const [reportId, setReportId] = useState('')
  const projectScope = projects.map((project) => project.id).join(',')
  const activeProjectId = projects.some((project) => project.id === projectId) ? projectId : projects[0]?.id ?? ''

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const projectIds = projectScope.split(',').filter(Boolean)
      const [consumptionPages, allocationPages] = await Promise.all([
        Promise.all(projectIds.map((id) => apiList<MaterialConsumption>(`/api/site/material-consumption/?project=${encodeURIComponent(id)}&page_size=100`, signal))),
        Promise.all(projectIds.map((id) => apiList<MaterialAllocation>(`/api/inventory/material-allocations/?project=${encodeURIComponent(id)}&page_size=100`, signal))),
      ])
      setConsumptions(consumptionPages.flatMap(unwrapList))
      setAllocations(allocationPages.flatMap(unwrapList))
      setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause))
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [projectScope])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- Consumption lists update after their scoped API requests complete.
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  const projectLabel = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const availableAllocations = allocations.filter((allocation) => allocation.project === activeProjectId && Number(allocation.remaining_quantity) > 0)
  const selectedAllocation = availableAllocations.find((allocation) => allocation.id === allocationId)
  const matchingDraftReports = reports.filter((report) => report.project === activeProjectId && report.status === 'draft' && report.report_date === consumptionDate)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      await apiRequest('/api/site/material-consumption/', {
        method: 'POST',
        body: JSON.stringify({
          project: values.project,
          allocation: values.allocation,
          consumption_date: values.consumption_date,
          quantity: values.quantity,
          report: values.report || null,
          notes: values.notes,
        }),
      })
      setShowForm(false)
      setAllocationId('')
      setReportId('')
      setNotice('Material consumption recorded and stock updated.')
      await reload()
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setSaving(false)
    }
  }

  return <section className="panel projects-directory">
    <div className="panel-heading">
      <div><span className="eyebrow">FIELD MATERIALS</span><h2>Material consumption</h2></div>
      <div className="panel-heading-actions"><span className="record-count">{consumptions.length} records</span>{canManage && <button className="button-secondary" onClick={() => setShowForm((open) => !open)} type="button">{showForm ? 'Close form' : 'Record consumption'}</button>}</div>
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    {showForm && canManage && <form className="api-form" onSubmit={(event) => void submit(event)}>
      <div className="panel-heading"><div><span className="eyebrow">STOCK-ISSUED MATERIAL</span><h3>Record project consumption</h3></div></div>
      <div className="api-form-grid">
        <label>Project<select name="project" onChange={(event) => { setProjectId(event.target.value); setAllocationId(''); setReportId('') }} required value={activeProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
        <label>Available allocation<select name="allocation" onChange={(event) => setAllocationId(event.target.value)} required value={allocationId}><option value="">Select allocated material</option>{availableAllocations.map((allocation) => <option key={allocation.id} value={allocation.id}>{allocation.material_code ? `${allocation.material_code} · ` : ''}{allocation.material_name} · {allocation.remaining_quantity} {allocation.unit_of_measure} remaining · {allocation.destination_location_name}</option>)}</select>{activeProjectId && availableAllocations.length === 0 && <span className="project-meta">No unconsumed allocations are available for this project.</span>}</label>
        <label>Consumption date<input name="consumption_date" onChange={(event) => { setConsumptionDate(event.target.value); setReportId('') }} required type="date" value={consumptionDate} /></label>
        <label>Quantity<input max={selectedAllocation?.remaining_quantity} min="0.001" name="quantity" required step="0.001" type="number" />{selectedAllocation && <span className="project-meta">Up to {selectedAllocation.remaining_quantity} {selectedAllocation.unit_of_measure} remaining.</span>}</label>
        <label className="api-form-wide">Draft site report (optional)<select name="report" onChange={(event) => setReportId(event.target.value)} value={reportId}><option value="">Do not link a report</option>{matchingDraftReports.map((report) => <option key={report.id} value={report.id}>{report.report_type} report · {report.report_date}</option>)}</select></label>
        <label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label>
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving || !availableAllocations.length} type="submit">{saving ? 'Saving…' : 'Save consumption'}</button></div>
    </form>}
    {loading ? <p className="api-loading">Loading material consumption…</p> : consumptions.length ? <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Project</th><th>Date</th><th>Material</th><th>Quantity</th><th>Site report</th><th>Notes</th></tr></thead><tbody>
      {consumptions.map((item) => <tr key={item.id}><td>{projectLabel(item.project)}</td><td>{item.consumption_date}</td><td>{item.material_identifier ? `${item.material_identifier} · ` : ''}{item.material_name}</td><td>{item.quantity} {item.unit}</td><td>{item.report ? reports.find((report) => report.id === item.report)?.report_date ?? 'Linked report' : '—'}</td><td>{item.notes || '—'}</td></tr>)}
    </tbody></table></div> : <EmptyState description="Project consumption appears here after materials are allocated and recorded from the field." icon="inventory" title="No consumption records" />}
  </section>
}
