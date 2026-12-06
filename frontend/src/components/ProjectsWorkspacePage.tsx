import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = {
  id: string; organization: string; development_phase: string; category: string
  name: string; code: string; description: string; location: string
  status: string; priority: string; approved_budget: string
  start_date: string | null; planned_completion_date: string | null
}
type Lookup = {
  id: string
  name: string
  code?: string
  sequence?: number
  development?: string
  phase_count?: number
  status?: string
  start_date?: string | null
  end_date?: string | null
}
type WorkspaceRecord = {
  hierarchy?: { development: Lookup; development_phase: Lookup }
  modules?: { key: string; label: string; enabled: boolean }[]
}
type Props = { organizationId: string; organizationName: string; canManage: boolean; canPlan: boolean; canViewOrganizationHierarchy: boolean; searchTerm: string }
type HierarchyTab = 'projects' | 'developments' | 'phases' | 'categories'

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'Could not connect to the server. Try again.'
  if (!error.details) return error.message
  if (typeof error.details === 'string') return error.details
  try { return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message }
  catch { return error.message }
}

export function ProjectsWorkspacePage({ organizationId, organizationName, canManage, canPlan, canViewOrganizationHierarchy, searchTerm }: Props) {
  const [projects, setProjects] = useState<Project[]>([])
  const [categories, setCategories] = useState<Lookup[]>([])
  const [developments, setDevelopments] = useState<Lookup[]>([])
  const [phases, setPhases] = useState<Lookup[]>([])
  const [developmentId, setDevelopmentId] = useState('')
  const [hierarchyTab, setHierarchyTab] = useState<HierarchyTab>('projects')
  const [hierarchyPhases, setHierarchyPhases] = useState<Lookup[]>([])
  const [showHierarchyForm, setShowHierarchyForm] = useState(false)
  const [selectedProject, setSelectedProject] = useState<Project | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [loadedOrganizationId, setLoadedOrganizationId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadProjects = useCallback(async (signal?: AbortSignal) => {
    if (!organizationId) return
    try {
      const result = await apiList<Project>(`/api/projects/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal)
      setProjects(unwrapList(result)); setLoadedOrganizationId(organizationId); setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) { setError(errorText(cause)); setLoadedOrganizationId(organizationId); setProjects([]) }
    }
  }, [organizationId])

  // oxlint-disable-next-line react/set-state-in-effect -- Loading and error state change after the project request completes.
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- The async request resolves before state changes.
    void loadProjects(controller.signal)
    return () => controller.abort()
  }, [loadProjects])

  const loadHierarchy = useCallback(async (signal?: AbortSignal) => {
    if (!organizationId || !canViewOrganizationHierarchy) return
    try {
      const [developmentResult, categoryResult, phaseResult] = await Promise.all([
        apiList<Lookup>(`/api/projects/developments/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
        apiList<Lookup>(`/api/projects/categories/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
        apiList<Lookup>(`/api/projects/phases/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
      ])
      setDevelopments(unwrapList(developmentResult))
      setCategories(unwrapList(categoryResult))
      setHierarchyPhases(unwrapList(phaseResult))
      setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause))
    }
  }, [organizationId, canViewOrganizationHierarchy])

  useEffect(() => {
    if (!organizationId || !canViewOrganizationHierarchy) return
    const controller = new AbortController()
    void loadHierarchy(controller.signal)
    return () => controller.abort()
  }, [organizationId, canViewOrganizationHierarchy, loadHierarchy])

  useEffect(() => {
    if (!developmentId) return
    const controller = new AbortController()
    apiList<Lookup>(`/api/projects/phases/?development=${encodeURIComponent(developmentId)}&page_size=100`, controller.signal)
      .then((result) => setPhases(unwrapList(result)))
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
    return () => controller.abort()
  }, [developmentId])

  const filteredProjects = useMemo(() => {
    const needle = searchTerm.trim().toLowerCase()
    return needle ? projects.filter((project) => `${project.name} ${project.code} ${project.location}`.toLowerCase().includes(needle)) : projects
  }, [projects, searchTerm])
  const loading = Boolean(organizationId && loadedOrganizationId !== organizationId)

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError(''); setNotice('')
    try {
      const project = await apiRequest<Project>('/api/projects/', { method: 'POST', body: JSON.stringify({
        organization: organizationId,
        development_phase: form.get('phase'), category: form.get('category'),
        name: form.get('name'), code: form.get('code'), location: form.get('location'),
        description: form.get('description'), status: form.get('status'), priority: form.get('priority'),
        start_date: form.get('start_date') || null,
        planned_completion_date: form.get('planned_completion_date') || null,
        approved_budget: form.get('approved_budget') || '0.00',
      }) })
      setProjects((current) => [project, ...current]); setSelectedProject(project); setShowForm(false); setNotice('Project created.')
    } catch (cause) { setError(errorText(cause)) }
  }

  async function createHierarchyRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError(''); setNotice('')
    try {
      if (hierarchyTab === 'developments') {
        await apiRequest('/api/projects/developments/', {
          method: 'POST',
          body: JSON.stringify({
            organization: organizationId,
            name: form.get('name'),
            code: form.get('code'),
            description: form.get('description'),
            location: form.get('location'),
          }),
        })
      } else if (hierarchyTab === 'phases') {
        await apiRequest('/api/projects/phases/', {
          method: 'POST',
          body: JSON.stringify({
            development: form.get('development'),
            name: form.get('name'),
            code: form.get('code'),
            description: form.get('description'),
            sequence: form.get('sequence'),
            start_date: form.get('start_date') || null,
            end_date: form.get('end_date') || null,
            status: form.get('status'),
          }),
        })
      } else {
        await apiRequest('/api/projects/categories/', {
          method: 'POST',
          body: JSON.stringify({
            organization: organizationId,
            name: form.get('name'),
            code: form.get('code'),
            description: form.get('description'),
          }),
        })
      }
      setShowHierarchyForm(false)
      setNotice(hierarchyTab === 'developments' ? 'Development created.' : hierarchyTab === 'phases' ? 'Development phase created.' : 'Project category created.')
      await loadHierarchy()
    } catch (cause) { setError(errorText(cause)) }
  }

  return (
    <div className="projects-page">
      <div className="page-heading">
        <div><span className="eyebrow">{organizationName}</span><h1>Projects</h1><p>Projects and their delivery context from the live project register.</p></div>
        {canManage && <button className="button-primary" onClick={() => { setShowForm((value) => !value); setSelectedProject(null) }} type="button">{showForm ? 'Close form' : 'New project'}</button>}
      </div>
      {error && <div className="api-alert" role="alert">{error}<button onClick={() => void loadProjects()} type="button">Retry</button></div>}
      {notice && <div className="api-notice" role="status">{notice}</div>}
      {!selectedProject && !showForm && canViewOrganizationHierarchy && <div className="module-tabs" role="tablist" aria-label="Project register sections">
        {([
          ['projects', 'Project register'],
          ['developments', 'Developments'],
          ['phases', 'Development phases'],
          ['categories', 'Categories'],
        ] as const).map(([tab, label]) => <button aria-selected={hierarchyTab === tab} className={hierarchyTab === tab ? 'active' : ''} key={tab} onClick={() => { setHierarchyTab(tab); setShowHierarchyForm(false); setNotice('') }} role="tab" type="button">{label}</button>)}
      </div>}
      {showForm && <form className="panel api-form" onSubmit={createProject}>
        <div className="panel-heading"><div><span className="eyebrow">PROJECT SETUP</span><h2>Create project</h2></div></div>
        <div className="api-form-grid">
          <label>Project name<input name="name" required maxLength={200} /></label>
          <label>Project code<input name="code" required maxLength={50} /></label>
          <label>Development<select onChange={(event) => { setDevelopmentId(event.target.value); setPhases([]) }} required value={developmentId}><option value="">Select development</option>{developments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Phase<select name="phase" required disabled={!developmentId}><option value="">Select phase</option>{phases.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Status<select name="status" defaultValue="planning"><option value="planning">Planning</option><option value="in_progress">In progress</option><option value="on_hold">On hold</option><option value="at_risk">At risk</option></select></label>
          <label>Priority<select name="priority" defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
          <label>Approved budget (GHS)<input name="approved_budget" min="0" step="0.01" type="number" defaultValue="0" /></label>
          <label>Start date<input name="start_date" type="date" /></label>
          <label>Planned completion<input name="planned_completion_date" type="date" /></label>
          <label>Location<input name="location" maxLength={255} /></label>
          <label className="api-form-wide">Description<textarea name="description" rows={3} /></label>
        </div>
        <div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" type="submit">Create project</button></div>
      </form>}
      {selectedProject ? <ProjectDetail project={selectedProject} canPlan={canPlan} onBack={() => setSelectedProject(null)} /> : hierarchyTab !== 'projects' ? (
        <section className="panel projects-directory">
          <div className="panel-heading">
            <div><span className="eyebrow">PROJECT HIERARCHY</span><h2>{hierarchyTab === 'developments' ? 'Developments' : hierarchyTab === 'phases' ? 'Development phases' : 'Project categories'}</h2></div>
            {canManage && <button className="button-primary" onClick={() => setShowHierarchyForm((open) => !open)} type="button">{showHierarchyForm ? 'Close form' : hierarchyTab === 'developments' ? 'New development' : hierarchyTab === 'phases' ? 'New phase' : 'New category'}</button>}
          </div>
          {showHierarchyForm && canManage && <form className="api-form hierarchy-form" onSubmit={createHierarchyRecord}>
            <div className="api-form-grid">
              {hierarchyTab === 'phases' && <label>Development<select name="development" required defaultValue=""><option value="">Select development</option>{developments.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>}
              <label>Name<input name="name" required maxLength={200} /></label>
              <label>Code<input name="code" required maxLength={50} /></label>
              {hierarchyTab === 'developments' && <label>Location<input name="location" maxLength={255} /></label>}
              {hierarchyTab === 'phases' && <>
                <label>Sequence<input name="sequence" required min="1" type="number" defaultValue="1" /></label>
                <label>Status<select name="status" defaultValue="planned"><option value="planned">Planned</option><option value="active">Active</option><option value="on_hold">On hold</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
                <label>Start date<input name="start_date" type="date" /></label>
                <label>End date<input name="end_date" type="date" /></label>
              </>}
              <label className="api-form-wide">Description<textarea name="description" rows={2} /></label>
            </div>
            <div className="api-form-actions"><button className="button-secondary" onClick={() => setShowHierarchyForm(false)} type="button">Cancel</button><button className="button-primary" type="submit">Save record</button></div>
          </form>}
          {hierarchyTab === 'developments' ? <div className="hierarchy-grid">
            {developments.length ? developments.map((item) => <article className="hierarchy-card" key={item.id}><span className="eyebrow">{item.code}</span><h3>{item.name}</h3><p>{item.phase_count ? `${item.phase_count} phase(s)` : 'No phases recorded'}</p></article>) : <EmptyState description="Create a development to begin the project hierarchy." icon="projects" title="No developments" />}
          </div> : hierarchyTab === 'phases' ? <div className="table-scroll">
            {hierarchyPhases.length ? <table className="project-table expanded"><thead><tr><th>Sequence</th><th>Phase</th><th>Status</th><th>Start</th><th>End</th></tr></thead><tbody>{hierarchyPhases.map((item) => <tr key={item.id}><td>{item.sequence ?? '—'}</td><td>{item.name}<div className="project-meta">{item.code}</div></td><td>{item.status?.replaceAll('_', ' ') ?? 'planned'}</td><td>{item.start_date || '—'}</td><td>{item.end_date || '—'}</td></tr>)}</tbody></table> : <EmptyState description="Create phases for a development to organize projects." icon="planning" title="No development phases" />}
          </div> : <div className="hierarchy-grid">
            {categories.length ? categories.map((item) => <article className="hierarchy-card" key={item.id}><span className="eyebrow">{item.code}</span><h3>{item.name}</h3></article>) : <EmptyState description="Create configurable categories for project classification." icon="layers" title="No project categories" />}
          </div>}
        </section>
      ) : (
        <section className="panel projects-directory">
          <div className="panel-heading"><div><span className="eyebrow">PROJECT REGISTER</span><h2>{organizationName}</h2></div><span className="record-count">{projects.length} records</span></div>
          {loading ? <p className="api-loading">Loading projects…</p> : filteredProjects.length ? <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Project</th><th>Status</th><th>Priority</th><th>Approved budget</th><th>Planned finish</th><th /></tr></thead><tbody>{filteredProjects.map((project) => <tr key={project.id}>
            <td><button className="project-link" onClick={() => { setSelectedProject(project); setShowForm(false); setNotice('') }} type="button">{project.name}</button><div className="project-meta">{project.code}{project.location && ` · ${project.location}`}</div></td>
            <td><span className={`status-badge ${project.status}`}>{project.status.replaceAll('_', ' ')}</span></td><td>{project.priority}</td><td>GHS {Number(project.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{project.planned_completion_date || 'Not set'}</td><td><button className="text-button" onClick={() => setSelectedProject(project)} type="button">Open</button></td>
          </tr>)}</tbody></table></div> : <EmptyState description="No project records are available in this organization yet." icon="projects" title="No projects found" />}
        </section>
      )}
    </div>
  )
}

function ProjectDetail({ project, canPlan, onBack }: { project: Project; canPlan: boolean; onBack: () => void }) {
  const [progress, setProgress] = useState<Record<string, unknown> | null>(null)
  const [schedule, setSchedule] = useState<Record<string, unknown> | null>(null)
  const [workspace, setWorkspace] = useState<WorkspaceRecord | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const requests: Promise<unknown>[] = [
      apiRequest<WorkspaceRecord>(`/api/projects/${project.id}/workspace/`, { signal: controller.signal }),
    ]
    if (canPlan) {
      requests.push(
        apiRequest<Record<string, unknown>>(`/api/projects/${project.id}/progress/`, { signal: controller.signal }),
        apiRequest<Record<string, unknown>>(`/api/projects/${project.id}/schedule/`, { signal: controller.signal }),
      )
    }
    Promise.all(requests).then((results) => {
      setWorkspace(results[0] as { hierarchy?: { development: Lookup; development_phase: Lookup }; modules?: { key: string; label: string; enabled: boolean }[] })
      if (canPlan) {
        setProgress(results[1] as Record<string, unknown>)
        setSchedule(results[2] as Record<string, unknown>)
      }
    })
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
    return () => controller.abort()
  }, [project.id, canPlan])
  return <section className="panel project-detail">
    <div className="panel-heading"><div><span className="eyebrow">{project.code}</span><h2>{project.name}</h2></div><button className="button-secondary" onClick={onBack} type="button">Back to projects</button></div>
    <p>{project.description || 'No project description provided.'}</p>
    <div className="project-facts"><span><small>Status</small>{project.status.replaceAll('_', ' ')}</span><span><small>Priority</small>{project.priority}</span><span><small>Approved budget</small>GHS {Number(project.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</span><span><small>Timeline</small>{project.start_date || 'Not set'} – {project.planned_completion_date || 'Not set'}</span></div>
    {error && <div className="api-alert" role="alert">{error}</div>}
    {workspace?.hierarchy && <div className="workspace-hierarchy">
      <div><span className="eyebrow">DEVELOPMENT</span><strong>{workspace.hierarchy.development.name}</strong><small>{workspace.hierarchy.development.code}</small></div>
      <span className="hierarchy-arrow">→</span>
      <div><span className="eyebrow">PHASE {workspace.hierarchy.development_phase.sequence ?? ''}</span><strong>{workspace.hierarchy.development_phase.name}</strong><small>{workspace.hierarchy.development_phase.code}</small></div>
      <span className="hierarchy-arrow">→</span>
      <div><span className="eyebrow">PROJECT</span><strong>{project.name}</strong><small>{project.code}</small></div>
    </div>}
    {workspace?.modules && <div className="workspace-module-grid">
      {workspace.modules.map((module) => <article className={`workspace-module-card${module.enabled ? '' : ' disabled'}`} key={module.key}>
        <span className="eyebrow">{module.enabled ? 'AVAILABLE' : 'ACCESS REQUIRED'}</span>
        <strong>{module.label}</strong>
      </article>)}
    </div>}
    {canPlan && <div className="project-facts"><span><small>Task progress</small>{progress ? `${progress.progress_percent ?? 0}%` : 'Loading…'}</span><span><small>Tasks complete</small>{progress ? `${progress.completed_task_count ?? 0} / ${progress.task_count ?? 0}` : 'Loading…'}</span><span><small>Milestones</small>{progress ? `${progress.achieved_milestone_count ?? 0} / ${progress.milestone_count ?? 0} achieved` : 'Loading…'}</span><span><small>Schedule items</small>{schedule ? String((schedule.tasks as unknown[] | undefined)?.length ?? 0) : 'Loading…'}</span></div>}
  </section>
}
