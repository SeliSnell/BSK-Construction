import { Fragment, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { apiDelete, apiDownload, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'
import { DetailModal, type DetailField } from './DetailModal'
import { Icon } from './Icon'
import { DailyReportWizard } from './field/DailyReportWizard'
import { WorkdayAttendanceFlow } from './field/WorkdayAttendanceFlow'
import { MaterialUsageFlow } from './field/MaterialUsageFlow'
import { EquipmentUsageFlow } from './field/EquipmentUsageFlow'
import { IssueReportFlow } from './field/IssueReportFlow'
import { ActivityProgressModal } from './field/ActivityProgressModal'

// ─── Types ───────────────────────────────────────────────────────────────────

type ProjectOption = { id: string; name: string; code: string }
type SiteOption = { id: string; project: string; name: string; code: string; status: string }
type PlannedWork = { id: string; project: string; work_package?: string | null; code?: string; name: string; is_active: boolean }
type ReportActivity = { id: string; report: string; task: string | null; work_package: string | null; description: string; work_completed: string; work_in_progress: string; quantity: string | null; unit: string; sequence: number }
type EquipmentRecord = { id: string; report: string | null; equipment_name: string; equipment_identifier: string; usage_date: string; hours_used: string; notes: string }
type EquipmentCustody = { id: string; project: string; site: string | null; equipment_name: string; equipment_identifier: string; issued_to_worker: string | null; issued_to_user: string | null; issued_at: string; condition_out: string; issue_notes: string; returned_at: string | null; condition_in: string; return_notes: string }
type FieldRecordGroup = { count: number; records: { id: string; url: string }[] }
type SiteReport = {
  id: string; project: string; site: string | null; report_type: string; report_date: string
  period_start: string | null; period_end: string | null
  weather: string; work_summary: string; work_in_progress: string; challenges: string; delays: string
  safety_observations: string; quality_observations: string; supervisor_comment: string; status: string
  field_records?: Record<string, FieldRecordGroup>
}
type SiteObservation = {
  id: string; report: string; category: 'quality' | 'safety' | 'issue'; severity: 'low' | 'medium' | 'high' | 'critical'
  status: 'open' | 'in_progress' | 'resolved'; title: string; description: string; location: string
  assigned_to: number | null; due_date: string | null; resolution: string; resolved_at: string | null
  reported_by: number; created_at: string; updated_at: string; work_package: string | null; task: string | null
}
type MaterialAllocation = {
  id: string; project: string; site: string | null; material_name: string; material_code: string; unit_of_measure: string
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
type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }
type MainTab = 'reports' | 'consumption' | 'observations'
type DetailTab = 'summary' | 'activities' | 'equipment' | 'attachments' | 'observations' | 'consumption'

type Props = {
  projects: ProjectOption[]; canSubmit: boolean; canReview: boolean
  canViewConsumption: boolean; canManageConsumption: boolean
  canViewObservations: boolean; canManageObservations: boolean
  canManageWorkforce: boolean; canRequestMaterials: boolean
  canViewEquipment: boolean; canManageEquipment: boolean
  activeProjectId?: string
  onNavigate: (page: string) => void
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function messageFor(error: unknown) {
  if (!(error instanceof ApiError)) return 'The site report service could not be reached.'
  const details = error.details
  if (details && typeof details === 'object') return Object.values(details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof details === 'string' ? details : error.message
}
function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
function formatFileSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

const STATUS_LABEL: Record<string, string> = { draft: 'Draft', submitted: 'Submitted', returned: 'Returned', approved: 'Approved' }
const SEV_LABEL: Record<string, string> = { low: 'Low', medium: 'Medium', high: 'High', critical: 'Critical' }
const CAT_LABEL: Record<string, string> = { quality: 'Quality', safety: 'Safety', issue: 'Site issue' }
const OBS_STATUS_LABEL: Record<string, string> = { open: 'Open', in_progress: 'In progress', resolved: 'Resolved' }
const PAGE_SIZE = 15

// ─── Main component ───────────────────────────────────────────────────────────

export function SiteOperationsPage({
  projects, canSubmit, canReview, canViewConsumption, canManageConsumption,
  canViewObservations, canManageObservations, canManageWorkforce, canRequestMaterials,
  canViewEquipment, canManageEquipment, activeProjectId, onNavigate,
}: Props) {
  // Top-level tab
  const [mainTab, setMainTab] = useState<MainTab>('reports')

  // Filter state (reports tab)
  const [filterProject, setFilterProject] = useState(activeProjectId ?? projects[0]?.id ?? '')
  const [filterSite, setFilterSite] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [filterDateFrom, setFilterDateFrom] = useState('')
  const [filterDateTo, setFilterDateTo] = useState('')

  // Report list state
  const [reports, setReports] = useState<SiteReport[]>([])
  const [reportCount, setReportCount] = useState(0)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [sites, setSites] = useState<SiteOption[]>([])

  // Selected report + detail
  const [selectedReport, setSelectedReport] = useState<SiteReport | null>(null)
  const [detailTab, setDetailTab] = useState<DetailTab>('summary')
  const [activities, setActivities] = useState<ReportActivity[]>([])
  const [equipmentUsage, setEquipmentUsage] = useState<EquipmentRecord[]>([])
  const [custodyRecords, setCustodyRecords] = useState<EquipmentCustody[]>([])
  const [attachments, setAttachments] = useState<ReportAttachment[]>([])
  const [reportObservations, setReportObservations] = useState<SiteObservation[]>([])
  const [reportConsumptions, setReportConsumptions] = useState<MaterialConsumption[]>([])
  const [allocations, setAllocations] = useState<MaterialAllocation[]>([])
  const [workPackages, setWorkPackages] = useState<PlannedWork[]>([])
  const [tasks, setTasks] = useState<PlannedWork[]>([])
  const [detailLoading, setDetailLoading] = useState(false)

  // Form / action state
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<SiteReport | null>(null)
  const [formProjectId, setFormProjectId] = useState('')
  const [formSiteId, setFormSiteId] = useState('')
  const [saving, setSaving] = useState(false)
  const [activitySaving, setActivitySaving] = useState(false)
  const [editingActivity, setEditingActivity] = useState<ReportActivity | null>(null)
  const [activityPackageFilter, setActivityPackageFilter] = useState('')
  const [selectedActivity, setSelectedActivity] = useState<ReportActivity | null>(null)
  const [attachmentSaving, setAttachmentSaving] = useState(false)
  const [attachmentActionId, setAttachmentActionId] = useState('')
  const [attachmentKind, setAttachmentKind] = useState<'photo' | 'document'>('photo')
  const [reviewingId, setReviewingId] = useState('')
  const [reviewComment, setReviewComment] = useState('')
  const [guidedFlow, setGuidedFlow] = useState<null | 'daily-report' | 'attendance' | 'material' | 'equipment' | 'issue'>(null)
  const [progressActivity, setProgressActivity] = useState<ReportActivity | null>(null)
  const [transitioningId, setTransitioningId] = useState('')
  const [obsSaving, setObsSaving] = useState(false)
  const [consSaving, setConsSaving] = useState(false)
  const [obsAllocationId, setObsAllocationId] = useState('')

  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const detailController = useRef<AbortController | null>(null)

  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) {
      setFilterProject(activeProjectId)
      setFormProjectId(activeProjectId)
    }
  }, [activeProjectId, projects])

  // Load sites when project filter changes
  useEffect(() => {
    if (!filterProject) return
    const controller = new AbortController()
    apiList<SiteOption>(`/api/projects/sites/?project=${encodeURIComponent(filterProject)}&page_size=100`, controller.signal)
      .then((r) => { setSites(unwrapList(r)); setFilterSite('') })
      .catch((cause) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause)) })
    return () => controller.abort()
  }, [filterProject])

  // Load reports whenever filters or page change
  const loadReports = useCallback(async (signal?: AbortSignal) => {
    if (!canSubmit && !canReview) { setReports([]); setLoading(false); return }
    setLoading(true)
    try {
      const params = new URLSearchParams({ page_size: String(PAGE_SIZE), page: String(page) })
      if (filterProject) params.set('project', filterProject)
      if (filterSite) params.set('site', filterSite)
      if (filterStatus) params.set('status', filterStatus)
      if (filterDateFrom) params.set('report_date_after', filterDateFrom)
      if (filterDateTo) params.set('report_date_before', filterDateTo)
      const result = await apiRequest<Page<SiteReport>>(`/api/site/reports/?${params.toString()}`, { signal })
      setReports(result.results); setReportCount(result.count); setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause))
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [filterProject, filterSite, filterStatus, filterDateFrom, filterDateTo, page, canSubmit, canReview])

  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => {
    const controller = new AbortController()
    void loadReports(controller.signal)
    return () => controller.abort()
  }, [loadReports])

  // Load detail data when a report is selected
  useEffect(() => {
    detailController.current?.abort()
    if (!selectedReport) return
    const controller = new AbortController()
    detailController.current = controller
    setDetailLoading(true)
    setActivities([]); setEquipmentUsage([]); setCustodyRecords([]); setAttachments([])
    setReportObservations([]); setReportConsumptions([]); setAllocations([])
    setWorkPackages([]); setTasks([])
    const fetchAll = async () => {
      const requests = await Promise.allSettled([
        apiList<ReportAttachment>(`/api/site/attachments/?report=${selectedReport.id}&page_size=100`, controller.signal),
        apiList<ReportActivity>(`/api/site/activities/?report=${selectedReport.id}&page_size=100`, controller.signal),
        apiList<PlannedWork>(`/api/projects/work-packages/?project=${selectedReport.project}&page_size=100`, controller.signal),
        apiList<PlannedWork>(`/api/projects/tasks/?project=${selectedReport.project}&page_size=200`, controller.signal),
        canViewEquipment ? apiList<EquipmentRecord>(`/api/site/equipment-usage/?project=${encodeURIComponent(selectedReport.project)}&report=${selectedReport.id}&page_size=100`, controller.signal) : Promise.resolve([]),
        canViewObservations ? apiList<SiteObservation>(`/api/site/observations/?report=${selectedReport.id}&page_size=100`, controller.signal) : Promise.resolve([]),
        canViewConsumption ? apiList<MaterialConsumption>(`/api/site/material-consumption/?project=${selectedReport.project}&page_size=100`, controller.signal) : Promise.resolve([]),
        canViewConsumption ? apiList<MaterialAllocation>(`/api/inventory/material-allocations/?project=${selectedReport.project}&page_size=100`, controller.signal) : Promise.resolve([]),
        canViewEquipment ? apiList<EquipmentCustody>(`/api/site/equipment-custody/?project=${selectedReport.project}&page_size=100`, controller.signal) : Promise.resolve([]),
      ])
      const valueAt = <T,>(index: number): T[] => {
        const result = requests[index]
        return result.status === 'fulfilled' ? unwrapList(result.value as T[] | Page<T>) : []
      }
      setAttachments(valueAt<ReportAttachment>(0))
      setActivities(valueAt<ReportActivity>(1))
      setWorkPackages(valueAt<PlannedWork>(2))
      setTasks(valueAt<PlannedWork>(3))
      setEquipmentUsage(valueAt<EquipmentRecord>(4))
      setReportObservations(valueAt<SiteObservation>(5))
      const consumptions = valueAt<MaterialConsumption>(6)
      setReportConsumptions(consumptions.filter((c) => c.report === selectedReport.id))
      setAllocations(valueAt<MaterialAllocation>(7))
      setCustodyRecords(valueAt<EquipmentCustody>(8))

      const rejected = requests.find((result) => result.status === 'rejected')
      if (rejected?.status === 'rejected' && !(rejected.reason instanceof DOMException && rejected.reason.name === 'AbortError')) {
        setError(messageFor(rejected.reason))
      }
    }
    void fetchAll().finally(() => { if (!controller.signal.aborted) setDetailLoading(false) })
    return () => controller.abort()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedReport?.id, canViewEquipment, canViewObservations, canViewConsumption])

  useEffect(() => () => detailController.current?.abort(), [])

  function applyFilters(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setPage(1); setSelectedReport(null)
  }
  function clearFilters() {
    setFilterProject(projects[0]?.id ?? ''); setFilterSite(''); setFilterStatus('')
    setFilterDateFrom(''); setFilterDateTo(''); setPage(1); setSelectedReport(null)
  }
  function selectReport(report: SiteReport) {
    if (selectedReport?.id === report.id) { setSelectedReport(null); return }
    setSelectedReport(report); setDetailTab('summary')
    setReviewingId(''); setReviewComment(''); setError('')
  }

  async function saveReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = { ...values, period_start: values.period_start || null, period_end: values.period_end || null }
    try {
      const saved = await apiRequest<SiteReport>(
        editing ? `/api/site/reports/${editing.id}/` : '/api/site/reports/',
        { method: editing ? 'PATCH' : 'POST', body: JSON.stringify(payload) }
      )
      setCreating(false); setEditing(null); setNotice(editing ? 'Report updated.' : 'Draft report saved.')
      await loadReports(); setSelectedReport(saved)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setSaving(false) }
  }

  async function transition(report: SiteReport, action: 'submit' | 'review', decision?: 'approved' | 'returned') {
    setTransitioningId(report.id); setError(''); setNotice('')
    try {
      const updated = await apiRequest<SiteReport>(`/api/site/reports/${report.id}/${action}/`, {
        method: 'POST',
        body: JSON.stringify(action === 'review' ? { decision, supervisor_comment: reviewComment } : {}),
      })
      setReports((cur) => cur.map((r) => r.id === updated.id ? updated : r))
      if (selectedReport?.id === updated.id) setSelectedReport(updated)
      if (action === 'review') { setReviewingId(''); setReviewComment('') }
      if (action === 'submit' && editing?.id === report.id) { setCreating(false); setEditing(null) }
      setNotice(decision === 'returned' ? 'Report returned.' : decision === 'approved' ? 'Report approved.' : 'Report submitted for review.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setTransitioningId('') }
  }

  async function addActivity(event: FormEvent<HTMLFormElement>) {
    if (!selectedReport) return
    event.preventDefault(); setActivitySaving(true); setError(''); setNotice('')
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form).entries())
    try {
      const path = editingActivity ? `/api/site/activities/${editingActivity.id}/` : '/api/site/activities/'
      const saved = await apiRequest<ReportActivity>(path, {
        method: editingActivity ? 'PATCH' : 'POST',
        body: JSON.stringify({ ...values, report: selectedReport.id, work_package: values.work_package || null, task: values.task || null, quantity: values.quantity || null, sequence: activities.length + 1 }),
      })
      setActivities((cur) => editingActivity ? cur.map((item) => item.id === saved.id ? saved : item) : [...cur, saved])
      setNotice(editingActivity ? 'Activity updated.' : 'Activity added.')
      setEditingActivity(null); setActivityPackageFilter(''); form.reset()
    } catch (cause) { setError(messageFor(cause)) }
    finally { setActivitySaving(false) }
  }

  async function deleteActivity(activity: ReportActivity) {
    if (!window.confirm('Delete this work activity?')) return
    setActivitySaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`/api/site/activities/${activity.id}/`)
      setActivities((cur) => cur.filter((item) => item.id !== activity.id))
      setSelectedActivity(null); setEditingActivity(null); setNotice('Activity deleted.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setActivitySaving(false) }
  }

  function editActivity(activity: ReportActivity) {
    setEditingActivity(activity)
    setActivityPackageFilter(activity.work_package ?? '')
    setSelectedActivity(null)
  }

  async function addEquipmentUsage(event: FormEvent<HTMLFormElement>) {
    if (!selectedReport) return
    event.preventDefault(); setActivitySaving(true); setError(''); setNotice('')
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form).entries())
    try {
      const saved = await apiRequest<EquipmentRecord>('/api/site/equipment-usage/', {
        method: 'POST',
        body: JSON.stringify({ ...values, project: selectedReport.project, report: selectedReport.id, usage_date: selectedReport.report_date }),
      })
      setEquipmentUsage((cur) => [saved, ...cur]); setNotice('Equipment use recorded.'); form.reset()
    } catch (cause) { setError(messageFor(cause)) }
    finally { setActivitySaving(false) }
  }

  async function uploadAttachment(event: FormEvent<HTMLFormElement>) {
    if (!selectedReport) return
    event.preventDefault(); setAttachmentSaving(true); setError(''); setNotice('')
    const form = event.currentTarget
    const body = new FormData(form); body.set('report', selectedReport.id)
    try {
      const saved = await apiRequest<ReportAttachment>('/api/site/attachments/', { method: 'POST', body })
      setAttachments((cur) => [saved, ...cur]); form.reset(); setAttachmentKind('photo')
      setNotice(`${saved.file_name} uploaded.`)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentSaving(false) }
  }

  async function downloadAttachment(attachment: ReportAttachment) {
    setAttachmentActionId(attachment.id); setError('')
    try {
      const file = await apiDownload(`/api/site/attachments/${attachment.id}/download/`)
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url; link.download = attachment.file_name; link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentActionId('') }
  }

  async function deleteAttachment(attachment: ReportAttachment) {
    setAttachmentActionId(attachment.id); setError(''); setNotice('')
    try {
      await apiDelete(`/api/site/attachments/${attachment.id}/`)
      setAttachments((cur) => cur.filter((a) => a.id !== attachment.id))
      setNotice(`${attachment.file_name} removed.`)
    } catch (cause) { setError(messageFor(cause)) }
    finally { setAttachmentActionId('') }
  }

  async function addObservation(event: FormEvent<HTMLFormElement>) {
    if (!selectedReport) return
    event.preventDefault(); setObsSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      const saved = await apiRequest<SiteObservation>('/api/site/observations/', {
        method: 'POST',
        body: JSON.stringify({ report: selectedReport.id, category: values.category, severity: values.severity, title: values.title, description: values.description, location: values.location || '', due_date: values.due_date || null }),
      })
      setReportObservations((cur) => [saved, ...cur]); setNotice('Observation recorded.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setObsSaving(false) }
  }

  async function addConsumption(event: FormEvent<HTMLFormElement>) {
    if (!selectedReport) return
    event.preventDefault(); setConsSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      await apiRequest('/api/site/material-consumption/', {
        method: 'POST',
        body: JSON.stringify({ project: selectedReport.project, allocation: values.allocation, consumption_date: selectedReport.report_date, quantity: values.quantity, report: selectedReport.id, notes: values.notes }),
      })
      setObsAllocationId(''); setNotice('Material consumption recorded.')
      const [consRes, allocRes] = await Promise.all([
        apiList<MaterialConsumption>(`/api/site/material-consumption/?project=${selectedReport.project}&page_size=100`),
        apiList<MaterialAllocation>(`/api/inventory/material-allocations/?project=${selectedReport.project}&page_size=100`),
      ])
      const allCons = unwrapList(consRes) as MaterialConsumption[]
      setReportConsumptions(allCons.filter((c) => c.report === selectedReport.id))
      setAllocations(unwrapList(allocRes))
    } catch (cause) { setError(messageFor(cause)) }
    finally { setConsSaving(false) }
  }

  function continueIn(destination: string) {
    if (!selectedReport) return
    sessionStorage.setItem('site-workflow-context', JSON.stringify({ project: selectedReport.project, site: selectedReport.site, report: selectedReport.id, report_date: selectedReport.report_date }))
    onNavigate(destination)
  }

  const projectName = (id: string) => { const p = projects.find((x) => x.id === id); return p ? `${p.code} · ${p.name}` : id }
  const siteName = (id: string | null) => id ? (sites.find((s) => s.id === id)?.name ?? 'Site') : '—'
  const wpName = (id: string | null) => id ? (workPackages.find((w) => w.id === id)?.name ?? '—') : '—'
  const taskName = (id: string | null) => id ? (tasks.find((t) => t.id === id)?.name ?? '—') : '—'
  const availableAllocations = allocations.filter((a) => Number(a.remaining_quantity) > 0 && (!selectedReport?.site || a.site === selectedReport.site))
  const totalPages = Math.ceil(reportCount / PAGE_SIZE)

  // ─── Render ───────────────────────────────────────────────────────────────

  return <div className="site-page">
    <div className="page-heading">
      <div><span className="eyebrow">FIELD WORKSPACE</span><h1>Site operations</h1><p>Capture daily site conditions and work progress, then submit reports for review.</p></div>
      {canSubmit && mainTab === 'reports' && <button className="button-primary" onClick={() => { setEditing(null); setFormProjectId(filterProject); setFormSiteId(filterSite); setCreating((o) => !o); setNotice('') }} type="button">{creating ? 'Close form' : 'New site report'}</button>}
    </div>

    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void loadReports()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}

    {/* ── Mobile-first Guided Field Flows ── */}
    <div aria-label="Guided field workflows" className="bsk-field-launcher">
      {canSubmit && (
        <button
          className="bsk-field-launcher-btn is-primary"
          onClick={() => setGuidedFlow((cur) => cur === 'daily-report' ? null : 'daily-report')}
          type="button"
        >
          <Icon name="site" size={17} />
          <span>Guided daily report</span>
        </button>
      )}
      {canManageWorkforce && (
        <button
          className="bsk-field-launcher-btn"
          onClick={() => setGuidedFlow((cur) => cur === 'attendance' ? null : 'attendance')}
          type="button"
        >
          <Icon name="workforce" size={17} />
          <span>Crew check-in</span>
        </button>
      )}
      {canManageConsumption && (
        <button
          className="bsk-field-launcher-btn"
          onClick={() => setGuidedFlow((cur) => cur === 'material' ? null : 'material')}
          type="button"
        >
          <Icon name="inventory" size={17} />
          <span>Material usage</span>
        </button>
      )}
      {canManageEquipment && (
        <button
          className="bsk-field-launcher-btn"
          onClick={() => setGuidedFlow((cur) => cur === 'equipment' ? null : 'equipment')}
          type="button"
        >
          <Icon name="clock" size={17} />
          <span>Equipment usage</span>
        </button>
      )}
      {canManageObservations && (
        <button
          className="bsk-field-launcher-btn"
          onClick={() => setGuidedFlow((cur) => cur === 'issue' ? null : 'issue')}
          type="button"
        >
          <Icon name="issues" size={17} />
          <span>Report issue</span>
        </button>
      )}
    </div>

    {guidedFlow === 'daily-report' && (activeProjectId || filterProject) && (
      <div style={{ marginBottom: '16px' }}>
        <DailyReportWizard
          onCancel={() => setGuidedFlow(null)}
          onComplete={(msg) => { setGuidedFlow(null); setNotice(msg); void loadReports() }}
          projectId={activeProjectId || filterProject}
          projectName={projectName(activeProjectId || filterProject)}
        />
      </div>
    )}

    {guidedFlow === 'attendance' && (activeProjectId || filterProject) && (
      <div style={{ marginBottom: '16px' }}>
        <WorkdayAttendanceFlow
          onCancel={() => setGuidedFlow(null)}
          onComplete={(msg) => setNotice(msg)}
          projectId={activeProjectId || filterProject}
          projectName={projectName(activeProjectId || filterProject)}
        />
      </div>
    )}

    {guidedFlow === 'material' && (activeProjectId || filterProject) && (
      <div style={{ marginBottom: '16px' }}>
        <MaterialUsageFlow
          onCancel={() => setGuidedFlow(null)}
          onComplete={(msg) => { setGuidedFlow(null); setNotice(msg) }}
          projectId={activeProjectId || filterProject}
          projectName={projectName(activeProjectId || filterProject)}
          reportId={selectedReport?.id ?? null}
        />
      </div>
    )}

    {guidedFlow === 'equipment' && (activeProjectId || filterProject) && (
      <div style={{ marginBottom: '16px' }}>
        <EquipmentUsageFlow
          onCancel={() => setGuidedFlow(null)}
          onComplete={(msg) => { setGuidedFlow(null); setNotice(msg) }}
          projectId={activeProjectId || filterProject}
          projectName={projectName(activeProjectId || filterProject)}
          reportId={selectedReport?.id ?? null}
        />
      </div>
    )}

    {guidedFlow === 'issue' && (
      <div style={{ marginBottom: '16px' }}>
        <IssueReportFlow
          defaultReportId={selectedReport?.id}
          onCancel={() => setGuidedFlow(null)}
          onComplete={(msg) => { setGuidedFlow(null); setNotice(msg); void loadReports() }}
          projectName={projectName(activeProjectId || filterProject)}
          reports={reports}
        />
      </div>
    )}

    {/* ── Top-level tabs ── */}
    <div className="module-tabs" role="tablist" aria-label="Site operations sections">
      <button aria-selected={mainTab === 'reports'} className={mainTab === 'reports' ? 'active' : ''} onClick={() => setMainTab('reports')} role="tab" type="button">Reports</button>
      {canViewConsumption && <button aria-selected={mainTab === 'consumption'} className={mainTab === 'consumption' ? 'active' : ''} onClick={() => setMainTab('consumption')} role="tab" type="button">Material Consumption</button>}
      {canViewObservations && <button aria-selected={mainTab === 'observations'} className={mainTab === 'observations' ? 'active' : ''} onClick={() => setMainTab('observations')} role="tab" type="button">Observations</button>}
    </div>

    {/* ══ REPORTS TAB ════════════════════════════════════════════════════════ */}
    {mainTab === 'reports' && <>
      {/* New report form */}
      {creating && <form className="panel api-form" onSubmit={saveReport}>
        <div className="panel-heading"><div><span className="eyebrow">{editing ? 'EDIT REPORT' : 'NEW REPORT'}</span><h2>{editing ? 'Update site report' : 'Create site report'}</h2></div></div>
        <div className="api-form-grid">
          <label>Project<select name="project" required onChange={(e) => { setFormProjectId(e.target.value); setFormSiteId('') }} value={editing?.project ?? formProjectId} disabled={Boolean(editing)}><option value="">Select project</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}</select></label>
          <label>Site / work area<select name="site" onChange={(e) => setFormSiteId(e.target.value)} value={editing?.site ?? formSiteId}><option value="">Project-wide / not assigned</option>{sites.filter((s) => s.project === (editing?.project ?? formProjectId) && (s.status === 'active' || s.id === editing?.site)).map((s) => <option key={s.id} value={s.id}>{s.code ? `${s.code} · ` : ''}{s.name}</option>)}</select></label>
          <label>Report type<select name="report_type" defaultValue={editing?.report_type ?? 'daily'}><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="periodic">Periodic</option></select></label>
          <label>Report date<input name="report_date" required type="date" defaultValue={editing?.report_date ?? todayStr()} /></label>
          <label>Weather<input name="weather" maxLength={100} defaultValue={editing?.weather ?? ''} placeholder="e.g. Clear, 32°C" /></label>
          <label>Period start<input name="period_start" type="date" defaultValue={editing?.period_start ?? ''} /></label>
          <label>Period end<input name="period_end" type="date" defaultValue={editing?.period_end ?? ''} /></label>
          <label className="api-form-wide">Work summary<textarea name="work_summary" rows={3} defaultValue={editing?.work_summary ?? ''} /></label>
          <label className="api-form-wide">Work in progress<textarea name="work_in_progress" rows={2} defaultValue={editing?.work_in_progress ?? ''} /></label>
          <label>Challenges<textarea name="challenges" rows={2} defaultValue={editing?.challenges ?? ''} /></label>
          <label>Delays<textarea name="delays" rows={2} defaultValue={editing?.delays ?? ''} /></label>
          <label>Safety observations<textarea name="safety_observations" rows={2} defaultValue={editing?.safety_observations ?? ''} /></label>
          <label>Quality observations<textarea name="quality_observations" rows={2} defaultValue={editing?.quality_observations ?? ''} /></label>
        </div>
        <div className="api-form-actions"><button className="button-secondary" onClick={() => { setCreating(false); setEditing(null) }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save draft'}</button></div>
      </form>}

      {/* Filter bar */}
      <form className="panel site-ops-filter-bar" onSubmit={applyFilters}>
        <label className="filter-control">Project
          <select aria-label="Filter by project" onChange={(e) => { setFilterProject(e.target.value); setFilterSite(''); setPage(1); setSelectedReport(null) }} value={filterProject}>
            <option value="">All projects</option>
            {projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
          </select>
        </label>
        <label className="filter-control">Site
          <select aria-label="Filter by site" onChange={(e) => { setFilterSite(e.target.value); setPage(1); setSelectedReport(null) }} value={filterSite} disabled={!filterProject}>
            <option value="">All sites</option>
            {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
        <label className="filter-control">Status
          <select aria-label="Filter by status" onChange={(e) => { setFilterStatus(e.target.value); setPage(1); setSelectedReport(null) }} value={filterStatus}>
            <option value="">All statuses</option>
            <option value="draft">Draft</option>
            <option value="submitted">Submitted</option>
            <option value="returned">Returned</option>
            <option value="approved">Approved</option>
          </select>
        </label>
        <label className="filter-control">From<input aria-label="From date" type="date" value={filterDateFrom} onChange={(e) => { setFilterDateFrom(e.target.value); setPage(1); setSelectedReport(null) }} /></label>
        <label className="filter-control">To<input aria-label="To date" type="date" value={filterDateTo} onChange={(e) => { setFilterDateTo(e.target.value); setPage(1); setSelectedReport(null) }} /></label>
        <button className="button-secondary" onClick={clearFilters} type="button">Clear</button>
      </form>

      {/* Report list */}
      <section className="panel projects-directory">
        <div className="panel-heading">
          <div><span className="eyebrow">REPORT REGISTER</span><h2>Site reports</h2></div>
          <span className="record-count">{reportCount} total · page {page} of {Math.max(totalPages, 1)}</span>
        </div>
        {loading ? <p className="api-loading">Loading reports…</p> : reports.length ? <>
          <div className="table-scroll"><table className="project-table expanded site-report-table">
            <thead><tr><th>Date</th><th>Project</th><th>Site</th><th>Type</th><th>Status</th><th>Summary</th><th /></tr></thead>
            <tbody>{reports.map((report) => {
              const isSelected = selectedReport?.id === report.id
              return <tr key={report.id} className={isSelected ? 'selected-row' : ''}>
                <td>{report.report_date}</td>
                <td><span className="project-meta">{projectName(report.project)}</span></td>
                <td>{siteName(report.site)}</td>
                <td>{report.report_type}</td>
                <td><span className={`status-badge ${report.status}`}>{STATUS_LABEL[report.status] ?? report.status}</span></td>
                <td className="report-summary-cell">{report.work_summary || <span className="project-meta">No summary</span>}</td>
                <td><button className="text-button" onClick={() => selectReport(report)} type="button">{isSelected ? 'Close' : 'Open'}</button></td>
              </tr>
            })}</tbody>
          </table></div>

          {/* Pagination */}
          {totalPages > 1 && <div className="site-ops-pagination">
            <button className="button-secondary" disabled={page <= 1} onClick={() => { setPage((p) => p - 1); setSelectedReport(null) }} type="button">← Previous</button>
            <span>Page {page} of {totalPages}</span>
            <button className="button-secondary" disabled={page >= totalPages} onClick={() => { setPage((p) => p + 1); setSelectedReport(null) }} type="button">Next →</button>
          </div>}

          {/* Report detail panel */}
          {selectedReport && <div className="site-report-detail-panel">
            <div className="panel-heading">
              <div>
                <span className="eyebrow">REPORT DETAIL · {selectedReport.status.toUpperCase()}</span>
                <h3>{projectName(selectedReport.project)} · {siteName(selectedReport.site)} · {selectedReport.report_date}</h3>
              </div>
              <div className="row-actions">
                {canSubmit && ['draft', 'returned'].includes(selectedReport.status) && <>
                  <button className="button-secondary" onClick={() => { setEditing(selectedReport); setFormProjectId(selectedReport.project); setFormSiteId(selectedReport.site ?? ''); setCreating(true); setNotice('') }} type="button">Edit</button>
                  <button className="button-primary" disabled={transitioningId === selectedReport.id} onClick={() => void transition(selectedReport, 'submit')} type="button">{transitioningId === selectedReport.id ? 'Submitting…' : 'Submit for review'}</button>
                </>}
                {canReview && selectedReport.status === 'submitted' && <button className="text-button" onClick={() => setReviewingId((r) => r === selectedReport.id ? '' : selectedReport.id)} type="button">{reviewingId === selectedReport.id ? 'Cancel review' : 'Review report'}</button>}
                <button className="button-secondary" onClick={() => setSelectedReport(null)} type="button">Close</button>
              </div>
            </div>

            {/* Review controls */}
            {canReview && reviewingId === selectedReport.id && selectedReport.status === 'submitted' && <div className="review-controls">
              <label>Reviewer comment<textarea onChange={(e) => setReviewComment(e.target.value)} rows={2} value={reviewComment} /></label>
              <div className="row-actions">
                <button className="button-primary" disabled={transitioningId === selectedReport.id} onClick={() => void transition(selectedReport, 'review', 'approved')} type="button">{transitioningId === selectedReport.id ? 'Saving…' : 'Accept report'}</button>
                <button className="text-button danger-text" disabled={transitioningId === selectedReport.id} onClick={() => void transition(selectedReport, 'review', 'returned')} type="button">Return for correction</button>
              </div>
            </div>}

            {/* Detail tabs */}
            <div className="module-tabs" role="tablist" aria-label="Report sections">
              {([
                ['summary', 'Summary'],
                ['activities', `Activities (${activities.length})`],
                canViewEquipment ? ['equipment', `Equipment (${equipmentUsage.length + custodyRecords.length})`] : null,
                ['attachments', `Evidence (${attachments.length})`],
                canViewObservations ? ['observations', `Observations (${reportObservations.length})`] : null,
                canViewConsumption ? ['consumption', `Materials (${reportConsumptions.length})`] : null,
              ] as ([string, string] | null)[]).filter((t): t is [string, string] => t !== null).map(([id, label]) =>
                <button key={id} aria-selected={detailTab === id} className={detailTab === id ? 'active' : ''} onClick={() => setDetailTab(id as DetailTab)} role="tab" type="button">{label}</button>
              )}
            </div>

            {detailLoading && <p className="api-loading">Loading field records…</p>}

            {/* Summary */}
            {!detailLoading && detailTab === 'summary' && <div className="report-summary-panel">
              <div className="project-facts">
                <span><small>Weather</small>{selectedReport.weather || '—'}</span>
                <span><small>Report type</small>{selectedReport.report_type}</span>
                <span><small>Status</small><span className={`status-badge ${selectedReport.status}`}>{STATUS_LABEL[selectedReport.status]}</span></span>
                {selectedReport.period_start && <span><small>Period</small>{selectedReport.period_start} – {selectedReport.period_end}</span>}
              </div>
              {selectedReport.work_summary && <div className="report-text-block"><strong>Work summary</strong><p>{selectedReport.work_summary}</p></div>}
              {selectedReport.work_in_progress && <div className="report-text-block"><strong>Work in progress</strong><p>{selectedReport.work_in_progress}</p></div>}
              {selectedReport.challenges && <div className="report-text-block"><strong>Challenges</strong><p>{selectedReport.challenges}</p></div>}
              {selectedReport.delays && <div className="report-text-block"><strong>Delays</strong><p>{selectedReport.delays}</p></div>}
              {selectedReport.safety_observations && <div className="report-text-block"><strong>Safety observations</strong><p>{selectedReport.safety_observations}</p></div>}
              {selectedReport.quality_observations && <div className="report-text-block"><strong>Quality observations</strong><p>{selectedReport.quality_observations}</p></div>}
              {selectedReport.supervisor_comment && <div className="report-text-block"><strong>Reviewer comment</strong><p>{selectedReport.supervisor_comment}</p></div>}
            </div>}

            {/* Activities */}
            {!detailLoading && detailTab === 'activities' && <div className="report-tab-content">
              {activities.length ? <ul className="attachment-list">{activities.map((a) => <li key={a.id}>
                <div className="attachment-file-copy">
                  <button className="project-link" onClick={() => setSelectedActivity(a)} type="button">{a.description}</button>
                  <span>{a.work_package ? `${wpName(a.work_package)} · ` : ''}{a.task ? `${taskName(a.task)} · ` : ''}{a.work_completed || a.work_in_progress || 'No progress note'}{a.quantity ? ` · ${a.quantity} ${a.unit}` : ''}</span>
                </div>
                {canSubmit && selectedReport.status === 'draft' && <div className="row-actions">
                  <button className="text-button" onClick={() => setSelectedActivity(a)} type="button">View</button>
                  <button className="text-button" onClick={() => setProgressActivity(a)} type="button">Progress &amp; evidence</button>
                  <button className="text-button" onClick={() => editActivity(a)} type="button">Edit</button>
                  <button className="text-button danger-text" onClick={() => void deleteActivity(a)} type="button">Delete</button>
                </div>}
              </li>)}</ul> : <p className="attachment-empty">No activities recorded.</p>}
              {canSubmit && selectedReport.status === 'draft' && <form className="attachment-upload-form" onSubmit={(e) => void addActivity(e)}>
                <div className="panel-heading"><div><span className="eyebrow">WORK ACTIVITY</span><h3>{editingActivity ? 'Edit activity' : 'Record work activity'}</h3></div></div>
                <label>Work package<select name="work_package" value={editingActivity?.work_package ?? activityPackageFilter} onChange={(event) => { setActivityPackageFilter(event.target.value); if (editingActivity) setEditingActivity({ ...editingActivity, work_package: event.target.value || null }) }}><option value="">Not linked</option>{workPackages.filter((w) => w.is_active).map((w) => <option key={w.id} value={w.id}>{w.code ? `${w.code} · ` : ''}{w.name}</option>)}</select></label>
                <label>Task<select name="task" defaultValue={editingActivity?.task ?? ''}><option value="">Select task</option>{tasks.filter((task) => task.is_active && (!activityPackageFilter || task.work_package === activityPackageFilter)).map((task) => <option key={task.id} value={task.id}>{task.code ? `${task.code} · ` : ''}{task.name}</option>)}</select></label>
                <label>Description<input key={`activity-description-${editingActivity?.id ?? 'new'}`} maxLength={500} name="description" defaultValue={editingActivity?.description ?? ''} required /></label>
                <label>Completed<textarea key={`activity-completed-${editingActivity?.id ?? 'new'}`} name="work_completed" rows={2} defaultValue={editingActivity?.work_completed ?? ''} /></label>
                <label>In progress<textarea key={`activity-progress-${editingActivity?.id ?? 'new'}`} name="work_in_progress" rows={2} defaultValue={editingActivity?.work_in_progress ?? ''} /></label>
                <label>Quantity<input key={`activity-quantity-${editingActivity?.id ?? 'new'}`} min="0" name="quantity" step="0.01" type="number" defaultValue={editingActivity?.quantity ?? ''} /></label>
                <label>Unit<select key={`activity-unit-${editingActivity?.id ?? 'new'}`} name="unit" defaultValue={editingActivity?.unit || 'metres'}><option value="metres">metres</option><option value="m">m</option><option value="m²">m²</option><option value="m³">m³</option><option value="units">units</option><option value="bags">bags</option><option value="tonnes">tonnes</option></select></label>
                {editingActivity && <button className="button-secondary" onClick={() => { setEditingActivity(null); setActivityPackageFilter('') }} type="button">Cancel edit</button>}
                <button className="button-primary" disabled={activitySaving} type="submit">{activitySaving ? 'Saving…' : editingActivity ? 'Save activity' : 'Add activity'}</button>
              </form>}
              {canManageWorkforce && selectedReport.status === 'draft' && <button className="text-button" onClick={() => continueIn('Workforce')} type="button">→ Record workforce attendance</button>}
            </div>}

            {/* Equipment */}
            {!detailLoading && detailTab === 'equipment' && canViewEquipment && <div className="report-tab-content">
              {/* Equipment usage log */}
              <div className="attachment-panel-heading"><div><span className="eyebrow">USAGE LOG</span><h4>Equipment used on this report date</h4></div></div>
              {equipmentUsage.length ? <ul className="attachment-list">{equipmentUsage.map((item) => <li key={item.id}>
                <div className="attachment-file-copy">
                  <strong>{item.equipment_name}{item.equipment_identifier ? ` · ${item.equipment_identifier}` : ''}</strong>
                  <span>{item.hours_used} hours{item.notes ? ` · ${item.notes}` : ''}</span>
                </div>
              </li>)}</ul> : <p className="attachment-empty">No equipment use recorded for this report.</p>}
              {canManageEquipment && selectedReport.status === 'draft' && <form className="attachment-upload-form" onSubmit={(e) => void addEquipmentUsage(e)}>
                <label>Equipment name<input maxLength={150} name="equipment_name" required /></label>
                <label>Equipment ID (optional)<input maxLength={100} name="equipment_identifier" /></label>
                <label>Hours used<input min="0" name="hours_used" required step="0.25" type="number" /></label>
                <label>Notes<input maxLength={500} name="notes" /></label>
                <button className="button-primary" disabled={activitySaving} type="submit">Record equipment use</button>
              </form>}

              {/* Equipment custody — open issues for this project */}
              <div className="attachment-panel-heading" style={{ marginTop: '20px' }}><div><span className="eyebrow">CUSTODY REGISTER</span><h4>Open equipment custody — {projectName(selectedReport.project)}</h4></div></div>
              {custodyRecords.length ? <>
                <div className="table-scroll"><table className="project-table expanded">
                  <thead><tr><th>Equipment</th><th>ID</th><th>Issued</th><th>Condition out</th><th>Status</th></tr></thead>
                  <tbody>{custodyRecords.map((c) => <tr key={c.id}>
                    <td>{c.equipment_name}</td>
                    <td>{c.equipment_identifier || '—'}</td>
                    <td>{new Date(c.issued_at).toLocaleDateString()}</td>
                    <td>{c.condition_out || '—'}</td>
                    <td><span className={`status-badge ${c.returned_at ? 'completed' : 'in_progress'}`}>{c.returned_at ? 'Returned' : 'Issued — open'}</span></td>
                  </tr>)}
                  </tbody>
                </table></div>
                {custodyRecords.some((c) => !c.returned_at) && <p className="project-meta" style={{ marginTop: '8px' }}>
                  Items marked "Issued — open" have not been returned. Use the Equipment Custody section in the project to process returns.
                </p>}
              </> : <p className="attachment-empty">No equipment custody records for this project.</p>}
            </div>}

            {/* Attachments */}
            {!detailLoading && detailTab === 'attachments' && <div className="report-tab-content">
              {attachments.length ? <ul className="attachment-list">{attachments.map((att) => <li key={att.id}>
                <div className="attachment-file-copy">
                  <strong>{att.file_name}</strong>
                  <span>{att.kind === 'photo' ? 'Photograph' : 'Document'} · {formatFileSize(att.file_size)}{att.description ? ` · ${att.description}` : ''}</span>
                </div>
                <div className="row-actions">
                  <button className="text-button" disabled={attachmentActionId === att.id} onClick={() => void downloadAttachment(att)} type="button">{attachmentActionId === att.id ? 'Working…' : 'Download'}</button>
                  {canSubmit && selectedReport.status === 'draft' && <button className="text-button danger-text" disabled={attachmentActionId === att.id} onClick={() => void deleteAttachment(att)} type="button">Remove</button>}
                </div>
              </li>)}</ul> : <p className="attachment-empty">No evidence attached.</p>}
              {canSubmit && selectedReport.status === 'draft' ? <form className="attachment-upload-form" onSubmit={(e) => void uploadAttachment(e)}>
                <label>Type<select name="kind" onChange={(e) => { if (e.target.value === 'photo' || e.target.value === 'document') setAttachmentKind(e.target.value) }} value={attachmentKind}><option value="photo">Photograph</option><option value="document">Document</option></select></label>
                <label>File<input accept={attachmentKind === 'photo' ? 'image/jpeg,image/png,image/webp' : 'application/pdf,image/jpeg,image/png,image/webp'} name="file" required type="file" /></label>
                <label>Description (optional)<input maxLength={500} name="description" /></label>
                <button className="button-primary" disabled={attachmentSaving} type="submit">{attachmentSaving ? 'Uploading…' : 'Upload evidence'}</button>
              </form> : <p className="attachment-readonly">Evidence is read-only after submission.</p>}
            </div>}

            {/* Observations (in-report) */}
            {!detailLoading && detailTab === 'observations' && canViewObservations && <div className="report-tab-content">
              {reportObservations.length ? <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Category</th><th>Severity</th><th>Title</th><th>Status</th><th>Due</th></tr></thead><tbody>
                {reportObservations.map((obs) => <Fragment key={obs.id}>
                  <tr>
                    <td><span className={`status-badge ${obs.category}`}>{CAT_LABEL[obs.category]}</span></td>
                    <td><span className={`status-badge severity-${obs.severity}`}>{SEV_LABEL[obs.severity]}</span></td>
                    <td><strong>{obs.title}</strong>{obs.location ? <div className="project-meta">{obs.location}</div> : null}</td>
                    <td><span className={`status-badge ${obs.status}`}>{OBS_STATUS_LABEL[obs.status]}</span></td>
                    <td>{obs.due_date ?? '—'}</td>
                  </tr>
                  {obs.description && <tr className="site-evidence-row"><td colSpan={5}><p className="observation-description">{obs.description}</p></td></tr>}
                </Fragment>)}
              </tbody></table></div> : <p className="attachment-empty">No observations linked to this report.</p>}
              {canManageObservations && selectedReport.status === 'draft' && <form className="attachment-upload-form" onSubmit={(e) => void addObservation(e)}>
                <label>Category<select name="category" defaultValue="safety"><option value="quality">Quality</option><option value="safety">Safety</option><option value="issue">Site issue</option></select></label>
                <label>Severity<select name="severity" defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
                <label>Title<input maxLength={200} name="title" required /></label>
                <label>Description<textarea name="description" required rows={2} /></label>
                <label>Location (optional)<input maxLength={255} name="location" /></label>
                <label>Due date (optional)<input name="due_date" type="date" /></label>
                <button className="button-primary" disabled={obsSaving} type="submit">{obsSaving ? 'Saving…' : 'Record observation'}</button>
              </form>}
            </div>}

            {/* Consumption (in-report) */}
            {!detailLoading && detailTab === 'consumption' && canViewConsumption && <div className="report-tab-content">
              {reportConsumptions.length ? <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Material</th><th>Quantity</th><th>Notes</th></tr></thead><tbody>
                {reportConsumptions.map((c) => <tr key={c.id}><td>{c.material_identifier ? `${c.material_identifier} · ` : ''}{c.material_name}</td><td>{c.quantity} {c.unit}</td><td>{c.notes || '—'}</td></tr>)}
              </tbody></table></div> : <p className="attachment-empty">No material consumption linked to this report.</p>}
              {canManageConsumption && selectedReport.status === 'draft' && <form className="attachment-upload-form" onSubmit={(e) => void addConsumption(e)}>
                <label>Allocation
                  <select name="allocation" onChange={(e) => setObsAllocationId(e.target.value)} required value={obsAllocationId}>
                    <option value="">Select allocated material</option>
                    {availableAllocations.map((a) => <option key={a.id} value={a.id}>{a.material_code ? `${a.material_code} · ` : ''}{a.material_name} · {a.remaining_quantity} {a.unit_of_measure} remaining</option>)}
                  </select>
                  {availableAllocations.length === 0 && <span className="project-meta">No unconsumed allocations for this project/site.</span>}
                </label>
                <label>Quantity<input min="0.001" name="quantity" required step="0.001" type="number" /></label>
                <label>Notes<textarea name="notes" rows={2} /></label>
                <button className="button-primary" disabled={consSaving || availableAllocations.length === 0} type="submit">{consSaving ? 'Saving…' : 'Record consumption'}</button>
              </form>}
              {canRequestMaterials && selectedReport.status === 'draft' && <button className="text-button" onClick={() => continueIn('Procurement')} type="button">→ Request more materials</button>}
            </div>}
          </div>}
        </> : <EmptyState description={canSubmit ? 'Create a draft report to start tracking site activity.' : 'No reports match the current filters.'} icon="site" title="No site reports" />}
      </section>
    </>}

    {/* ══ MATERIAL CONSUMPTION TAB ════════════════════════════════════════════ */}
    {mainTab === 'consumption' && canViewConsumption && <MaterialConsumptionSection projects={projects} reports={reports} canManage={canManageConsumption} />}

    {/* ══ OBSERVATIONS TAB ════════════════════════════════════════════════════ */}
    {mainTab === 'observations' && canViewObservations && <SiteObservationsSection projects={projects} reports={reports} canManage={canManageObservations} />}
    <DetailModal
      open={Boolean(selectedActivity)}
      eyebrow="WORK ACTIVITY"
      title={selectedActivity?.description ?? ''}
      subtitle={selectedActivity ? `${selectedReport ? (projectName(selectedReport.project)) : 'Site report'} · ${selectedReport?.report_date ?? ''}` : undefined}
      fields={selectedActivity ? [
        { label: 'Work package', value: selectedActivity.work_package ? wpName(selectedActivity.work_package) : 'Not linked' },
        { label: 'Task', value: selectedActivity.task ? taskName(selectedActivity.task) : 'Not linked' },
        { label: 'Completed', value: selectedActivity.work_completed || '—' },
        { label: 'In progress', value: selectedActivity.work_in_progress || '—' },
        { label: 'Quantity', value: selectedActivity.quantity ? `${selectedActivity.quantity} ${selectedActivity.unit}` : '—' },
      ] as DetailField[] : []}
      actions={canSubmit && selectedReport?.status === 'draft' && selectedActivity ? <>
        <button className="button-secondary" onClick={() => editActivity(selectedActivity)} type="button">Edit</button>
        <button className="button-secondary danger-text" onClick={() => void deleteActivity(selectedActivity)} type="button">Delete</button>
      </> : undefined}
      onClose={() => setSelectedActivity(null)}
    />
    <ActivityProgressModal
      evidence={attachments.map((att) => ({
        id: att.id,
        file_name: att.file_name,
        kind: att.kind,
        description: att.description,
        created_at: att.created_at,
      }))}
      onClose={() => setProgressActivity(null)}
      onDownloadEvidence={(item) => {
        const match = attachments.find((a) => a.id === item.id)
        if (match) void downloadAttachment(match)
      }}
      open={Boolean(progressActivity)}
      projectName={selectedReport ? projectName(selectedReport.project) : 'Site report'}
      reportedPercent={progressActivity?.work_completed ? 100 : 50}
      status={selectedReport?.status ?? 'draft'}
      title={progressActivity?.description ?? 'Activity progress'}
      verifiedPercent={selectedReport?.status === 'approved' ? 100 : 0}
    />
  </div>
}

// ─── Material Consumption Section ────────────────────────────────────────────

function MaterialConsumptionSection({ projects, reports, canManage }: {
  projects: ProjectOption[]; reports: SiteReport[]; canManage: boolean
}) {
  const [allocations, setAllocations] = useState<MaterialAllocation[]>([])
  const [consumptions, setConsumptions] = useState<MaterialConsumption[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [projectId, setProjectId] = useState(projects[0]?.id ?? '')
  const [allocationId, setAllocationId] = useState('')
  const [consumptionDate, setConsumptionDate] = useState(todayStr())
  const [reportId, setReportId] = useState('')
  const projectScope = projects.map((p) => p.id).join(',')
  const activeProjectId = projects.some((p) => p.id === projectId) ? projectId : (projects[0]?.id ?? '')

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
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [projectScope])

  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => {
    const controller = new AbortController()
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  const projectLabel = (id: string) => projects.find((p) => p.id === id)?.name ?? 'Project'
  const availableAllocations = allocations.filter((a) => a.project === activeProjectId && Number(a.remaining_quantity) > 0)
  const selectedAllocation = availableAllocations.find((a) => a.id === allocationId)
  const matchingDraftReports = reports.filter((r) => r.project === activeProjectId && r.status === 'draft' && r.report_date === consumptionDate)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      await apiRequest('/api/site/material-consumption/', {
        method: 'POST',
        body: JSON.stringify({ project: values.project, allocation: values.allocation, consumption_date: values.consumption_date, quantity: values.quantity, report: values.report || null, notes: values.notes }),
      })
      setShowForm(false); setAllocationId(''); setReportId('')
      setNotice('Material consumption recorded and stock updated.')
      await reload()
    } catch (cause) { setError(messageFor(cause)) }
    finally { setSaving(false) }
  }

  return <section className="panel projects-directory">
    <div className="panel-heading">
      <div><span className="eyebrow">FIELD MATERIALS</span><h2>Material consumption</h2></div>
      <div className="panel-heading-actions">
        <span className="record-count">{consumptions.length} records</span>
        {canManage && <button className="button-secondary" onClick={() => setShowForm((o) => !o)} type="button">{showForm ? 'Close form' : 'Record consumption'}</button>}
      </div>
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    {showForm && canManage && <form className="api-form" onSubmit={(e) => void submit(e)}>
      <div className="panel-heading"><div><span className="eyebrow">STOCK-ISSUED MATERIAL</span><h3>Record project consumption</h3></div></div>
      <div className="api-form-grid">
        <label>Project<select name="project" onChange={(e) => { setProjectId(e.target.value); setAllocationId(''); setReportId('') }} required value={activeProjectId}><option value="">Select project</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}</select></label>
        <label>Available allocation
          <select name="allocation" onChange={(e) => setAllocationId(e.target.value)} required value={allocationId}>
            <option value="">Select allocated material</option>
            {availableAllocations.map((a) => <option key={a.id} value={a.id}>{a.material_code ? `${a.material_code} · ` : ''}{a.material_name} · {a.remaining_quantity} {a.unit_of_measure} remaining · {a.destination_location_name}</option>)}
          </select>
          {activeProjectId && availableAllocations.length === 0 && <span className="project-meta">No unconsumed allocations are available for this project.</span>}
        </label>
        <label>Consumption date<input name="consumption_date" onChange={(e) => { setConsumptionDate(e.target.value); setReportId('') }} required type="date" value={consumptionDate} /></label>
        <label>Quantity<input max={selectedAllocation?.remaining_quantity} min="0.001" name="quantity" required step="0.001" type="number" />{selectedAllocation && <span className="project-meta">Up to {selectedAllocation.remaining_quantity} {selectedAllocation.unit_of_measure} remaining.</span>}</label>
        <label className="api-form-wide">Draft site report (optional)
          <select name="report" onChange={(e) => setReportId(e.target.value)} value={reportId}>
            <option value="">Do not link a report</option>
            {matchingDraftReports.map((r) => <option key={r.id} value={r.id}>{r.report_type} report · {r.report_date}</option>)}
          </select>
        </label>
        <label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label>
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving || !availableAllocations.length} type="submit">{saving ? 'Saving…' : 'Save consumption'}</button></div>
    </form>}
    {loading ? <p className="api-loading">Loading material consumption…</p> : consumptions.length ? (
      <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Project</th><th>Date</th><th>Material</th><th>Quantity</th><th>Site report</th><th>Notes</th></tr></thead><tbody>
        {consumptions.map((item) => <tr key={item.id}>
          <td>{projectLabel(item.project)}</td>
          <td>{item.consumption_date}</td>
          <td>{item.material_identifier ? `${item.material_identifier} · ` : ''}{item.material_name}</td>
          <td>{item.quantity} {item.unit}</td>
          <td>{item.report ? (reports.find((r) => r.id === item.report)?.report_date ?? 'Linked report') : '—'}</td>
          <td>{item.notes || '—'}</td>
        </tr>)}
      </tbody></table></div>
    ) : <EmptyState description="Project consumption appears here after materials are allocated and recorded from the field." icon="inventory" title="No consumption records" />}
  </section>
}

