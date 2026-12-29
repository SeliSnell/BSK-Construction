import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { markCodeManual, suggestCodeFromName, todayLocalIso } from '../formHelpers'
import { DetailModal, type DetailField } from './DetailModal'
import { EmptyState } from './Feedback'
import { Icon } from './Icon'

type Project = { id: string; code: string; name: string }
type Package = {
  id: string; project: string; name: string; code: string; description: string
  sequence: number; status: string; start_date: string | null
  planned_completion_date: string | null; approved_budget: string
}
type Task = {
  id: string; project: string; work_package: string; name: string; code: string
  description: string; sequence: number; assigned_to: number | null; assigned_to_name?: string | null
  status: string; priority: string; progress_percent: number; progress_note?: string; start_date: string | null
  planned_completion_date: string | null
}
type Milestone = {
  id: string; project: string; work_package: string | null; name: string; code: string
  description: string; status: string; target_date: string; achieved_date: string | null
}
type AssigneeOption = { id: number; username: string; full_name: string }
type MilestoneDisclosure = {
  id: string
  milestone: string
  status: 'draft' | 'published' | 'withdrawn'
  has_approved_evidence: boolean
  can_approve: boolean
  can_withdraw: boolean
  is_current: boolean
}
type Dependency = { id: string; predecessor: string; successor: string; dependency_type: string; lag_days: number }
type Schedule = {
  work_packages: { id: string; name: string; code: string; status: string; sequence: number; start_date: string | null; planned_completion_date: string | null; weight: string | null }[]
  tasks: { id: string; work_package_id: string; name: string; code: string; status: string; priority: string; sequence: number; start_date: string | null; planned_completion_date: string | null; progress_percent: number; progress_note?: string; planned_quantity: string | null; planned_unit: string }[]
  milestones: { id: string; name: string; code: string; target_date: string; achieved_date: string | null; status: string }[]
  dependencies: { id: string; predecessor_id: string; successor_id: string; dependency_type: string; lag_days: number }[]
  schedule_condition: 'on_track' | 'at_risk' | 'delayed' | null
}
type Tab = 'schedule' | 'packages' | 'tasks' | 'dependencies' | 'milestones'

