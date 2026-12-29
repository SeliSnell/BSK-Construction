import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Issue = { id: string; project: string; title: string; description: string; category: string; priority: string; severity: string; status: string; due_date: string | null; resolution_note: string; is_escalated: boolean; escalation_note: string }
type Risk = { id: string; project: string; title: string; description: string; category: string; likelihood: number; impact: number; risk_score: number; risk_level: string; status: string; mitigation_plan: string; due_date: string | null; resolution_note: string; is_escalated: boolean; escalation_note: string }
type Inspection = { id: string; project: string; inspection_type: string; title: string; inspection_date: string; location: string; scope: string; findings: string; outcome: string; work_package: string | null; task: string | null }
type Observation = { id: string; report: string; category: string; title: string; severity: string; project: string }
type CorrectiveAction = { id: string; project: string; title: string; description: string; issue: string | null; quality_inspection: string | null; site_observation: string | null; assigned_to: number | null; due_date: string | null; status: string; resolution_note: string }
type Tab = 'issues' | 'risks' | 'inspections' | 'actions'

const ISSUE_STATUSES = ['open', 'in_progress', 'resolved', 'closed']
const RISK_STATUSES = ['identified', 'monitoring', 'occurred', 'closed']
const ACTION_STATUSES = ['open', 'in_progress', 'resolved']

function today() { return new Date().toISOString().slice(0, 10) }
function messageFor(error: unknown, fallback: string) { return error instanceof ApiError ? error.message : fallback }
function label(value: string) { return value.replaceAll('_', ' ') }

