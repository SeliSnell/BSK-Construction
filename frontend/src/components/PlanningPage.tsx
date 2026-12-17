import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'
import { Icon } from './Icon'

type Project = { id: string; code: string; name: string }
type Package = { id: string; project: string; name: string; code: string; status: string; start_date: string | null; planned_completion_date: string | null }
type Task = { id: string; project: string; work_package: string; name: string; code: string; status: string; priority: string; progress_percent: number; start_date: string | null; planned_completion_date: string | null }
type Milestone = { id: string; project: string; work_package: string | null; name: string; code: string; status: string; target_date: string; achieved_date: string | null }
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
  tasks: { id: string; work_package_id: string; name: string; code: string; status: string; priority: string; sequence: number; start_date: string | null; planned_completion_date: string | null; progress_percent: number; planned_quantity: string | null; planned_unit: string }[]
  milestones: { id: string; name: string; code: string; target_date: string; achieved_date: string | null; status: string }[]
  dependencies: { id: string; predecessor_id: string; successor_id: string; dependency_type: string; lag_days: number }[]
  schedule_condition: 'on_track' | 'at_risk' | 'delayed' | null
}
type Tab = 'schedule' | 'packages' | 'tasks' | 'dependencies' | 'milestones'

export function PlanningPage({ projects, canManage }: { projects: Project[]; canManage: boolean }) {
  const [packages, setPackages] = useState<Package[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [milestones, setMilestones] = useState<Milestone[]>([])
  const [milestoneDisclosures, setMilestoneDisclosures] = useState<MilestoneDisclosure[]>([])
  const [dependencies, setDependencies] = useState<Dependency[]>([])
  const [schedule, setSchedule] = useState<Schedule | null>(null)
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const [tab, setTab] = useState<Tab>('schedule')
  const [showForm, setShowForm] = useState(false)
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
    if (!selectedProjectId && projects.length) setSelectedProjectId(projects[0].id)
  }, [projects, selectedProjectId])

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

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true); setError(''); setNotice('')
    const values: Record<string, unknown> = Object.fromEntries(new FormData(event.currentTarget).entries())
    if (tab === 'milestones' && !values.work_package) values.work_package = null
    const path = tab === 'packages' ? 'work-packages'
      : tab === 'tasks' ? 'tasks'
      : tab === 'dependencies' ? 'task-dependencies'
      : 'milestones'
    try {
      await apiRequest(`/api/projects/${path}/`, { method: 'POST', body: JSON.stringify(values) })
      setShowForm(false); setNotice('Planning record saved.')
      await reload()
      if (selectedProjectId) {
        setSchedule(await apiRequest<Schedule>(`/api/projects/${selectedProjectId}/schedule/`))
      }
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Planning record could not be saved.') }
    finally { setSaving(false) }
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
  const selectedRows = tab === 'packages' ? packages.length
    : tab === 'tasks' ? tasks.length
    : tab === 'dependencies' ? dependencies.length
    : tab === 'milestones' ? milestones.length
    : (schedule?.tasks.length ?? 0)

  return <div className="workspace-module">
    <div className="page-heading">
      <div><span className="eyebrow">PROJECT DELIVERY</span><h1>Planning &amp; Schedule</h1><p>Work packages, task progress, dependencies, and delivery milestones from the live plan.</p></div>
      {canManage && tab !== 'schedule' && <button className="button-primary" onClick={() => setShowForm((value) => !value)} type="button">{showForm ? 'Close form' : tab === 'packages' ? 'Add work package' : tab === 'tasks' ? 'Add task' : tab === 'dependencies' ? 'Add dependency' : 'Add milestone'}</button>}
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Planning sections">
      {([['schedule', 'Schedule'], ['tasks', 'Tasks'], ['packages', 'Work packages'], ['dependencies', 'Dependencies'], ['milestones', 'Milestones']] as const).map(([id, label]) =>
        <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false) }} role="tab" type="button">{label}</button>
      )}
    </div>

    {showForm && canManage && tab !== 'schedule' && <form className="panel api-form" onSubmit={submit}>
      <div className="api-form-grid">
        {tab !== 'tasks' && tab !== 'dependencies' && <label>Project<select name="project" required defaultValue=""><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>}
        {tab === 'tasks' && <>
          <label>Project<select name="project" required defaultValue=""><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
          <label>Work package<select name="work_package" required defaultValue=""><option value="">Select work package</option>{packages.map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
        </>}
        {tab === 'dependencies' && <>
          <label>Predecessor<select name="predecessor" required defaultValue=""><option value="">Select predecessor</option>{tasks.map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
          <label>Successor<select name="successor" required defaultValue=""><option value="">Select successor</option>{tasks.map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.name}</option>)}</select></label>
          <label>Dependency type<select name="dependency_type" defaultValue="finish_to_start"><option value="finish_to_start">Finish to start</option><option value="start_to_start">Start to start</option><option value="finish_to_finish">Finish to finish</option><option value="start_to_finish">Start to finish</option></select></label>
          <label>Lag (days)<input name="lag_days" type="number" defaultValue="0" /></label>
        </>}
        {tab === 'milestones' && <label>Work package (optional)<select name="work_package" defaultValue=""><option value="">Project milestone</option>{packages.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
        {tab !== 'dependencies' && <>
          <label>Name<input name="name" required /></label><label>Code<input name="code" required /></label>
        </>}
        {tab === 'packages' && <><label>Sequence<input name="sequence" min="1" type="number" defaultValue="1" /></label><label>Start date<input name="start_date" type="date" /></label><label>Target completion<input name="planned_completion_date" type="date" /></label><label>Approved budget<input name="approved_budget" min="0" step="0.01" type="number" defaultValue="0" /></label></>}
        {tab === 'tasks' && <><label>Status<select name="status" defaultValue="not_started"><option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="blocked">Blocked</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label><label>Sequence<input name="sequence" min="1" type="number" defaultValue="1" /></label><label>Priority<select name="priority" defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label><label>Start date<input name="start_date" type="date" /></label><label>Target completion<input name="planned_completion_date" type="date" /></label><label>Progress (%)<input name="progress_percent" min="0" max="100" type="number" defaultValue="0" /></label></>}
        {tab === 'milestones' && <label>Target date<input name="target_date" required type="date" /></label>}
        {tab !== 'dependencies' && <label className="api-form-wide">Description<textarea name="description" rows={2} /></label>}
      </div>
      <div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div>
    </form>}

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
          {tab === 'packages' ? <tr><th>Project</th><th>Package</th><th>Status</th><th>Start</th><th>Target completion</th></tr>
            : tab === 'tasks' ? <tr><th>Project</th><th>Task</th><th>Work package</th><th>Priority</th><th title="Unweighted mean of manually entered task percentages — claimed, not independently verified">Progress (claimed)</th><th>Status</th><th>Target</th></tr>
            : tab === 'dependencies' ? <tr><th>Predecessor</th><th>Successor</th><th>Relationship</th><th>Lag</th></tr>
            : <tr><th>Project</th><th>Milestone</th><th>Target date</th><th>Achieved</th><th>Status</th><th>Investor disclosure</th></tr>}
        </thead><tbody>
          {tab === 'packages' && packages.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.name}<span className="project-meta">{item.code}</span></td><td>{item.status}</td><td>{item.start_date || '—'}</td><td>{item.planned_completion_date || '—'}</td></tr>)}
          {tab === 'tasks' && tasks.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.name}<span className="project-meta">{item.code}</span></td><td>{packages.find((pkg) => pkg.id === item.work_package)?.name ?? 'Work package'}</td><td>{item.priority}</td><td>{item.progress_percent}%</td><td>{item.status.replaceAll('_', ' ')}</td><td>{item.planned_completion_date || '—'}</td></tr>)}
          {tab === 'dependencies' && dependencies.map((item) => <tr key={item.id}><td>{taskName(item.predecessor)}</td><td>{taskName(item.successor)}</td><td>{item.dependency_type.replaceAll('_', ' ')}</td><td>{item.lag_days} days</td></tr>)}
          {tab === 'milestones' && milestones.map((item) => {
            const disclosure = milestoneDisclosures.find((row) => row.milestone === item.id)
            return <tr key={item.id}>
              <td>{projectName(item.project)}</td>
              <td>{item.name}<span className="project-meta">{item.code}</span></td>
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
            </tr>
          })}
        </tbody></table>
        {selectedRows === 0 && <EmptyState description="Planning data is scoped to projects you can access." icon="planning" title="No records in this section" />}
      </div>}
    </section>}
  </div>
}
