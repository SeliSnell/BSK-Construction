import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = {
  id: string; organization: string; development_phase: string; category: string
  name: string; code: string; description: string; location: string
  status: string; priority: string; approved_budget: string
  start_date: string | null; planned_completion_date: string | null
}
type SiteRecord = {
  id: string; project: string; name: string; code: string; description: string
  location: string; status: 'active' | 'inactive'; created_at: string; updated_at: string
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
      {selectedProject ? <ProjectDetail project={selectedProject} canPlan={canPlan} canManage={canManage} onBack={() => setSelectedProject(null)} /> : hierarchyTab !== 'projects' ? (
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

function ProjectDetail({ project, canPlan, canManage, onBack }: { project: Project; canPlan: boolean; canManage: boolean; onBack: () => void }) {
  const [progress, setProgress] = useState<Record<string, unknown> | null>(null)
  const [schedule, setSchedule] = useState<Record<string, unknown> | null>(null)
  const [workspace, setWorkspace] = useState<WorkspaceRecord | null>(null)
  const [sites, setSites] = useState<SiteRecord[]>([])
  const [selectedSiteId, setSelectedSiteId] = useState('')
  const [editingSite, setEditingSite] = useState<SiteRecord | null>(null)
  const [showSiteForm, setShowSiteForm] = useState(false)
  const [siteLoading, setSiteLoading] = useState(true)
  const [siteSaving, setSiteSaving] = useState(false)
  const [siteNotice, setSiteNotice] = useState('')
  const [error, setError] = useState('')
  const loadSites = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await apiList<SiteRecord>(`/api/projects/sites/?project=${encodeURIComponent(project.id)}&page_size=100`, signal)
      const rows = unwrapList(result)
      setSites(rows)
      setSelectedSiteId((current) => rows.some((site) => site.id === current) ? current : (rows.find((site) => site.status === 'active')?.id ?? rows[0]?.id ?? ''))
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause))
    } finally {
      if (!signal?.aborted) setSiteLoading(false)
    }
  }, [project.id])
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- Reset loading before starting the new project's asynchronous Site request.
    setSiteLoading(true)
    void loadSites(controller.signal)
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
  }, [project.id, canPlan, loadSites])

  async function saveSite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setSiteSaving(true); setError(''); setSiteNotice('')
    try {
      const saved = await apiRequest<SiteRecord>(editingSite ? `/api/projects/sites/${editingSite.id}/` : '/api/projects/sites/', {
        method: editingSite ? 'PATCH' : 'POST',
        body: JSON.stringify({
          ...(!editingSite ? { project: project.id } : {}),
          name: form.get('name'), code: form.get('code'),
          description: form.get('description'), location: form.get('location'),
        }),
      })
      setSites((current) => editingSite ? current.map((site) => site.id === saved.id ? saved : site) : [...current, saved].sort((a, b) => a.name.localeCompare(b.name)))
      setSelectedSiteId(saved.id); setShowSiteForm(false); setEditingSite(null)
      setSiteNotice(editingSite ? 'Site details updated.' : 'Site created.')
    } catch (cause) { setError(errorText(cause)) }
    finally { setSiteSaving(false) }
  }

  async function toggleSiteStatus(site: SiteRecord) {
    setError(''); setSiteNotice('')
    try {
      const saved = await apiRequest<SiteRecord>(`/api/projects/sites/${site.id}/`, {
        method: 'PATCH', body: JSON.stringify({ status: site.status === 'active' ? 'inactive' : 'active' }),
      })
      setSites((current) => current.map((row) => row.id === saved.id ? saved : row))
      if (saved.status === 'inactive' && selectedSiteId === saved.id) {
        setSelectedSiteId(sites.find((row) => row.id !== saved.id && row.status === 'active')?.id ?? '')
      }
      setSiteNotice(saved.status === 'active' ? 'Site reactivated.' : 'Site deactivated.')
    } catch (cause) { setError(errorText(cause)) }
  }

  const selectedSite = sites.find((site) => site.id === selectedSiteId)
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
    <section aria-labelledby="project-sites-title" className="projects-directory">
      <div className="panel-heading"><div><span className="eyebrow">PROJECT WORK AREAS</span><h3 id="project-sites-title">Sites</h3></div>{canManage && <button className="button-primary" onClick={() => { setEditingSite(null); setShowSiteForm((open) => !open); setSiteNotice('') }} type="button">{showSiteForm ? 'Close form' : 'Add site'}</button>}</div>
      {siteNotice && <div className="api-notice" role="status">{siteNotice}</div>}
      {showSiteForm && canManage && <form className="api-form" onSubmit={saveSite}>
        <div className="api-form-grid">
          <label>Site name<input key={`site-name-${editingSite?.id ?? 'new'}`} name="name" required maxLength={200} defaultValue={editingSite?.name ?? ''} /></label>
          <label>Site code<input key={`site-code-${editingSite?.id ?? 'new'}`} name="code" required maxLength={50} defaultValue={editingSite?.code ?? ''} /></label>
          <label className="api-form-wide">Location description<input key={`site-location-${editingSite?.id ?? 'new'}`} name="location" maxLength={255} defaultValue={editingSite?.location ?? ''} /></label>
          <label className="api-form-wide">Description<textarea key={`site-description-${editingSite?.id ?? 'new'}`} name="description" rows={2} defaultValue={editingSite?.description ?? ''} /></label>
        </div>
        <div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowSiteForm(false); setEditingSite(null) }} type="button">Cancel</button><button className="button-primary" disabled={siteSaving} type="submit">{siteSaving ? 'Saving…' : editingSite ? 'Save site' : 'Create site'}</button></div>
      </form>}
      {siteLoading ? <p className="api-loading">Loading sites…</p> : sites.length ? <>
        <label className="filter-control">Selected site<select aria-label="Select project site" onChange={(event) => setSelectedSiteId(event.target.value)} value={selectedSiteId}><option value="">Select a site</option>{sites.map((site) => <option disabled={site.status === 'inactive'} key={site.id} value={site.id}>{site.code} · {site.name}{site.status === 'inactive' ? ' (inactive)' : ''}</option>)}</select></label>
        {selectedSite && <div className="project-facts"><span><small>Site</small>{selectedSite.name}</span><span><small>Code</small>{selectedSite.code}</span><span><small>Status</small>{selectedSite.status}</span><span><small>Location</small>{selectedSite.location || 'Not set'}</span></div>}
        <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Site</th><th>Location</th><th>Status</th><th>Updated</th>{canManage && <th>Actions</th>}</tr></thead><tbody>{sites.map((site) => <tr key={site.id}>
          <td><button className="project-link" onClick={() => setSelectedSiteId(site.id)} type="button">{site.name}</button><div className="project-meta">{site.code}</div></td><td>{site.location || '—'}</td><td><span className={`status-badge ${site.status}`}>{site.status}</span></td><td>{new Date(site.updated_at).toLocaleDateString()}</td>
          {canManage && <td><div className="row-actions"><button className="text-button" onClick={() => { setEditingSite(site); setShowSiteForm(true); setSiteNotice('') }} type="button">Edit</button><button className="text-button" onClick={() => void toggleSiteStatus(site)} type="button">{site.status === 'active' ? 'Deactivate' : 'Reactivate'}</button></div></td>}
        </tr>)}</tbody></table></div>
      </> : <EmptyState description={canManage ? 'Add verified work areas to this project. Existing project records remain available without a site assignment.' : 'No sites have been configured for this project yet.'} icon="site" title="No sites configured" />}
    </section>
  </section>
}