export function GovernancePage({ projects, permissions, activeProjectId }: { projects: Project[]; permissions: Set<string>; activeProjectId?: string }) {
  const canViewIssues = permissions.has('issues-view') || permissions.has('issues-manage')
  const canManageIssues = permissions.has('issues-manage')
  const canViewQuality = permissions.has('quality-view') || permissions.has('quality-manage')
  const canManageQuality = permissions.has('quality-manage')
  const availableTabs = useMemo(() => [
    ...(canViewIssues ? [['issues', 'Issues'], ['risks', 'Risks']] as const : []),
    ...(canViewQuality ? [['inspections', 'Inspections'], ['actions', 'Corrective actions']] as const : []),
  ], [canViewIssues, canViewQuality])
  const [tab, setTab] = useState<Tab>(availableTabs[0]?.[0] ?? 'issues')
  const [issues, setIssues] = useState<Issue[]>([])
  const [risks, setRisks] = useState<Risk[]>([])
  const [inspections, setInspections] = useState<Inspection[]>([])
  const [actions, setActions] = useState<CorrectiveAction[]>([])
  const [observations, setObservations] = useState<Observation[]>([])
  const [showForm, setShowForm] = useState(false)
  const [formProjectId, setFormProjectId] = useState(activeProjectId ?? '')
  const [sourceType, setSourceType] = useState<'issue' | 'inspection' | 'observation'>('issue')
  const [issueEdits, setIssueEdits] = useState<Record<string, { status: string; resolution_note: string }>>({})
  const [riskEdits, setRiskEdits] = useState<Record<string, { status: string; resolution_note: string }>>({})
  const [actionEdits, setActionEdits] = useState<Record<string, { status: string; resolution_note: string }>>({})
  const [projectFilter, setProjectFilter] = useState(activeProjectId ?? 'all')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const [issueResult, riskResult, inspectionResult, actionResult, observationResults] = await Promise.all([
        canViewIssues ? apiList<Issue>('/api/issues/issues/?page_size=100', signal) : Promise.resolve([] as Issue[]),
        canViewIssues ? apiList<Risk>('/api/issues/risks/?page_size=100', signal) : Promise.resolve([] as Risk[]),
        canViewQuality ? apiList<Inspection>('/api/quality/inspections/?page_size=100', signal) : Promise.resolve([] as Inspection[]),
        canViewQuality ? apiList<CorrectiveAction>('/api/quality/corrective-actions/?page_size=100', signal) : Promise.resolve([] as CorrectiveAction[]),
        canViewQuality && canManageQuality ? Promise.all(projects.map(async (project) => ({
          projectId: project.id,
          records: unwrapList(await apiList<Omit<Observation, 'project'>>(`/api/site/observations/?project=${encodeURIComponent(project.id)}&page_size=100`, signal).catch(() => [])),
        }))) : Promise.resolve([] as { projectId: string; records: Omit<Observation, 'project'>[] }[]),
      ])
      setIssues(unwrapList(issueResult)); setRisks(unwrapList(riskResult))
      setInspections(unwrapList(inspectionResult)); setActions(unwrapList(actionResult))
      setObservations(observationResults.flatMap(({ projectId, records }) => records.map((record) => ({ ...record, project: projectId })))); setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(messageFor(cause, 'Governance records could not be loaded.'))
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [canManageQuality, canViewIssues, canViewQuality, projects])

  useEffect(() => { if (availableTabs.length && !availableTabs.some(([id]) => id === tab)) setTab(availableTabs[0][0]) }, [availableTabs, tab])
  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) {
      setProjectFilter(activeProjectId)
      setFormProjectId(activeProjectId)
    }
  }, [activeProjectId, projects])
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = event.currentTarget
    const values: Record<string, string> = Object.fromEntries([...new FormData(form).entries()].map(([key, value]) => [key, String(value)]))
    const payload: Record<string, unknown> = { ...values }
    if (tab === 'issues' || tab === 'risks') payload.due_date = values.due_date || null
    if (tab === 'inspections') { payload.work_package = values.work_package || null; payload.task = values.task || null }
    if (tab === 'actions') {
      payload.issue = sourceType === 'issue' ? values.source_id : null
      payload.quality_inspection = sourceType === 'inspection' ? values.source_id : null
      payload.site_observation = sourceType === 'observation' ? values.source_id : null
      payload.due_date = values.due_date || null
    }
    delete payload.source_id
    const endpoint = tab === 'issues' ? '/api/issues/issues/' : tab === 'risks' ? '/api/issues/risks/' : tab === 'inspections' ? '/api/quality/inspections/' : '/api/quality/corrective-actions/'
    try {
      await apiRequest(endpoint, { method: 'POST', body: JSON.stringify(payload) })
      form.reset(); setShowForm(false); setFormProjectId(''); setNotice('Governance record saved.'); await reload()
    } catch (cause) { setError(messageFor(cause, 'Governance record could not be saved.')) }
    finally { setSaving(false) }
  }

  async function updateRecord(kind: 'issue' | 'risk' | 'action', record: Issue | Risk | CorrectiveAction) {
    const edits = kind === 'issue' ? issueEdits[record.id] : kind === 'risk' ? riskEdits[record.id] : actionEdits[record.id]
    if (!edits) return
    setSaving(true); setError(''); setNotice('')
    const path = kind === 'issue' ? `/api/issues/issues/${record.id}/` : kind === 'risk' ? `/api/issues/risks/${record.id}/` : `/api/quality/corrective-actions/${record.id}/`
    try {
      await apiRequest(path, { method: 'PATCH', body: JSON.stringify(edits) })
      setNotice('Status updated.'); await reload()
    } catch (cause) { setError(messageFor(cause, 'Status could not be updated.')) }
    finally { setSaving(false) }
  }

  async function escalate(kind: 'issues' | 'risks', record: Issue | Risk) {
    const reason = window.prompt('Add a short reason for escalating this record.')
    if (!reason?.trim()) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest(`/api/issues/${kind}/${record.id}/escalate/`, { method: 'POST', body: JSON.stringify({ reason }) })
      setNotice(`${kind === 'issues' ? 'Issue' : 'Risk'} escalated.`); await reload()
    } catch (cause) { setError(messageFor(cause, 'Record could not be escalated.')) }
    finally { setSaving(false) }
  }

  const projectName = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const visibleIssues = issues.filter((row) => projectFilter === 'all' || row.project === projectFilter)
  const visibleRisks = risks.filter((row) => projectFilter === 'all' || row.project === projectFilter)
  const visibleInspections = inspections.filter((row) => projectFilter === 'all' || row.project === projectFilter)
  const visibleActions = actions.filter((row) => projectFilter === 'all' || row.project === projectFilter)
  const canCreate = tab === 'issues' || tab === 'risks' ? canManageIssues : canManageQuality
  const createLabel = tab === 'issues' ? 'Record issue' : tab === 'risks' ? 'Record risk' : tab === 'inspections' ? 'Record inspection' : 'Create corrective action'

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">GOVERNANCE</span><h1>Issues &amp; risks</h1><p>Manage project issues, risk exposure, inspections, and follow-up actions.</p></div>{canCreate && <button className="button-primary" onClick={() => setShowForm((value) => !value)} type="button">{showForm ? 'Close form' : createLabel}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs governance-tabs" role="tablist" aria-label="Governance sections">{availableTabs.map(([id, title]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false); setError(''); setNotice('') }} role="tab" type="button">{title}</button>)}</div>
    <section className="panel governance-toolbar"><label className="filter-control">Project<select aria-label="Filter governance records by project" onChange={(event) => setProjectFilter(event.target.value)} value={projectFilter}><option value="all">All assigned projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label></section>

    {showForm && canCreate && <form className="panel api-form" onSubmit={(event) => void submit(event)}><div className="api-form-grid">
      <label>Project<select name="project" onChange={(event) => setFormProjectId(event.target.value)} required value={formProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
      {tab === 'issues' && <><label>Issue title<input maxLength={200} name="title" required /></label><label>Category<select name="category"><option value="safety">Safety</option><option value="quality">Quality</option><option value="schedule">Schedule</option><option value="cost">Cost</option><option value="procurement">Procurement</option><option value="environmental">Environmental</option><option value="stakeholder">Stakeholder</option><option value="technical">Technical</option><option value="other">Other</option></select></label><label>Priority<select defaultValue="medium" name="priority"><option value="low">low</option><option value="medium">medium</option><option value="high">high</option><option value="critical">critical</option></select></label><label>Severity<select defaultValue="medium" name="severity"><option value="low">low</option><option value="medium">medium</option><option value="high">high</option><option value="critical">critical</option></select></label><label>Due date<input name="due_date" type="date" /></label><label className="api-form-wide">Description<textarea name="description" required rows={3} /></label></>}
      {tab === 'risks' && <><label>Risk title<input maxLength={200} name="title" required /></label><label>Category<select name="category"><option value="schedule">Schedule</option><option value="cost">Cost</option><option value="safety">Safety</option><option value="quality">Quality</option><option value="procurement">Procurement</option><option value="environmental">Environmental</option><option value="external">External</option><option value="technical">Technical</option><option value="other">Other</option></select></label><label>Likelihood (1–5)<input max="5" min="1" name="likelihood" required type="number" defaultValue="3" /></label><label>Impact (1–5)<input max="5" min="1" name="impact" required type="number" defaultValue="3" /></label><label>Due date<input name="due_date" type="date" /></label><label className="api-form-wide">Description<textarea name="description" required rows={3} /></label><label className="api-form-wide">Mitigation plan<textarea name="mitigation_plan" rows={2} /></label></>}
      {tab === 'inspections' && <><label>Type<select name="inspection_type"><option value="quality">Quality</option><option value="safety">Safety</option></select></label><label>Title<input maxLength={200} name="title" required /></label><label>Inspection date<input name="inspection_date" required type="date" defaultValue={today()} /></label><label>Location<input maxLength={255} name="location" /></label><label>Outcome<select name="outcome"><option value="pass">Pass</option><option value="fail">Fail</option><option value="follow_up">Requires follow-up</option></select></label><label className="api-form-wide">Scope<textarea name="scope" rows={2} /></label><label className="api-form-wide">Findings<textarea name="findings" required rows={3} /></label></>}
      {tab === 'actions' && <><label>Source type<select onChange={(event) => setSourceType(event.target.value as typeof sourceType)} value={sourceType}><option value="issue">Issue</option><option value="inspection">Inspection</option><option value="observation">Site observation</option></select></label><label>Source record<select name="source_id" required defaultValue=""><option value="">Select source record</option>{sourceType === 'issue' && issues.filter((item) => item.project === formProjectId).map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.title}</option>)}{sourceType === 'inspection' && inspections.filter((item) => item.project === formProjectId).map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.title}</option>)}{sourceType === 'observation' && observations.filter((item) => item.project === formProjectId).map((item) => <option key={item.id} value={item.id}>{item.title || item.category} · {item.severity}</option>)}</select></label><label>Action title<input maxLength={200} name="title" required /></label><label>Due date<input name="due_date" type="date" /></label><label className="api-form-wide">Description<textarea name="description" required rows={3} /></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving || !projects.length} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div></form>}

    {tab === 'issues' && <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">ISSUE REGISTER</span><h2>Project issues</h2></div><span className="record-count">{visibleIssues.length} records</span></div>{loading ? <p className="api-loading">Loading issues…</p> : visibleIssues.length ? <div className="governance-record-list">{visibleIssues.map((item) => <article className="governance-record" key={item.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectName(item.project)} · {label(item.category)}</span><h3>{item.title}</h3></div><span className={`status-badge ${item.status}`}>{label(item.status)}</span></div><p>{item.description}</p><div className="governance-meta"><span>{label(item.priority)} priority</span><span>{label(item.severity)} severity</span><span>Due {item.due_date || 'not set'}</span>{item.is_escalated && <strong>Escalated: {item.escalation_note}</strong>}</div>{canManageIssues && <div className="governance-record-actions"><label>Status<select aria-label={`Status for ${item.title}`} onChange={(event) => setIssueEdits((current) => ({ ...current, [item.id]: { status: event.target.value, resolution_note: current[item.id]?.resolution_note ?? item.resolution_note } }))} value={issueEdits[item.id]?.status ?? item.status}>{ISSUE_STATUSES.map((status) => <option key={status} value={status}>{label(status)}</option>)}</select></label>{['resolved', 'closed'].includes(issueEdits[item.id]?.status ?? item.status) && <input aria-label={`Resolution note for ${item.title}`} onChange={(event) => setIssueEdits((current) => ({ ...current, [item.id]: { status: current[item.id]?.status ?? item.status, resolution_note: event.target.value } }))} placeholder="Resolution note" value={issueEdits[item.id]?.resolution_note ?? item.resolution_note} />}<button className="text-button" disabled={saving || !issueEdits[item.id]} onClick={() => void updateRecord('issue', item)} type="button">Save status</button>{!item.is_escalated && !['resolved', 'closed'].includes(item.status) && <button className="text-button" disabled={saving} onClick={() => void escalate('issues', item)} type="button">Escalate</button>}</div>}</article>)}</div> : <EmptyState description="Record an issue to start the live project register." icon="issues" title="No issues in this scope" />}</section>}

    {tab === 'risks' && <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">RISK REGISTER</span><h2>Project risks</h2></div><span className="record-count">{visibleRisks.length} records</span></div>{loading ? <p className="api-loading">Loading risks…</p> : visibleRisks.length ? <div className="governance-record-list">{visibleRisks.map((item) => <article className="governance-record" key={item.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectName(item.project)} · {label(item.category)}</span><h3>{item.title}</h3></div><span className={`status-badge ${item.risk_level}`}>{label(item.risk_level)} · {item.risk_score}/25</span></div><p>{item.description}</p><div className="governance-meta"><span>Likelihood {item.likelihood}/5</span><span>Impact {item.impact}/5</span><span>Due {item.due_date || 'not set'}</span><span>{item.mitigation_plan || 'No mitigation plan recorded'}</span>{item.is_escalated && <strong>Escalated: {item.escalation_note}</strong>}</div>{canManageIssues && <div className="governance-record-actions"><label>Status<select aria-label={`Status for ${item.title}`} onChange={(event) => setRiskEdits((current) => ({ ...current, [item.id]: { status: event.target.value, resolution_note: current[item.id]?.resolution_note ?? item.resolution_note } }))} value={riskEdits[item.id]?.status ?? item.status}>{RISK_STATUSES.map((status) => <option key={status} value={status}>{label(status)}</option>)}</select></label>{(riskEdits[item.id]?.status ?? item.status) === 'closed' && <input aria-label={`Resolution note for ${item.title}`} onChange={(event) => setRiskEdits((current) => ({ ...current, [item.id]: { status: current[item.id]?.status ?? item.status, resolution_note: event.target.value } }))} placeholder="Resolution note" value={riskEdits[item.id]?.resolution_note ?? item.resolution_note} />}<button className="text-button" disabled={saving || !riskEdits[item.id]} onClick={() => void updateRecord('risk', item)} type="button">Save status</button>{!item.is_escalated && item.status !== 'closed' && <button className="text-button" disabled={saving} onClick={() => void escalate('risks', item)} type="button">Escalate</button>}</div>}</article>)}</div> : <EmptyState description="Record a risk to track likelihood, impact, and mitigation." icon="issues" title="No risks in this scope" />}</section>}

    {tab === 'inspections' && <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">QUALITY &amp; SAFETY</span><h2>Inspections</h2></div><span className="record-count">{visibleInspections.length} records</span></div>{loading ? <p className="api-loading">Loading inspections…</p> : visibleInspections.length ? <div className="governance-record-list">{visibleInspections.map((item) => <article className="governance-record" key={item.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectName(item.project)} · {label(item.inspection_type)} · {item.inspection_date}</span><h3>{item.title}</h3></div><span className={`status-badge ${item.outcome}`}>{label(item.outcome)}</span></div><p>{item.findings}</p><div className="governance-meta"><span>{item.location || 'Location not specified'}</span><span>{item.scope || 'Scope not specified'}</span></div></article>)}</div> : <EmptyState description="Record a quality or safety inspection to begin the inspection register." icon="issues" title="No inspections in this scope" />}</section>}

    {tab === 'actions' && <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">FOLLOW-UP</span><h2>Corrective actions</h2></div><span className="record-count">{visibleActions.length} records</span></div>{loading ? <p className="api-loading">Loading corrective actions…</p> : visibleActions.length ? <div className="governance-record-list">{visibleActions.map((item) => { const source = item.issue ? issues.find((row) => row.id === item.issue)?.title : item.quality_inspection ? inspections.find((row) => row.id === item.quality_inspection)?.title : observations.find((row) => row.id === item.site_observation)?.title; return <article className="governance-record" key={item.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectName(item.project)} · {source ?? 'Linked source'}</span><h3>{item.title}</h3></div><span className={`status-badge ${item.status}`}>{label(item.status)}</span></div><p>{item.description}</p><div className="governance-meta"><span>Due {item.due_date || 'not set'}</span>{item.resolution_note && <span>Resolution: {item.resolution_note}</span>}</div>{canManageQuality && <div className="governance-record-actions"><label>Status<select aria-label={`Status for ${item.title}`} onChange={(event) => setActionEdits((current) => ({ ...current, [item.id]: { status: event.target.value, resolution_note: current[item.id]?.resolution_note ?? item.resolution_note } }))} value={actionEdits[item.id]?.status ?? item.status}>{ACTION_STATUSES.map((status) => <option key={status} value={status}>{label(status)}</option>)}</select></label>{(actionEdits[item.id]?.status ?? item.status) === 'resolved' && <input aria-label={`Resolution note for ${item.title}`} onChange={(event) => setActionEdits((current) => ({ ...current, [item.id]: { status: current[item.id]?.status ?? item.status, resolution_note: event.target.value } }))} placeholder="Resolution note" value={actionEdits[item.id]?.resolution_note ?? item.resolution_note} />}<button className="text-button" disabled={saving || !actionEdits[item.id]} onClick={() => void updateRecord('action', item)} type="button">Save status</button></div>}</article>})}</div> : <EmptyState description="Create an action from an issue, inspection, or site observation to track follow-up." icon="issues" title="No corrective actions" />}</section>}
  </div>
}