// ─── Site Observations Section ────────────────────────────────────────────────

const SEVERITY_LABELS: Record<string, string> = { low: 'Low', medium: 'Medium', high: 'High', critical: 'Critical' }
const CATEGORY_LABELS: Record<string, string> = { quality: 'Quality', safety: 'Safety', issue: 'Site issue' }
const OBS_STATUS_LABELS: Record<string, string> = { open: 'Open', in_progress: 'In progress', resolved: 'Resolved' }

function SiteObservationsSection({ projects, reports, canManage }: {
  projects: ProjectOption[]; reports: SiteReport[]; canManage: boolean
}) {
  const [observations, setObservations] = useState<SiteObservation[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [formReportId, setFormReportId] = useState('')
  const projectScope = projects.map((p) => p.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const projectIds = projectScope.split(',').filter(Boolean)
      const pages = await Promise.all(projectIds.map((id) => apiList<SiteObservation>(`/api/site/observations/?project=${encodeURIComponent(id)}&page_size=200`, signal)))
      setObservations(pages.flatMap(unwrapList))
      setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause))
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [projectScope])

  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => {
    const controller = new AbortController()
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  const draftReports = reports.filter((r) => r.status === 'draft')
  const projectLabel = (id: string) => projects.find((p) => p.id === id)?.name ?? 'Project'
  const reportLabel = (id: string) => { const r = reports.find((rep) => rep.id === id); return r ? `${r.report_type} · ${r.report_date}` : 'Linked report' }
  const visible = observations.filter((obs) => (categoryFilter === 'all' || obs.category === categoryFilter) && (statusFilter === 'all' || obs.status === statusFilter))

  async function createObservation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      const saved = await apiRequest<SiteObservation>('/api/site/observations/', {
        method: 'POST',
        body: JSON.stringify({ report: values.report, category: values.category, severity: values.severity, title: values.title, description: values.description, location: values.location || '', due_date: values.due_date || null }),
      })
      setObservations((cur) => [saved, ...cur]); setShowForm(false); setFormReportId('')
      setNotice('Observation recorded.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setSaving(false) }
  }

  async function updateFollowUp(obs: SiteObservation, event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      const updated = await apiRequest<SiteObservation>(`/api/site/observations/${obs.id}/`, {
        method: 'PATCH',
        body: JSON.stringify({ status: values.status, due_date: values.due_date || null, resolution: values.resolution || '' }),
      })
      setObservations((cur) => cur.map((o) => o.id === updated.id ? updated : o))
      setEditingId(''); setNotice('Observation updated.')
    } catch (cause) { setError(messageFor(cause)) }
    finally { setSaving(false) }
  }

  async function deleteObservation(obs: SiteObservation) {
    setError(''); setNotice('')
    try {
      await apiDelete(`/api/site/observations/${obs.id}/`)
      setObservations((cur) => cur.filter((o) => o.id !== obs.id))
      setNotice('Observation removed.')
    } catch (cause) { setError(messageFor(cause)) }
  }

  return <section className="panel projects-directory">
    <div className="panel-heading">
      <div><span className="eyebrow">FIELD OBSERVATIONS</span><h2>Site observations</h2></div>
      <div className="panel-heading-actions">
        <span className="record-count">{observations.length} records</span>
        <label className="filter-control">Category<select aria-label="Filter by category" onChange={(e) => setCategoryFilter(e.target.value)} value={categoryFilter}><option value="all">All categories</option><option value="quality">Quality</option><option value="safety">Safety</option><option value="issue">Site issue</option></select></label>
        <label className="filter-control">Status<select aria-label="Filter by status" onChange={(e) => setStatusFilter(e.target.value)} value={statusFilter}><option value="all">All statuses</option><option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option></select></label>
        {canManage && <button className="button-secondary" onClick={() => { setShowForm((o) => !o); setNotice('') }} type="button">{showForm ? 'Close form' : 'Record observation'}</button>}
      </div>
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    {showForm && canManage && <form className="api-form" onSubmit={(e) => void createObservation(e)}>
      <div className="panel-heading"><div><span className="eyebrow">NEW OBSERVATION</span><h3>Record a site observation</h3></div></div>
      <div className="api-form-grid">
        <label>Draft report
          <select name="report" onChange={(e) => setFormReportId(e.target.value)} required value={formReportId}>
            <option value="">Select a draft report</option>
            {draftReports.map((r) => <option key={r.id} value={r.id}>{projectLabel(r.project)} · {r.report_type} · {r.report_date}</option>)}
          </select>
          {draftReports.length === 0 && <span className="project-meta">Observations require an open draft report.</span>}
        </label>
        <label>Category<select name="category" required defaultValue="safety"><option value="quality">Quality</option><option value="safety">Safety</option><option value="issue">Site issue</option></select></label>
        <label>Severity<select name="severity" required defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
        <label>Due date (optional)<input name="due_date" type="date" /></label>
        <label className="api-form-wide">Title<input maxLength={200} name="title" required placeholder="Brief description of the observation" /></label>
        <label className="api-form-wide">Description<textarea name="description" required rows={3} placeholder="What was observed? What is the concern?" /></label>
        <label className="api-form-wide">Location (optional)<input maxLength={255} name="location" placeholder="e.g. Grid B2, north wall" /></label>
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); setFormReportId('') }} type="button">Cancel</button><button className="button-primary" disabled={saving || draftReports.length === 0} type="submit">{saving ? 'Saving…' : 'Save observation'}</button></div>
    </form>}
    {loading ? <p className="api-loading">Loading observations…</p> : visible.length ? (
      <div className="table-scroll"><table className="project-table expanded">
        <thead><tr><th>Category</th><th>Severity</th><th>Title</th><th>Report</th><th>Status</th><th>Due</th><th>Actions</th></tr></thead>
        <tbody>{visible.map((obs) => {
          const linkedReport = reports.find((r) => r.id === obs.report)
          const isDraft = linkedReport?.status === 'draft'
          const isEditing = editingId === obs.id
          return <Fragment key={obs.id}>
            <tr>
              <td><span className={`status-badge ${obs.category}`}>{CATEGORY_LABELS[obs.category]}</span></td>
              <td><span className={`status-badge severity-${obs.severity}`}>{SEVERITY_LABELS[obs.severity]}</span></td>
              <td><strong>{obs.title}</strong>{obs.location ? <span className="project-meta">{obs.location}</span> : null}</td>
              <td>{reportLabel(obs.report)}</td>
              <td><span className={`status-badge ${obs.status}`}>{OBS_STATUS_LABELS[obs.status]}</span></td>
              <td>{obs.due_date ?? '—'}</td>
              <td><div className="row-actions">
                {canManage && <button className="text-button" onClick={() => setEditingId(isEditing ? '' : obs.id)} type="button">{isEditing ? 'Close' : 'Follow up'}</button>}
                {canManage && isDraft && <button className="text-button danger-text" onClick={() => void deleteObservation(obs)} type="button">Remove</button>}
              </div></td>
            </tr>
            {obs.description && <tr className="site-evidence-row"><td colSpan={7}><p className="observation-description">{obs.description}{obs.resolution ? <><br /><strong>Resolution: </strong>{obs.resolution}</> : null}</p></td></tr>}
            {isEditing && canManage && <tr className="site-evidence-row"><td colSpan={7}>
              <form className="api-form observation-followup-form" onSubmit={(e) => void updateFollowUp(obs, e)}>
                <div className="api-form-grid">
                  <label>Status<select defaultValue={obs.status} name="status"><option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option></select></label>
                  <label>Due date<input defaultValue={obs.due_date ?? ''} name="due_date" type="date" /></label>
                  <label className="api-form-wide">Resolution note<textarea defaultValue={obs.resolution} name="resolution" rows={2} /></label>
                </div>
                <div className="api-form-actions"><button className="button-secondary" onClick={() => setEditingId('')} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save follow-up'}</button></div>
              </form>
            </td></tr>}
          </Fragment>
        })}</tbody>
      </table></div>
    ) : <EmptyState description={canManage ? 'Record quality, safety, or site issue observations against a draft report.' : 'No observations have been recorded in your assigned scope.'} icon="issues" title="No observations" />}
  </section>
}