export function PlanningPage({ projects, canManage, activeProjectId }: { projects: Project[]; canManage: boolean; activeProjectId?: string }) {
  const [packages, setPackages] = useState<Package[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [milestones, setMilestones] = useState<Milestone[]>([])
  const [milestoneDisclosures, setMilestoneDisclosures] = useState<MilestoneDisclosure[]>([])
  const [dependencies, setDependencies] = useState<Dependency[]>([])
  const [schedule, setSchedule] = useState<Schedule | null>(null)
  const [selectedProjectId, setSelectedProjectId] = useState(activeProjectId ?? '')
  const [formProjectId, setFormProjectId] = useState('')
  const [assignees, setAssignees] = useState<AssigneeOption[]>([])
  const [assignedTo, setAssignedTo] = useState('')
  const [tab, setTab] = useState<Tab>('schedule')
  const [showForm, setShowForm] = useState(false)
  const [editingPackage, setEditingPackage] = useState<Package | null>(null)
  const [editingTask, setEditingTask] = useState<Task | null>(null)
  const [editingMilestone, setEditingMilestone] = useState<Milestone | null>(null)
  const [detailItem, setDetailItem] = useState<
    | { kind: 'package'; record: Package }
    | { kind: 'task'; record: Task }
    | { kind: 'milestone'; record: Milestone }
    | { kind: 'dependency'; record: Dependency }
    | null
  >(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const projectScope = projects.map((item) => item.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const projectIds = projectScope.split(',').filter(Boolean)
      const rows = await Promise.all(projectIds.map(async (projectId) => {
        const query = `?project=${encodeURIComponent(projectId)}&page_size=200`
        const [packageRows, taskRows, milestoneRows, dependencyRows, disclosureRows] = await Promise.all([
          apiList<Package>(`/api/projects/work-packages/${query}`, signal),
          apiList<Task>(`/api/projects/tasks/${query}`, signal),
          apiList<Milestone>(`/api/projects/milestones/${query}`, signal),
          apiList<Dependency>(`/api/projects/task-dependencies/${query}`, signal),
          apiList<MilestoneDisclosure>(`/api/investor-relations/management/milestone-disclosures/${query}`, signal),
        ])
        return {
          packages: unwrapList(packageRows),
          tasks: unwrapList(taskRows),
          milestones: unwrapList(milestoneRows),
          dependencies: unwrapList(dependencyRows),
          disclosures: unwrapList(disclosureRows),
        }
      }))
      setPackages(rows.flatMap((item) => item.packages))
      setTasks(rows.flatMap((item) => item.tasks))
      setMilestones(rows.flatMap((item) => item.milestones))
      setDependencies(rows.flatMap((item) => item.dependencies))
      setMilestoneDisclosures(rows.flatMap((item) => item.disclosures))
      setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(cause instanceof ApiError ? cause.message : 'Planning records could not be loaded.')
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [projectScope])

  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) setSelectedProjectId(activeProjectId)
    else if (!selectedProjectId && projects.length) setSelectedProjectId(projects[0].id)
  }, [projects, selectedProjectId, activeProjectId])

  useEffect(() => {
    const controller = new AbortController()
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  useEffect(() => {
    if (!selectedProjectId) return
    const controller = new AbortController()
    apiRequest<Schedule>(`/api/projects/${selectedProjectId}/schedule/`, { signal: controller.signal })
      .then(setSchedule)
      .catch((cause) => {
        if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(cause instanceof ApiError ? cause.message : 'Schedule could not be loaded.')
      })
    return () => controller.abort()
  }, [selectedProjectId])

  useEffect(() => {
    if (!canManage || !formProjectId) { setAssignees([]); return }
    const controller = new AbortController()
    apiRequest<AssigneeOption[]>(
      `/api/projects/tasks/assignee-options/?project=${encodeURIComponent(formProjectId)}`,
      { signal: controller.signal },
    )
      .then(setAssignees)
      .catch((cause) => {
        if (!(cause instanceof DOMException && cause.name === 'AbortError')) setAssignees([])
      })
    return () => controller.abort()
  }, [canManage, formProjectId])

  function closeForm() {
    setShowForm(false)
    setEditingPackage(null)
    setEditingTask(null)
    setEditingMilestone(null)
    setFormProjectId('')
    setAssignedTo('')
  }

  function openNewForm() {
    setEditingPackage(null)
    setEditingTask(null)
    setEditingMilestone(null)
    setFormProjectId(projects.length === 1 ? projects[0].id : selectedProjectId)
    setAssignedTo('')
    setShowForm(true)
    setError(''); setNotice('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true); setError(''); setNotice('')
    const values: Record<string, unknown> = Object.fromEntries(new FormData(event.currentTarget).entries())
    if (tab === 'packages' || tab === 'tasks') {
      if (!values.start_date) values.start_date = null
      if (!values.planned_completion_date) values.planned_completion_date = null
    }
    if (tab === 'tasks') {
      values.assigned_to = values.assigned_to ? Number(values.assigned_to) : null
    }
    if (tab === 'milestones') {
      if (!values.work_package) values.work_package = null
      if (!values.achieved_date) values.achieved_date = null
    }
    const editingId = tab === 'packages' ? editingPackage?.id
      : tab === 'tasks' ? editingTask?.id
      : tab === 'milestones' ? editingMilestone?.id
      : undefined
    const path = tab === 'packages' ? 'work-packages'
      : tab === 'tasks' ? 'tasks'
      : tab === 'dependencies' ? 'task-dependencies'
      : 'milestones'
    try {
      await apiRequest(
        editingId ? `/api/projects/${path}/${editingId}/` : `/api/projects/${path}/`,
        { method: editingId ? 'PATCH' : 'POST', body: JSON.stringify(values) },
      )
      closeForm()
      setNotice(editingId ? 'Planning record updated.' : 'Planning record saved.')
      await reload()
      if (selectedProjectId) {
        setSchedule(await apiRequest<Schedule>(`/api/projects/${selectedProjectId}/schedule/`))
      }
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Planning record could not be saved.') }
    finally { setSaving(false) }
  }

  async function deleteRecord(path: 'work-packages' | 'tasks' | 'task-dependencies' | 'milestones', id: string, label: string) {
    if (!window.confirm(`Delete "${label}"? This cannot be undone.`)) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`/api/projects/${path}/${id}/`)
      setNotice('Planning record deleted.')
      await reload()
      if (selectedProjectId) {
        setSchedule(await apiRequest<Schedule>(`/api/projects/${selectedProjectId}/schedule/`))
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Planning record could not be deleted.')
    } finally { setSaving(false) }
  }

  async function requestMilestoneDisclosure(milestone: Milestone) {
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest('/api/investor-relations/management/milestone-disclosures/', {
        method: 'POST',
        body: JSON.stringify({ milestone: milestone.id }),
      })
      setNotice('Milestone sent for independent investor-disclosure approval.')
      await reload()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Milestone approval could not be requested.')
    } finally { setSaving(false) }
  }

  async function approveMilestoneDisclosure(disclosure: MilestoneDisclosure) {
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest(`/api/investor-relations/management/milestone-disclosures/${disclosure.id}/approve/`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
      setNotice('Milestone approved for investor disclosure.')
      await reload()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Milestone approval could not be completed.')
    } finally { setSaving(false) }
  }

  async function withdrawMilestoneDisclosure(disclosure: MilestoneDisclosure) {
    const reason = window.prompt('Why is this milestone being withdrawn from investor disclosure?')
    if (!reason?.trim()) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest(`/api/investor-relations/management/milestone-disclosures/${disclosure.id}/withdraw/`, {
        method: 'POST',
        body: JSON.stringify({ reason }),
      })
      setNotice('Milestone withdrawn from investor disclosure.')
      await reload()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Milestone disclosure could not be withdrawn.')
    } finally { setSaving(false) }
  }

  const projectName = (id: string) => projects.find((item) => item.id === id)?.name ?? 'Project'
  const taskName = (id: string) => tasks.find((item) => item.id === id)?.name ?? 'Task'
  const projectDependencies = dependencies.filter((item) =>
    tasks.find((task) => task.id === item.predecessor)?.project === selectedProjectId
    && tasks.find((task) => task.id === item.successor)?.project === selectedProjectId
  )
  const selectedRows = tab === 'packages' ? packages.filter((item) => item.project === selectedProjectId).length
    : tab === 'tasks' ? tasks.filter((item) => item.project === selectedProjectId).length
    : tab === 'dependencies' ? projectDependencies.length
    : tab === 'milestones' ? milestones.filter((item) => item.project === selectedProjectId).length
    : (schedule?.tasks.length ?? 0)

  return <div className="workspace-module">
    <div className="page-heading">
      <div><span className="eyebrow">PROJECT DELIVERY</span><h1>Planning &amp; Schedule</h1><p>Work packages, task progress, dependencies, and delivery milestones from the live plan.</p></div>
      {canManage && tab !== 'schedule' && <button className="button-primary" onClick={() => showForm ? closeForm() : openNewForm()} type="button">{showForm ? 'Close form' : tab === 'packages' ? 'Add work package' : tab === 'tasks' ? 'Add task' : tab === 'dependencies' ? 'Add dependency' : 'Add milestone'}</button>}
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Planning sections">
      {([['packages', 'Work packages'], ['tasks', 'Tasks'], ['milestones', 'Milestones'], ['dependencies', 'Dependencies'], ['schedule', 'Schedule']] as const).map(([id, label]) =>
        <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); closeForm() }} role="tab" type="button">{label}</button>
      )}
    </div>

    {showForm && canManage && tab !== 'schedule' && <form className="panel api-form" key={`${tab}-${editingPackage?.id ?? editingTask?.id ?? editingMilestone?.id ?? 'new'}`} onSubmit={submit}>
      <div className="api-form-grid">
        {tab !== 'dependencies' && (
          <label>Project<select name="project" onChange={(event) => setFormProjectId(event.target.value)} required value={formProjectId}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
        )}
        {tab === 'tasks' && (
          <label>Work package<select name="work_package" required defaultValue={editingTask?.work_package ?? ''}><option value="">Select work package</option>{packages.filter((item) => !formProjectId || item.project === formProjectId).map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
        )}
        {tab === 'dependencies' && <>
          <label>Predecessor<select name="predecessor" required defaultValue=""><option value="">Select predecessor</option>{tasks.map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
          <label>Successor<select name="successor" required defaultValue=""><option value="">Select successor</option>{tasks.map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
          <label>Dependency type<select name="dependency_type" defaultValue="finish_to_start"><option value="finish_to_start">Finish to start</option><option value="start_to_start">Start to start</option><option value="finish_to_finish">Finish to finish</option><option value="start_to_finish">Start to finish</option></select></label>
          <label>Lag (days)<input name="lag_days" type="number" defaultValue="0" /></label>
        </>}
        {tab === 'milestones' && <label>Work package (optional)<select name="work_package" defaultValue={editingMilestone?.work_package ?? ''}><option value="">Project milestone</option>{packages.filter((item) => !formProjectId || item.project === formProjectId).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
        {tab !== 'dependencies' && <>
          <label>Name<input defaultValue={tab === 'packages' ? (editingPackage?.name ?? '') : tab === 'tasks' ? (editingTask?.name ?? '') : (editingMilestone?.name ?? '')} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingPackage || editingTask || editingMilestone))} required /></label>
          <label>Code<input defaultValue={tab === 'packages' ? (editingPackage?.code ?? '') : tab === 'tasks' ? (editingTask?.code ?? '') : (editingMilestone?.code ?? '')} name="code" onChange={(e) => markCodeManual(e.currentTarget)} required /></label>
        </>}
        {tab === 'packages' && <>
          <label>Sequence<input defaultValue={editingPackage?.sequence ?? (packages.filter((p) => !formProjectId || p.project === formProjectId).length + 1)} name="sequence" min="1" type="number" /></label>
          <label>Status<select defaultValue={editingPackage?.status ?? 'planned'} name="status"><option value="planned">Planned</option><option value="in_progress">In progress</option><option value="completed">Completed</option><option value="on_hold">On hold</option><option value="cancelled">Cancelled</option></select></label>
          <label>Start date<input defaultValue={editingPackage?.start_date ?? todayLocalIso()} name="start_date" type="date" /></label>
          <label>Target completion<input defaultValue={editingPackage?.planned_completion_date ?? ''} name="planned_completion_date" type="date" /></label>
          <label>Approved budget (GHS)<input defaultValue={editingPackage?.approved_budget ?? '0'} name="approved_budget" min="0" step="0.01" type="number" /></label>
        </>}
        {tab === 'tasks' && <>
          <label>Assigned to<select name="assigned_to" onChange={(event) => setAssignedTo(event.target.value)} value={assignedTo}><option value="">Unassigned</option>{assignees.map((user) => <option key={user.id} value={user.id}>{user.full_name} ({user.username})</option>)}</select></label>
          <label>Status<select defaultValue={editingTask?.status ?? 'not_started'} name="status"><option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="blocked">Blocked</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
          <label>Sequence<input defaultValue={editingTask?.sequence ?? (tasks.filter((t) => !formProjectId || t.project === formProjectId).length + 1)} name="sequence" min="1" type="number" /></label>
          <label>Priority<select defaultValue={editingTask?.priority ?? 'medium'} name="priority"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
          <label>Start date<input defaultValue={editingTask?.start_date ?? todayLocalIso()} name="start_date" type="date" /></label>
          <label>Target completion<input defaultValue={editingTask?.planned_completion_date ?? ''} name="planned_completion_date" type="date" /></label>
          <label>Claimed progress (%)<input defaultValue={editingTask?.progress_percent ?? 0} name="progress_percent" min="0" max="100" type="number" /></label>
          <label className="api-form-wide">Progress note<textarea defaultValue={editingTask?.progress_note ?? ''} name="progress_note" rows={3} placeholder="Explain the latest claimed progress update" /></label>
        </>}
        {tab === 'milestones' && <>
          <label>Status<select defaultValue={editingMilestone?.status ?? 'planned'} name="status"><option value="planned">Planned</option><option value="achieved">Achieved</option><option value="at_risk">At risk</option><option value="delayed">Delayed</option><option value="cancelled">Cancelled</option></select></label>
          <label>Target date<input defaultValue={editingMilestone?.target_date ?? ''} name="target_date" required type="date" /></label>
          <label>Achieved date<input defaultValue={editingMilestone?.achieved_date ?? ''} name="achieved_date" type="date" /></label>
        </>}
        {tab !== 'dependencies' && <label className="api-form-wide">Description<textarea defaultValue={tab === 'packages' ? (editingPackage?.description ?? '') : tab === 'tasks' ? (editingTask?.description ?? '') : (editingMilestone?.description ?? '')} name="description" rows={2} /></label>}
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={closeForm} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div>
    </form>}

    <div className="planning-project-context">
      <label>Project
        <select aria-label="Planning project" value={selectedProjectId} onChange={(event) => {
          const projectId = event.target.value
          setSelectedProjectId(projectId)
          setFormProjectId(projectId)
          setShowForm(false)
          setEditingPackage(null)
          setEditingTask(null)
          setEditingMilestone(null)
        }}>
          {projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}
        </select>
      </label>
      {selectedProjectId && <span className="project-meta">Showing {tab === 'schedule' ? 'schedule' : tab} for {projectName(selectedProjectId)}</span>}
    </div>

    {tab === 'schedule' ? <section className="panel schedule-panel">
      <div className="panel-heading">
        <div><span className="eyebrow">LIVE TIMELINE</span><h2>Project schedule</h2></div>
        <select aria-label="Schedule project" className="schedule-project-select" onChange={(event) => setSelectedProjectId(event.target.value)} value={selectedProjectId}>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select>
      </div>
      {loading ? <p className="api-loading">Loading schedule…</p> : schedule ? <>
        <div className="schedule-summary">
          <article><span>Work packages</span><strong>{schedule.work_packages.length}</strong></article>
          <article><span>Tasks</span><strong>{schedule.tasks.length}</strong></article>
          <article><span>Dependencies</span><strong>{schedule.dependencies.length}</strong></article>
          <article><span>Milestones</span><strong>{schedule.milestones.length}</strong></article>
          {schedule.schedule_condition && <article title="Schedule condition derived from milestone and task dates"><span>Schedule condition</span><strong className={`schedule-condition-${schedule.schedule_condition}`}>{schedule.schedule_condition.replaceAll('_', ' ')}</strong></article>}
        </div>
        <div className="schedule-list">
          {schedule.tasks.map((task) => {
            const dependency = schedule.dependencies.find((item) => item.successor_id === task.id)
            const packageName = schedule.work_packages.find((item) => item.id === task.work_package_id)?.name ?? 'Work package'
            return <article className="schedule-row" key={task.id}>
              <div className="schedule-task"><span className="eyebrow">{packageName}</span><strong>{task.name}</strong><small>{task.code} · {task.status.replaceAll('_', ' ')}</small></div>
              <div className="schedule-progress"><div className="progress-track"><span style={{ width: `${task.progress_percent}%` }} /></div><strong title="Claimed task progress — manually entered, not independently verified">{task.progress_percent}% <small className="metric-label-inline">claimed</small></strong></div>
              <div className="schedule-date"><Icon name="calendar" size={14} /><span>{task.planned_completion_date ? task.planned_completion_date : 'No target date'}</span></div>
              {dependency && <div className="schedule-dependency"><Icon name="chevron-right" size={13} /><span>{schedule.tasks.find((item) => item.id === dependency.predecessor_id)?.name ?? 'Predecessor'} · {dependency.dependency_type.replaceAll('_', ' ')}</span>{dependency.lag_days !== 0 && <small>{dependency.lag_days} day lag</small>}</div>}
            </article>
          })}
          {!schedule.tasks.length && <EmptyState description="Add tasks to this project to build the schedule." icon="planning" title="No scheduled tasks" />}
        </div>
        {schedule.milestones.length > 0 && <div className="schedule-milestones"><span className="eyebrow">MILESTONES</span>{schedule.milestones.map((item) => <article key={item.id}><span className={`status-badge ${item.status}`}><span />{item.status.replaceAll('_', ' ')}</span><strong>{item.name}</strong><small>{item.target_date}</small></article>)}</div>}
      </> : <EmptyState description="Select a project to view its live schedule." icon="planning" title="No schedule selected" />}
    </section> : <section className="panel projects-directory">
      <div className="panel-heading"><div><span className="eyebrow">LIVE PLAN RECORDS</span><h2>{tab === 'packages' ? 'Work packages' : tab === 'tasks' ? 'Tasks' : tab === 'dependencies' ? 'Task dependencies' : 'Milestones'}</h2></div><span className="record-count">{selectedRows} records</span></div>
      {loading ? <p className="api-loading">Loading planning records…</p> : <div className="table-scroll">
        <table className="project-table expanded"><thead>
          {tab === 'packages' ? <tr><th>Project</th><th>Seq</th><th>Package</th><th>Budget</th><th>Status</th><th>Start</th><th>Target completion</th><th>Actions</th></tr>
            : tab === 'tasks' ? <tr><th>Project</th><th>Task</th><th>Work package</th><th>Assigned to</th><th>Priority</th><th title="Unweighted mean of manually entered task percentages — claimed, not independently verified">Progress (claimed)</th><th>Status</th><th>Target</th><th>Actions</th></tr>
            : tab === 'dependencies' ? <tr><th>Predecessor</th><th>Successor</th><th>Relationship</th><th>Lag</th><th>Actions</th></tr>
            : <tr><th>Project</th><th>Milestone</th><th>Target date</th><th>Achieved</th><th>Status</th><th>Investor disclosure</th><th>Actions</th></tr>}
        </thead><tbody>
          {tab === 'packages' && packages.filter((item) => item.project === selectedProjectId).map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.sequence}</td><td><button className="project-link" onClick={() => setDetailItem({ kind: 'package', record: item })} type="button">{item.name}</button><span className="project-meta">{item.code}</span></td><td>GHS {Number(item.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td><span className={`status-badge ${item.status}`}>{item.status.replaceAll('_', ' ')}</span></td><td>{item.start_date || '—'}</td><td>{item.planned_completion_date || '—'}</td><td><div className="row-actions"><button className="text-button" onClick={() => setDetailItem({ kind: 'package', record: item })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingPackage(item); setFormProjectId(item.project); setShowForm(true) }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('work-packages', item.id, item.name)} type="button">Delete</button>}</div></td></tr>)}
          {tab === 'tasks' && tasks.filter((item) => item.project === selectedProjectId).map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td><button className="project-link" onClick={() => setDetailItem({ kind: 'task', record: item })} type="button">{item.name}</button><span className="project-meta">{item.code}</span></td><td>{packages.find((pkg) => pkg.id === item.work_package)?.name ?? 'Work package'}</td><td>{item.assigned_to_name || 'Unassigned'}</td><td>{item.priority}</td><td>{item.progress_percent}%</td><td>{item.status.replaceAll('_', ' ')}</td><td>{item.planned_completion_date || '—'}</td><td><div className="row-actions"><button className="text-button" onClick={() => setDetailItem({ kind: 'task', record: item })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingTask(item); setFormProjectId(item.project); setAssignedTo(item.assigned_to ? String(item.assigned_to) : ''); setShowForm(true) }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('tasks', item.id, item.name)} type="button">Delete</button>}</div></td></tr>)}
          {tab === 'dependencies' && projectDependencies.map((item) => <tr key={item.id}><td>{taskName(item.predecessor)}</td><td>{taskName(item.successor)}</td><td>{item.dependency_type.replaceAll('_', ' ')}</td><td>{item.lag_days} days</td><td><div className="row-actions"><button className="text-button" onClick={() => setDetailItem({ kind: 'dependency', record: item })} type="button">View</button>{canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('task-dependencies', item.id, `${taskName(item.predecessor)} → ${taskName(item.successor)}`)} type="button">Delete</button>}</div></td></tr>)}
          {tab === 'milestones' && milestones.filter((item) => item.project === selectedProjectId).map((item) => {
            const disclosure = milestoneDisclosures.find((row) => row.milestone === item.id)
            return <tr key={item.id}>
              <td>{projectName(item.project)}</td>
              <td><button className="project-link" onClick={() => setDetailItem({ kind: 'milestone', record: item })} type="button">{item.name}</button><span className="project-meta">{item.code}</span></td>
              <td>{item.target_date}</td>
              <td>{item.achieved_date || '—'}</td>
              <td>{item.status}</td>
              <td>
                {!disclosure && canManage && item.status === 'achieved' && item.achieved_date
                  ? <button className="text-button" disabled={saving} onClick={() => void requestMilestoneDisclosure(item)} type="button">Request approval</button>
                  : null}
                {!disclosure && (!canManage || item.status !== 'achieved' || !item.achieved_date)
                  ? <span className="project-meta">Not submitted</span>
                  : null}
                {disclosure?.status === 'draft' && disclosure.can_approve
                  ? <button className="text-button" disabled={saving} onClick={() => void approveMilestoneDisclosure(disclosure)} type="button">Approve for investors</button>
                  : null}
                {disclosure?.status === 'withdrawn' && disclosure.can_approve
                  ? <button className="text-button" disabled={saving} onClick={() => void approveMilestoneDisclosure(disclosure)} type="button">Approve again</button>
                  : null}
                {disclosure?.status === 'draft' && !disclosure.can_approve
                  ? <span className="project-meta">{disclosure.has_approved_evidence ? 'Awaiting independent approval' : 'Needs PM-approved evidence'}</span>
                  : null}
                {disclosure?.status === 'published' && disclosure.is_current
                  ? <><span className="project-meta">Published to authorized investors</span>{disclosure.can_withdraw && <button className="text-button" disabled={saving} onClick={() => void withdrawMilestoneDisclosure(disclosure)} type="button">Withdraw</button>}</>
                  : null}
                {disclosure?.status === 'published' && !disclosure.is_current && disclosure.can_approve
                  ? <button className="text-button" disabled={saving} onClick={() => void approveMilestoneDisclosure(disclosure)} type="button">Re-approve current record</button>
                  : null}
                {disclosure?.status === 'published' && !disclosure.is_current
                  ? <span className="project-meta">{disclosure.has_approved_evidence ? 'Hidden until an assigned approver reviews the change' : 'Hidden until PM-approved evidence is restored'}</span>
                  : null}
                {disclosure?.status === 'withdrawn'
                  ? <span className="project-meta">Withdrawn</span>
                  : null}
              </td>
              <td><div className="row-actions"><button className="text-button" onClick={() => setDetailItem({ kind: 'milestone', record: item })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingMilestone(item); setFormProjectId(item.project); setShowForm(true) }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('milestones', item.id, item.name)} type="button">Delete</button>}</div></td>
            </tr>
          })}
        </tbody></table>
        {selectedRows === 0 && <EmptyState description="Planning data is scoped to projects you can access." icon="planning" title="No records in this section" />}
      </div>}
    </section>}
    <DetailModal
      open={Boolean(detailItem)}
      eyebrow={detailItem?.kind === 'package' ? 'WORK PACKAGE' : detailItem?.kind === 'task' ? 'TASK' : detailItem?.kind === 'milestone' ? 'MILESTONE' : 'TASK DEPENDENCY'}
      title={detailItem?.kind === 'dependency'
        ? `${taskName(detailItem.record.predecessor)} → ${taskName(detailItem.record.successor)}`
        : detailItem?.record.name ?? ''}
      subtitle={detailItem && detailItem.kind !== 'dependency' ? `Code: ${detailItem.record.code}` : undefined}
      fields={(() => {
        if (!detailItem) return [] as DetailField[]
        if (detailItem.kind === 'package') {
          const item = detailItem.record
          return [
            { label: 'Project', value: projectName(item.project) },
            { label: 'Sequence', value: String(item.sequence) },
            { label: 'Status', value: <span className={`status-badge ${item.status}`}>{item.status.replaceAll('_', ' ')}</span> },
            { label: 'Approved budget', value: `GHS ${Number(item.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}` },
            { label: 'Start date', value: item.start_date || 'Not set' },
            { label: 'Target completion', value: item.planned_completion_date || 'Not set' },
          ]
        }
        if (detailItem.kind === 'task') {
          const item = detailItem.record
          return [
            { label: 'Project', value: projectName(item.project) },
            { label: 'Work package', value: packages.find((pkg) => pkg.id === item.work_package)?.name ?? '—' },
            { label: 'Assigned to', value: item.assigned_to_name || 'Unassigned' },
            { label: 'Sequence', value: String(item.sequence) },
            { label: 'Priority', value: item.priority },
            { label: 'Status', value: item.status.replaceAll('_', ' ') },
            { label: 'Progress (claimed)', value: `${item.progress_percent}%` },
            { label: 'Progress note', value: item.progress_note || 'No progress note' },
            { label: 'Start date', value: item.start_date || 'Not set' },
            { label: 'Target completion', value: item.planned_completion_date || 'Not set' },
          ]
        }
        if (detailItem.kind === 'milestone') {
          const item = detailItem.record
          return [
            { label: 'Project', value: projectName(item.project) },
            { label: 'Work package', value: item.work_package ? (packages.find((pkg) => pkg.id === item.work_package)?.name ?? '—') : 'Project milestone' },
            { label: 'Status', value: item.status.replaceAll('_', ' ') },
            { label: 'Target date', value: item.target_date },
            { label: 'Achieved date', value: item.achieved_date || 'Not achieved' },
          ]
        }
        const item = detailItem.record
        return [
          { label: 'Predecessor', value: taskName(item.predecessor) },
          { label: 'Successor', value: taskName(item.successor) },
          { label: 'Relationship', value: item.dependency_type.replaceAll('_', ' ') },
          { label: 'Lag', value: `${item.lag_days} day(s)` },
        ]
      })()}
      description={detailItem && detailItem.kind !== 'dependency' ? detailItem.record.description : undefined}
      actions={detailItem && canManage && detailItem.kind !== 'dependency' ? (
        <button
          className="button-primary"
          onClick={() => {
            if (detailItem.kind === 'package') {
              setTab('packages'); setEditingPackage(detailItem.record); setFormProjectId(detailItem.record.project)
            } else if (detailItem.kind === 'task') {
              setTab('tasks'); setEditingTask(detailItem.record); setFormProjectId(detailItem.record.project)
              setAssignedTo(detailItem.record.assigned_to ? String(detailItem.record.assigned_to) : '')
            } else {
              setTab('milestones'); setEditingMilestone(detailItem.record); setFormProjectId(detailItem.record.project)
            }
            setShowForm(true)
            setDetailItem(null)
          }}
          type="button"
        >
          Edit
        </button>
      ) : undefined}
      onClose={() => setDetailItem(null)}
    />
  </div>
}
