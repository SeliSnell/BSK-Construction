import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { markCodeManual, slugifyCode, suggestCodeFromName, todayLocalIso } from '../formHelpers'
import { DetailModal } from './DetailModal'
import { EmptyState } from './Feedback'
import { TimelineItem } from './ui/TimelineItem'

type Project = {
  id: string; organization: string; development_phase: string; category: string
  name: string; code: string; description: string; objectives: string; location: string
  project_manager: number | null
  status: string; priority: string; approved_budget: string
  start_date: string | null; planned_completion_date: string | null
}
type ManagerOption = { id: number; username: string; full_name: string }
type SiteRecord = {
  id: string; project: string; name: string; code: string; description: string
  location: string; status: 'active' | 'inactive'; created_at: string; updated_at: string
}
type Lookup = {
  id: string; name: string; code?: string; description?: string; location?: string
  sequence?: number; development?: string; phase_count?: number; status?: string
  start_date?: string | null; end_date?: string | null
}
type WorkspaceRecord = {
  hierarchy?: { development: Lookup; development_phase: Lookup }
  modules?: { key: string; label: string; enabled: boolean }[]
}
type Risk = {
  id: string; project: string; title: string; category: string
  likelihood: number; impact: number; risk_score: number; risk_level: string
  status: string; due_date: string | null
}
type ScheduleTask = {
  id: string; name: string; code: string; status: string; priority: string
  planned_completion_date: string | null; progress_percent: number; work_package_id: string
}
type ScheduleWorkPackage = {
  id: string; name: string; code: string; status: string; sequence: number
  start_date: string | null; planned_completion_date: string | null; weight: string | null
}
type ScheduleMilestone = {
  id: string; name: string; code: string; target_date: string | null
  achieved_date: string | null; status: string; work_package_id: string | null
}
type TeamMember = {
  id: string; project: string; user: string; role_title: string
  start_date: string | null; end_date: string | null; status: string
}
type ProjectDocument = {
  id: string; project: string; category_name: string; title: string
  description: string; latest_version: number; created_at: string
}
type ActivityEvent = {
  id: string; created_at: string; actor: string | null; action: string
  entity_type: string; summary: string
}
type WorkspaceModule = 'overview' | 'work_breakdown' | 'tasks' | 'schedule' | 'team' | 'documents' | 'activity'
type Props = {
  organizationId: string; organizationName: string; canManage: boolean; canPlan: boolean
  canViewOrganizationHierarchy: boolean; canViewIssues: boolean; searchTerm: string
}
type HierarchyTab = 'projects' | 'developments' | 'phases' | 'categories'

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'Could not connect to the server. Try again.'
  if (!error.details) return error.message
  if (typeof error.details === 'string') return error.details
  try { return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message }
  catch { return error.message }
}

export function ProjectsWorkspacePage({ organizationId, organizationName, canManage, canPlan, canViewOrganizationHierarchy, canViewIssues, searchTerm }: Props) {
  const [projects, setProjects] = useState<Project[]>([])
  const [categories, setCategories] = useState<Lookup[]>([])
  const [developments, setDevelopments] = useState<Lookup[]>([])
  const [phases, setPhases] = useState<Lookup[]>([])
  const [managers, setManagers] = useState<ManagerOption[]>([])
  const [developmentId, setDevelopmentId] = useState('')
  const [hierarchyTab, setHierarchyTab] = useState<HierarchyTab>('projects')
  const [hierarchyPhases, setHierarchyPhases] = useState<Lookup[]>([])
  const [showHierarchyForm, setShowHierarchyForm] = useState(false)
  const [editingHierarchy, setEditingHierarchy] = useState<Lookup | null>(null)
  const [detailHierarchy, setDetailHierarchy] = useState<{ tab: Exclude<HierarchyTab, 'projects'>; record: Lookup } | null>(null)
  const [selectedProject, setSelectedProject] = useState<Project | null>(null)
  const [editingProject, setEditingProject] = useState<Project | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [showInlineCategory, setShowInlineCategory] = useState(false)
  const [inlineCategoryName, setInlineCategoryName] = useState('')
  const [inlineCategoryCode, setInlineCategoryCode] = useState('')
  const [inlineCategoryCodeTouched, setInlineCategoryCodeTouched] = useState(false)
  const [inlineCategorySaving, setInlineCategorySaving] = useState(false)
  const [selectedCategoryId, setSelectedCategoryId] = useState('')
  const [selectedPhaseId, setSelectedPhaseId] = useState('')
  const [selectedManagerId, setSelectedManagerId] = useState('')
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
    if (!organizationId || !canManage) return
    const controller = new AbortController()
    apiRequest<ManagerOption[]>(
      `/api/projects/manager-options/?organization=${encodeURIComponent(organizationId)}`,
      { signal: controller.signal },
    )
      .then(setManagers)
      .catch((cause: unknown) => {
        if (!(cause instanceof DOMException && cause.name === 'AbortError')) setManagers([])
      })
    return () => controller.abort()
  }, [organizationId, canManage])

  useEffect(() => {
    if (!developmentId || !organizationId) return
    const controller = new AbortController()
    const query = `organization=${encodeURIComponent(organizationId)}&development=${encodeURIComponent(developmentId)}&page_size=100`
    apiList<Lookup>(`/api/projects/phases/?${query}`, controller.signal)
      .then((result) => setPhases(unwrapList(result)))
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
    return () => controller.abort()
  }, [developmentId, organizationId])

  const filteredProjects = useMemo(() => {
    const needle = searchTerm.trim().toLowerCase()
    return needle ? projects.filter((p) => `${p.name} ${p.code} ${p.location}`.toLowerCase().includes(needle)) : projects
  }, [projects, searchTerm])
  const loading = Boolean(organizationId && loadedOrganizationId !== organizationId)

  function openNewProjectForm() {
    setEditingProject(null)
    setDevelopmentId('')
    setPhases([])
    setSelectedPhaseId('')
    setSelectedCategoryId('')
    setSelectedManagerId('')
    setShowInlineCategory(false)
    setShowForm(true)
    setSelectedProject(null)
    setError('')
    setNotice('')
  }

  function openEditProjectForm(project: Project) {
    const phase = hierarchyPhases.find((p) => p.id === project.development_phase)
    setEditingProject(project)
    setDevelopmentId(phase?.development ?? '')
    setSelectedPhaseId(project.development_phase)
    setSelectedCategoryId(project.category)
    setSelectedManagerId(project.project_manager ? String(project.project_manager) : '')
    setShowInlineCategory(false)
    setShowForm(true)
    setSelectedProject(null)
    setError('')
    setNotice('')
  }

  async function saveInlineCategory() {
    const name = inlineCategoryName.trim()
    const code = inlineCategoryCode.trim()
    if (!name || !code) {
      setError('Enter both a category name and code.')
      return
    }
    setInlineCategorySaving(true); setError(''); setNotice('')
    try {
      const created = await apiRequest<Lookup>('/api/projects/categories/', {
        method: 'POST',
        body: JSON.stringify({ organization: organizationId, name, code, description: '' }),
      })
      setCategories((current) => [...current, created].sort((a, b) => a.name.localeCompare(b.name)))
      setSelectedCategoryId(created.id)
      setInlineCategoryName('')
      setInlineCategoryCode('')
      setInlineCategoryCodeTouched(false)
      setShowInlineCategory(false)
      setNotice(`Category "${created.name}" created and selected.`)
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setInlineCategorySaving(false)
    }
  }

  async function saveProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError(''); setNotice('')
    const payload = {
      organization: organizationId,
      development_phase: selectedPhaseId || form.get('phase'),
      category: selectedCategoryId || form.get('category'),
      name: form.get('name'),
      code: form.get('code'),
      location: form.get('location'),
      description: form.get('description'),
      objectives: form.get('objectives'),
      project_manager: form.get('project_manager') ? Number(form.get('project_manager')) : null,
      status: form.get('status'),
      priority: form.get('priority'),
      start_date: form.get('start_date') || null,
      planned_completion_date: form.get('planned_completion_date') || null,
      approved_budget: form.get('approved_budget') || '0.00',
    }
    try {
      if (editingProject) {
        const updated = await apiRequest<Project>(`/api/projects/${editingProject.id}/`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        })
        setProjects((current) => current.map((p) => p.id === updated.id ? updated : p))
        setSelectedProject(updated)
        setEditingProject(null)
        setShowForm(false)
        setNotice('Project updated.')
      } else {
        const project = await apiRequest<Project>('/api/projects/', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
        setProjects((current) => [project, ...current])
        setSelectedProject(project)
        setShowForm(false)
        setNotice('Project created.')
      }
    } catch (cause) { setError(errorText(cause)) }
  }

  async function deleteProject(project: Project) {
    if (!window.confirm(`Delete project "${project.name}" (${project.code})? This cannot be undone.`)) return
    setError(''); setNotice('')
    try {
      await apiDelete(`/api/projects/${project.id}/`)
      setProjects((current) => current.filter((p) => p.id !== project.id))
      if (selectedProject?.id === project.id) setSelectedProject(null)
      setNotice('Project deleted.')
    } catch (cause) { setError(errorText(cause)) }
  }

  async function saveHierarchyRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setError(''); setNotice('')
    const isEdit = Boolean(editingHierarchy)
    try {
      if (hierarchyTab === 'developments') {
        await apiRequest(isEdit ? `/api/projects/developments/${editingHierarchy!.id}/` : '/api/projects/developments/', {
          method: isEdit ? 'PATCH' : 'POST',
          body: JSON.stringify({ organization: organizationId, name: form.get('name'), code: form.get('code'), description: form.get('description'), location: form.get('location') }),
        })
      } else if (hierarchyTab === 'phases') {
        await apiRequest(isEdit ? `/api/projects/phases/${editingHierarchy!.id}/` : '/api/projects/phases/', {
          method: isEdit ? 'PATCH' : 'POST',
          body: JSON.stringify({ development: form.get('development'), name: form.get('name'), code: form.get('code'), description: form.get('description'), sequence: form.get('sequence'), start_date: form.get('start_date') || null, end_date: form.get('end_date') || null, status: form.get('status') }),
        })
      } else {
        await apiRequest(isEdit ? `/api/projects/categories/${editingHierarchy!.id}/` : '/api/projects/categories/', {
          method: isEdit ? 'PATCH' : 'POST',
          body: JSON.stringify({ organization: organizationId, name: form.get('name'), code: form.get('code'), description: form.get('description') }),
        })
      }
      setShowHierarchyForm(false)
      setEditingHierarchy(null)
      setNotice(
        hierarchyTab === 'developments'
          ? (isEdit ? 'Development updated.' : 'Development created.')
          : hierarchyTab === 'phases'
            ? (isEdit ? 'Development phase updated.' : 'Development phase created.')
            : (isEdit ? 'Project category updated.' : 'Project category created.'),
      )
      await loadHierarchy()
    } catch (cause) { setError(errorText(cause)) }
  }

  async function deleteHierarchyRecord(tab: Exclude<HierarchyTab, 'projects'>, record: Lookup) {
    const label = tab === 'developments' ? 'development' : tab === 'phases' ? 'development phase' : 'category'
    if (!window.confirm(`Delete ${label} "${record.name}"? This cannot be undone.`)) return
    setError(''); setNotice('')
    const endpoint = tab === 'developments' ? 'developments' : tab === 'phases' ? 'phases' : 'categories'
    try {
      await apiDelete(`/api/projects/${endpoint}/${record.id}/`)
      if (editingHierarchy?.id === record.id) { setEditingHierarchy(null); setShowHierarchyForm(false) }
      setNotice(`${label.charAt(0).toUpperCase() + label.slice(1)} deleted.`)
      await loadHierarchy()
    } catch (cause) { setError(errorText(cause)) }
  }

  return (
    <div className="projects-page">
      <div className="page-heading">
        <div><span className="eyebrow">{organizationName}</span><h1>Projects</h1><p>Projects and their delivery context from the live project register.</p></div>
        {canManage && <button className="button-primary" onClick={() => showForm ? setShowForm(false) : openNewProjectForm()} type="button">{showForm ? 'Close form' : 'New project'}</button>}
      </div>
      {error && <div className="api-alert" role="alert">{error}<button onClick={() => void loadProjects()} type="button">Retry</button></div>}
      {notice && <div className="api-notice" role="status">{notice}</div>}
      {!selectedProject && !showForm && canViewOrganizationHierarchy && <div className="module-tabs" role="tablist" aria-label="Project register sections">
        {(['categories', 'developments', 'phases', 'projects'] as const).map((tab) =>
          <button aria-selected={hierarchyTab === tab} className={hierarchyTab === tab ? 'active' : ''} key={tab} onClick={() => { setHierarchyTab(tab); setShowHierarchyForm(false); setEditingHierarchy(null); setNotice('') }} role="tab" type="button">
            {tab === 'categories' ? 'Categories' : tab === 'developments' ? 'Developments' : tab === 'phases' ? 'Development phases' : 'Project register'}
          </button>
        )}
      </div>}
      {showForm && <form className="panel api-form" key={editingProject?.id ?? 'new-project'} onSubmit={saveProject}>
        <div className="panel-heading"><div><span className="eyebrow">{editingProject ? 'UPDATE PROJECT' : 'PROJECT SETUP'}</span><h2>{editingProject ? `Edit ${editingProject.name}` : 'Create project'}</h2></div></div>
        <div className="api-form-grid">
          <label>Project name<input defaultValue={editingProject?.name ?? ''} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingProject))} required maxLength={200} /></label>
          <label>Project code<input defaultValue={editingProject?.code ?? ''} name="code" onChange={(e) => markCodeManual(e.currentTarget)} required maxLength={50} /></label>
          <label>Development<select onChange={(e) => { setDevelopmentId(e.target.value); setPhases([]); setSelectedPhaseId('') }} required value={developmentId}><option value="">Select development</option>{developments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
          <label>Phase<select name="phase" onChange={(e) => setSelectedPhaseId(e.target.value)} required disabled={!developmentId} value={selectedPhaseId}><option value="">Select phase</option>{phases.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
          <label>
            <span style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span>Category</span>
              {canManage && (
                <button className="text-button" onClick={() => setShowInlineCategory((v) => !v)} type="button" style={{ fontSize: 11 }}>
                  {showInlineCategory ? 'Close' : '+ Add category'}
                </button>
              )}
            </span>
            <select name="category" onChange={(e) => setSelectedCategoryId(e.target.value)} required value={selectedCategoryId}><option value="">Select category</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
          </label>
          {showInlineCategory && canManage && (
            <div className="api-form-wide" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 10, padding: 12, border: '1px solid var(--line)', borderRadius: 8, background: 'var(--panel-bg-raised)' }}>
              <label>New category name<input value={inlineCategoryName} onChange={(e) => { const next = e.target.value; setInlineCategoryName(next); if (!inlineCategoryCodeTouched) setInlineCategoryCode(slugifyCode(next)) }} maxLength={200} placeholder="e.g. Road Construction" /></label>
              <label>Category code<input value={inlineCategoryCode} onChange={(e) => { setInlineCategoryCodeTouched(true); setInlineCategoryCode(e.target.value) }} maxLength={50} placeholder="e.g. road-construction" /></label>
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: 8 }}>
                <button className="button-primary" disabled={inlineCategorySaving} onClick={() => void saveInlineCategory()} type="button">{inlineCategorySaving ? 'Adding…' : 'Save category'}</button>
              </div>
            </div>
          )}
          <label>Status<select name="status" defaultValue={editingProject?.status ?? 'planning'}><option value="planning">Planning</option><option value="in_progress">In progress</option><option value="on_hold">On hold</option><option value="at_risk">At risk</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
          <label>Priority<select name="priority" defaultValue={editingProject?.priority ?? 'medium'}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
          <label>Approved budget (GHS)<input name="approved_budget" min="0" step="0.01" type="number" defaultValue={editingProject?.approved_budget ?? '0'} /></label>
          <label>Start date<input defaultValue={editingProject?.start_date ?? todayLocalIso()} name="start_date" type="date" /></label>
          <label>Planned completion<input defaultValue={editingProject?.planned_completion_date ?? ''} name="planned_completion_date" type="date" /></label>
          <label>Project manager<select name="project_manager" onChange={(e) => setSelectedManagerId(e.target.value)} value={selectedManagerId}><option value="">Unassigned</option>{managers.map((m) => <option key={m.id} value={m.id}>{m.full_name} ({m.username})</option>)}</select></label>
          <label>Location<input defaultValue={editingProject?.location ?? ''} name="location" maxLength={255} /></label>
          <label className="api-form-wide">Objectives<textarea defaultValue={editingProject?.objectives ?? ''} name="objectives" rows={2} /></label>
          <label className="api-form-wide">Description<textarea defaultValue={editingProject?.description ?? ''} name="description" rows={3} /></label>
        </div>
        <div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); setEditingProject(null) }} type="button">Cancel</button><button className="button-primary" type="submit">{editingProject ? 'Save changes' : 'Create project'}</button></div>
      </form>}
      {selectedProject ? (
        <ProjectDetail project={selectedProject} canPlan={canPlan} canManage={canManage} canViewIssues={canViewIssues} onBack={() => setSelectedProject(null)} onEdit={() => openEditProjectForm(selectedProject)} onDelete={() => void deleteProject(selectedProject)} />
      ) : hierarchyTab !== 'projects' ? (
        <section className="panel projects-directory">
          <div className="panel-heading">
            <div><span className="eyebrow">PROJECT HIERARCHY</span><h2>{hierarchyTab === 'developments' ? 'Developments' : hierarchyTab === 'phases' ? 'Development phases' : 'Project categories'}</h2></div>
            {canManage && <button className="button-primary" onClick={() => { setEditingHierarchy(null); setShowHierarchyForm((o) => !o) }} type="button">{showHierarchyForm ? 'Close form' : hierarchyTab === 'developments' ? 'New development' : hierarchyTab === 'phases' ? 'New phase' : 'New category'}</button>}
          </div>
          {showHierarchyForm && canManage && <form className="api-form hierarchy-form" key={editingHierarchy?.id ?? `new-${hierarchyTab}`} onSubmit={saveHierarchyRecord}>
            <div className="api-form-grid">
              {hierarchyTab === 'phases' && <label>Development<select name="development" required defaultValue={editingHierarchy?.development ?? ''}><option value="">Select development</option>{developments.map((d) => <option key={d.id} value={d.id}>{d.code} · {d.name}</option>)}</select></label>}
              <label>Name<input defaultValue={editingHierarchy?.name ?? ''} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingHierarchy))} required maxLength={200} /></label>
              <label>Code<input defaultValue={editingHierarchy?.code ?? ''} name="code" onChange={(e) => markCodeManual(e.currentTarget)} required maxLength={50} /></label>
              {hierarchyTab === 'developments' && <label>Location<input defaultValue={editingHierarchy?.location ?? ''} name="location" maxLength={255} /></label>}
              {hierarchyTab === 'phases' && <><label>Sequence<input name="sequence" required min="1" type="number" defaultValue={editingHierarchy?.sequence ?? 1} /></label><label>Status<select name="status" defaultValue={editingHierarchy?.status ?? 'planned'}><option value="planned">Planned</option><option value="active">Active</option><option value="on_hold">On hold</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label><label>Start date<input defaultValue={editingHierarchy?.start_date ?? ''} name="start_date" type="date" /></label><label>End date<input defaultValue={editingHierarchy?.end_date ?? ''} name="end_date" type="date" /></label></>}
              <label className="api-form-wide">Description<textarea defaultValue={editingHierarchy?.description ?? ''} name="description" rows={2} /></label>
            </div>
            <div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowHierarchyForm(false); setEditingHierarchy(null) }} type="button">Cancel</button><button className="button-primary" type="submit">{editingHierarchy ? 'Save changes' : 'Save record'}</button></div>
          </form>}
          {hierarchyTab === 'developments' ? (
            <div className="hierarchy-grid">
              {developments.length ? developments.map((d) => <article className="hierarchy-card" key={d.id}><span className="eyebrow">{d.code}</span><h3>{d.name}</h3><p>{d.phase_count ? `${d.phase_count} phase(s)` : 'No phases recorded'}</p><div className="row-actions" style={{ marginTop: 10 }}><button className="text-button" onClick={() => setDetailHierarchy({ tab: 'developments', record: d })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingHierarchy(d); setShowHierarchyForm(true); setNotice('') }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteHierarchyRecord('developments', d)} type="button">Delete</button>}</div></article>) : <EmptyState description="Create a development to begin the project hierarchy." icon="projects" title="No developments" />}
            </div>
          ) : hierarchyTab === 'phases' ? (
            <div className="table-scroll">
              {hierarchyPhases.length ? <table className="project-table expanded"><thead><tr><th>Sequence</th><th>Phase</th><th>Status</th><th>Start</th><th>End</th><th>Actions</th></tr></thead><tbody>{hierarchyPhases.map((p) => <tr key={p.id}><td>{p.sequence ?? '—'}</td><td><button className="project-link" onClick={() => setDetailHierarchy({ tab: 'phases', record: p })} type="button">{p.name}</button><div className="project-meta">{p.code}</div></td><td>{p.status?.replaceAll('_', ' ') ?? 'planned'}</td><td>{p.start_date || '—'}</td><td>{p.end_date || '—'}</td><td><div className="row-actions"><button className="text-button" onClick={() => setDetailHierarchy({ tab: 'phases', record: p })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingHierarchy(p); setShowHierarchyForm(true); setNotice('') }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteHierarchyRecord('phases', p)} type="button">Delete</button>}</div></td></tr>)}</tbody></table> : <EmptyState description="Create phases for a development to organize projects." icon="planning" title="No development phases" />}
            </div>
          ) : (
            <div className="hierarchy-grid">
              {categories.length ? categories.map((c) => <article className="hierarchy-card" key={c.id}><span className="eyebrow">{c.code}</span><h3>{c.name}</h3><div className="row-actions" style={{ marginTop: 10 }}><button className="text-button" onClick={() => setDetailHierarchy({ tab: 'categories', record: c })} type="button">View</button>{canManage && <button className="text-button" onClick={() => { setEditingHierarchy(c); setShowHierarchyForm(true); setNotice('') }} type="button">Edit</button>}{canManage && <button className="text-button danger-text" onClick={() => void deleteHierarchyRecord('categories', c)} type="button">Delete</button>}</div></article>) : <EmptyState description="Create configurable categories for project classification." icon="layers" title="No project categories" />}
            </div>
          )}
        </section>
      ) : (
        <section className="panel projects-directory">
          <div className="panel-heading"><div><span className="eyebrow">PROJECT REGISTER</span><h2>{organizationName}</h2></div><span className="record-count">{projects.length} records</span></div>
          {loading ? <p className="api-loading">Loading projects…</p> : filteredProjects.length ? (
            <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Project</th><th>Status</th><th>Priority</th><th>Approved budget</th><th>Planned finish</th><th>Actions</th></tr></thead><tbody>
              {filteredProjects.map((project) => <tr key={project.id}>
                <td><button className="project-link" onClick={() => { setSelectedProject(project); setShowForm(false); setNotice('') }} type="button">{project.name}</button><div className="project-meta">{project.code}{project.location && ` · ${project.location}`}</div></td>
                <td><span className={`status-badge ${project.status}`}>{project.status.replaceAll('_', ' ')}</span></td>
                <td>{project.priority}</td>
                <td>GHS {Number(project.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td>
                <td>{project.planned_completion_date || 'Not set'}</td>
                <td><div className="row-actions">
                  <button className="text-button" onClick={() => setSelectedProject(project)} type="button">Open</button>
                  {canManage && <button className="text-button" onClick={() => openEditProjectForm(project)} type="button">Edit</button>}
                  {canManage && <button className="text-button danger-text" onClick={() => void deleteProject(project)} type="button">Delete</button>}
                </div></td>
              </tr>)}
            </tbody></table></div>
          ) : <EmptyState description="No project records are available in this organization yet." icon="projects" title="No projects found" />}
        </section>
      )}
      <DetailModal
        open={Boolean(detailHierarchy)}
        eyebrow={detailHierarchy?.tab === 'developments' ? 'DEVELOPMENT' : detailHierarchy?.tab === 'phases' ? 'DEVELOPMENT PHASE' : 'PROJECT CATEGORY'}
        title={detailHierarchy?.record.name ?? ''}
        subtitle={detailHierarchy?.record.code ? `Code: ${detailHierarchy.record.code}` : undefined}
        fields={detailHierarchy?.tab === 'developments'
          ? [
            { label: 'Code', value: detailHierarchy.record.code ?? '—' },
            { label: 'Location', value: detailHierarchy.record.location || 'Not set' },
            { label: 'Phases', value: String(detailHierarchy.record.phase_count ?? 0) },
          ]
          : detailHierarchy?.tab === 'phases'
            ? [
              { label: 'Development', value: developments.find((d) => d.id === detailHierarchy.record.development)?.name ?? '—' },
              { label: 'Sequence', value: String(detailHierarchy.record.sequence ?? '—') },
              { label: 'Status', value: (detailHierarchy.record.status ?? 'planned').replaceAll('_', ' ') },
              { label: 'Start date', value: detailHierarchy.record.start_date || 'Not set' },
              { label: 'End date', value: detailHierarchy.record.end_date || 'Not set' },
            ]
            : [{ label: 'Code', value: detailHierarchy?.record.code ?? '—' }]}
        description={detailHierarchy?.record.description ?? ''}
        actions={detailHierarchy && canManage ? (
          <button
            className="button-primary"
            onClick={() => {
              setHierarchyTab(detailHierarchy.tab)
              setEditingHierarchy(detailHierarchy.record)
              setShowHierarchyForm(true)
              setDetailHierarchy(null)
            }}
            type="button"
          >
            Edit
          </button>
        ) : undefined}
        onClose={() => setDetailHierarchy(null)}
      />
    </div>
  )
}

// ─── Project Detail ──────────────────────────────────────────────────────────

function ProjectDetail({ project, canPlan, canManage, canViewIssues, onBack, onEdit, onDelete }: {
  project: Project; canPlan: boolean; canManage: boolean; canViewIssues: boolean
  onBack: () => void; onEdit: () => void; onDelete: () => void
}) {
  const [progress, setProgress] = useState<Record<string, unknown> | null>(null)
  const [schedule, setSchedule] = useState<Record<string, unknown> | null>(null)
  const [risks, setRisks] = useState<Risk[]>([])
  const [risksLoading, setRisksLoading] = useState(false)
  const [workspace, setWorkspace] = useState<WorkspaceRecord | null>(null)
  const [sites, setSites] = useState<SiteRecord[]>([])
  const [selectedSiteId, setSelectedSiteId] = useState('')
  const [editingSite, setEditingSite] = useState<SiteRecord | null>(null)
  const [showSiteForm, setShowSiteForm] = useState(false)
  const [siteLoading, setSiteLoading] = useState(true)
  const [siteSaving, setSiteSaving] = useState(false)
  const [siteNotice, setSiteNotice] = useState('')
  const [detailSite, setDetailSite] = useState<SiteRecord | null>(null)
  const [error, setError] = useState('')

  // Module expansion state
  const [activeModule, setActiveModule] = useState<WorkspaceModule | null>(null)
  // Lazy-loaded module data
  const [team, setTeam] = useState<TeamMember[] | null>(null)
  const [teamLoading, setTeamLoading] = useState(false)
  const [documents, setDocuments] = useState<ProjectDocument[] | null>(null)
  const [docsLoading, setDocsLoading] = useState(false)
  const [activity, setActivity] = useState<ActivityEvent[] | null>(null)
  const [activityLoading, setActivityLoading] = useState(false)

  const loadSites = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await apiList<SiteRecord>(`/api/projects/sites/?project=${encodeURIComponent(project.id)}&page_size=100`, signal)
      const rows = unwrapList(result)
      setSites(rows)
      setSelectedSiteId((cur) => rows.some((s) => s.id === cur) ? cur : (rows.find((s) => s.status === 'active')?.id ?? rows[0]?.id ?? ''))
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause))
    } finally {
      if (!signal?.aborted) setSiteLoading(false)
    }
  }, [project.id])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- Reset before async requests.
    setSiteLoading(true); setRisksLoading(true); setActiveModule(null)
    setTeam(null); setDocuments(null); setActivity(null)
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
    Promise.all(requests)
      .then((results) => {
        setWorkspace(results[0] as WorkspaceRecord)
        if (canPlan) { setProgress(results[1] as Record<string, unknown>); setSchedule(results[2] as Record<string, unknown>) }
      })
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
    if (canViewIssues) {
      apiList<Risk>(`/api/issues/risks/?project=${encodeURIComponent(project.id)}&page_size=100`, controller.signal)
        .then((r) => setRisks(unwrapList(r).filter((x) => x.status !== 'closed')))
        .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
        .finally(() => { if (!controller.signal.aborted) setRisksLoading(false) })
    } else {
      setRisksLoading(false)
    }
    return () => controller.abort()
  }, [project.id, canPlan, canViewIssues, loadSites])

  // Lazy-load team when module is opened
  useEffect(() => {
    if (activeModule !== 'team' || team !== null) return
    setTeamLoading(true)
    const controller = new AbortController()
    apiList<TeamMember>(`/api/projects/team-members/?project=${encodeURIComponent(project.id)}&page_size=100`, controller.signal)
      .then((r) => setTeam(unwrapList(r)))
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
      .finally(() => { if (!controller.signal.aborted) setTeamLoading(false) })
    return () => controller.abort()
  }, [activeModule, team, project.id])

  // Lazy-load documents when module is opened
  useEffect(() => {
    if (activeModule !== 'documents' || documents !== null) return
    setDocsLoading(true)
    const controller = new AbortController()
    apiList<ProjectDocument>(`/api/documents/?project=${encodeURIComponent(project.id)}&page_size=100`, controller.signal)
      .then((r) => setDocuments(unwrapList(r)))
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
      .finally(() => { if (!controller.signal.aborted) setDocsLoading(false) })
    return () => controller.abort()
  }, [activeModule, documents, project.id])

  // Lazy-load activity when module is opened
  useEffect(() => {
    if (activeModule !== 'activity' || activity !== null) return
    setActivityLoading(true)
    const controller = new AbortController()
    apiRequest<{ results?: ActivityEvent[] } | ActivityEvent[]>(`/api/projects/${project.id}/activity/?page_size=25`, { signal: controller.signal })
      .then((r) => setActivity(Array.isArray(r) ? r : ((r as { results?: ActivityEvent[] }).results ?? [])))
      .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) })
      .finally(() => { if (!controller.signal.aborted) setActivityLoading(false) })
    return () => controller.abort()
  }, [activeModule, activity, project.id])

  function toggleModule(key: WorkspaceModule) {
    setActiveModule((cur) => cur === key ? null : key)
  }

  async function saveSite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setSiteSaving(true); setError(''); setSiteNotice('')
    try {
      const saved = await apiRequest<SiteRecord>(editingSite ? `/api/projects/sites/${editingSite.id}/` : '/api/projects/sites/', {
        method: editingSite ? 'PATCH' : 'POST',
        body: JSON.stringify({ ...(!editingSite ? { project: project.id } : {}), name: form.get('name'), code: form.get('code'), description: form.get('description'), location: form.get('location') }),
      })
      setSites((cur) => editingSite ? cur.map((s) => s.id === saved.id ? saved : s) : [...cur, saved].sort((a, b) => a.name.localeCompare(b.name)))
      setSelectedSiteId(saved.id); setShowSiteForm(false); setEditingSite(null)
      setSiteNotice(editingSite ? 'Site details updated.' : 'Site created.')
    } catch (cause) { setError(errorText(cause)) }
    finally { setSiteSaving(false) }
  }

  async function toggleSiteStatus(site: SiteRecord) {
    setError(''); setSiteNotice('')
    try {
      const saved = await apiRequest<SiteRecord>(`/api/projects/sites/${site.id}/`, { method: 'PATCH', body: JSON.stringify({ status: site.status === 'active' ? 'inactive' : 'active' }) })
      setSites((cur) => cur.map((s) => s.id === saved.id ? saved : s))
      if (saved.status === 'inactive' && selectedSiteId === saved.id) setSelectedSiteId(sites.find((s) => s.id !== saved.id && s.status === 'active')?.id ?? '')
      setSiteNotice(saved.status === 'active' ? 'Site reactivated.' : 'Site deactivated.')
    } catch (cause) { setError(errorText(cause)) }
  }

  async function deleteSite(site: SiteRecord) {
    if (!window.confirm(`Delete site "${site.name}" (${site.code})? If operational records reference this site, deactivate it instead.`)) return
    setError(''); setSiteNotice('')
    try {
      await apiDelete(`/api/projects/sites/${site.id}/`)
      setSites((cur) => cur.filter((s) => s.id !== site.id))
      if (selectedSiteId === site.id) setSelectedSiteId(sites.find((s) => s.id !== site.id && s.status === 'active')?.id ?? '')
      setSiteNotice('Site deleted.')
    } catch (cause) { setError(errorText(cause)) }
  }

  const selectedSite = sites.find((s) => s.id === selectedSiteId)
  const today = new Date().toISOString().slice(0, 10)

  const overdueTasks = useMemo(() =>
    ((schedule?.tasks as ScheduleTask[] | undefined) ?? []).filter(
      (t) => t.planned_completion_date !== null && t.planned_completion_date < today && t.status !== 'completed' && t.status !== 'cancelled'
    ), [schedule, today])

  const risksByLevel = useMemo(() => {
    const c: Record<string, number> = { critical: 0, high: 0, medium: 0, low: 0 }
    for (const r of risks) c[r.risk_level] = (c[r.risk_level] ?? 0) + 1
    return c
  }, [risks])

  const topRisks = useMemo(() => [...risks].sort((a, b) => b.risk_score - a.risk_score).slice(0, 5), [risks])

  // Helper: render module inline content
  function renderModuleContent(key: WorkspaceModule) {
    const wps = (schedule?.work_packages as ScheduleWorkPackage[] | undefined) ?? []
    const tasks = (schedule?.tasks as ScheduleTask[] | undefined) ?? []
    const milestones = (schedule?.milestones as ScheduleMilestone[] | undefined) ?? []

    switch (key) {
      case 'overview':
        return <div className="project-facts">
          <span><small>Status</small><span className={`status-badge ${project.status}`}>{project.status.replaceAll('_', ' ')}</span></span>
          <span><small>Priority</small>{project.priority}</span>
          <span><small>Budget</small>GHS {Number(project.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</span>
          <span><small>Start</small>{project.start_date || 'Not set'}</span>
          <span><small>Target completion</small>{project.planned_completion_date || 'Not set'}</span>
          <span><small>Location</small>{project.location || 'Not set'}</span>
          {canPlan && progress && <><span><small>Task progress</small>{String(progress.progress_percent ?? 0)}%</span><span><small>Tasks complete</small>{String(progress.completed_task_count ?? 0)} / {String(progress.task_count ?? 0)}</span><span><small>Milestones achieved</small>{String(progress.achieved_milestone_count ?? 0)} / {String(progress.milestone_count ?? 0)}</span><span><small>Overdue tasks</small><span className={overdueTasks.length > 0 ? 'status-badge at_risk' : ''}>{overdueTasks.length}</span></span></>}
        </div>

      case 'work_breakdown':
        if (!canPlan) return <p className="api-loading">Planning access required.</p>
        if (!schedule) return <p className="api-loading">Loading…</p>
        return wps.length ? (
          <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Seq</th><th>Work package</th><th>Status</th><th>Start</th><th>Target completion</th><th>Budget weight</th></tr></thead><tbody>
            {wps.map((wp) => <tr key={wp.id}><td>{wp.sequence}</td><td>{wp.name}<div className="project-meta">{wp.code}</div></td><td><span className={`status-badge ${wp.status}`}>{wp.status.replaceAll('_', ' ')}</span></td><td>{wp.start_date || '—'}</td><td>{wp.planned_completion_date || '—'}</td><td>{wp.weight ? `${wp.weight}%` : '—'}</td></tr>)}
          </tbody></table></div>
        ) : <p className="api-loading">No work packages defined for this project.</p>

      case 'tasks':
        if (!canPlan) return <p className="api-loading">Planning access required.</p>
        if (!schedule) return <p className="api-loading">Loading…</p>
        return tasks.length ? (
          <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Task</th><th>Work package</th><th>Priority</th><th>Progress</th><th>Status</th><th>Target</th></tr></thead><tbody>
            {tasks.map((t) => <tr key={t.id}><td>{t.name}<div className="project-meta">{t.code}</div></td><td>{wps.find((wp) => wp.id === t.work_package_id)?.name ?? '—'}</td><td>{t.priority}</td><td>{t.progress_percent}%</td><td><span className={`status-badge ${t.status}`}>{t.status.replaceAll('_', ' ')}</span></td><td className={t.planned_completion_date && t.planned_completion_date < today && t.status !== 'completed' ? 'overdue-cell' : ''}>{t.planned_completion_date || '—'}</td></tr>)}
          </tbody></table></div>
        ) : <p className="api-loading">No tasks defined for this project.</p>

      case 'schedule':
        if (!canPlan) return <p className="api-loading">Planning access required.</p>
        if (!schedule) return <p className="api-loading">Loading…</p>
        return <>
          <div className="project-facts">
            <span><small>Work packages</small>{wps.length}</span>
            <span><small>Tasks</small>{tasks.length}</span>
            <span><small>Milestones</small>{milestones.length}</span>
            <span><small>Schedule condition</small><span className={`schedule-condition-${String(schedule.schedule_condition ?? 'unknown')}`}>{String(schedule.schedule_condition ?? 'unknown').replaceAll('_', ' ')}</span></span>
            <span><small>Overdue tasks</small><span className={overdueTasks.length > 0 ? 'status-badge at_risk' : ''}>{overdueTasks.length}</span></span>
          </div>
          <div className="schedule-list">
            {tasks.map((t) => {
              const isOverdue = t.planned_completion_date !== null && t.planned_completion_date < today && t.status !== 'completed' && t.status !== 'cancelled'
              return <article className={`schedule-row${isOverdue ? ' overdue' : ''}`} key={t.id}>
                <div className="schedule-task">
                  <span className="eyebrow">{wps.find((wp) => wp.id === t.work_package_id)?.name ?? 'Work package'}</span>
                  <strong>{t.name}</strong>
                  <small>{t.code} · {t.status.replaceAll('_', ' ')}{isOverdue ? ' · OVERDUE' : ''}</small>
                </div>
                <div className="schedule-progress"><div className="progress-track"><span style={{ width: `${t.progress_percent}%` }} /></div><strong>{t.progress_percent}%</strong></div>
                <div className="schedule-date"><span>{t.planned_completion_date ?? 'No target'}{isOverdue ? ' ⚠' : ''}</span></div>
              </article>
            })}
            {!tasks.length && <EmptyState description="Add tasks in the Planning module to build the schedule." icon="planning" title="No scheduled tasks" />}
          </div>
          {milestones.length > 0 && <div className="schedule-milestones"><span className="eyebrow">MILESTONES</span>{milestones.map((m) => <article key={m.id}><span className={`status-badge ${m.status}`}>{m.status.replaceAll('_', ' ')}</span><strong>{m.name}</strong><small>{m.target_date ?? '—'}</small></article>)}</div>}
        </>

      case 'team':
        if (teamLoading) return <p className="api-loading">Loading team…</p>
        if (!team) return <p className="api-loading">No data.</p>
        return team.length ? (
          <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Role</th><th>Status</th><th>Start</th><th>End</th></tr></thead><tbody>
            {team.map((m) => <tr key={m.id}><td>{m.role_title || '—'}</td><td><span className={`status-badge ${m.status}`}>{m.status}</span></td><td>{m.start_date || '—'}</td><td>{m.end_date || '—'}</td></tr>)}
          </tbody></table></div>
        ) : <p className="api-loading">No team members assigned to this project.</p>

      case 'documents':
        if (docsLoading) return <p className="api-loading">Loading documents…</p>
        if (!documents) return <p className="api-loading">No data.</p>
        return documents.length ? (
          <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Title</th><th>Category</th><th>Version</th><th>Uploaded</th></tr></thead><tbody>
            {documents.map((d) => <tr key={d.id}><td>{d.title}<div className="project-meta">{d.description || ''}</div></td><td>{d.category_name || '—'}</td><td>v{d.latest_version}</td><td>{new Date(d.created_at).toLocaleDateString()}</td></tr>)}
          </tbody></table></div>
        ) : <p className="api-loading">No documents uploaded for this project. Upload documents in the Documents module.</p>

      case 'activity':
        if (activityLoading) return <p className="api-loading">Loading activity…</p>
        if (!activity) return <p className="api-loading">No data.</p>
        return activity.length ? (
          <div className="bsk-timeline">
            {activity.map((e) => (
              <TimelineItem
                badgeLabel={e.action}
                badgeTone={e.action === 'CREATE' || e.action === 'APPROVE' ? 'success' : e.action === 'DELETE' ? 'danger' : 'info'}
                description={e.summary || 'Operational record updated'}
                icon="activity"
                key={e.id}
                timestamp={`${new Date(e.created_at).toLocaleString()} · ${e.actor || 'System'} · ${e.entity_type}`}
                title={`${e.entity_type} · ${e.action}`}
              />
            ))}
          </div>
        ) : <EmptyState icon="activity" title="No project activity yet" description="Events will appear here as work, reports, and approvals are recorded." />

      default:
        return null
    }
  }

  // ─── Render ───────────────────────────────────────────────────────────────

  return <section className="panel project-detail">
    <div className="panel-heading">
      <div><span className="eyebrow">{project.code}</span><h2>{project.name}</h2></div>
      <div className="row-actions">
        {canManage && <button className="button-secondary" onClick={onEdit} type="button">Edit project</button>}
        {canManage && <button className="button-secondary danger-text" onClick={onDelete} type="button">Delete</button>}
        <button className="button-secondary" onClick={onBack} type="button">Back to projects</button>
      </div>
    </div>
    <p>{project.description || 'No project description provided.'}</p>
    {project.objectives && <p><strong>Objectives:</strong> {project.objectives}</p>}
    <div className="project-facts">
      <span><small>Status</small>{project.status.replaceAll('_', ' ')}</span>
      <span><small>Priority</small>{project.priority}</span>
      <span><small>Approved budget</small>GHS {Number(project.approved_budget).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</span>
      <span><small>Timeline</small>{project.start_date || 'Not set'} – {project.planned_completion_date || 'Not set'}</span>
    </div>
    {error && <div className="api-alert" role="alert">{error}</div>}
    {/* Schedule condition banner — shown when at_risk or delayed */}
    {canPlan && progress && (progress.schedule_condition === 'at_risk' || progress.schedule_condition === 'delayed') && (
      <div className="api-alert schedule-condition-banner" role="status">
        <strong>Schedule {String(progress.schedule_condition).replaceAll('_', ' ').toUpperCase()}</strong>
        {' — '}
        {progress.schedule_condition === 'delayed'
          ? 'One or more tasks or milestones have passed their planned dates.'
          : overdueTasks.length > 0
            ? `${overdueTasks.length} task${overdueTasks.length > 1 ? 's are' : ' is'} past the planned completion date.`
            : 'A milestone is approaching its target date without being achieved.'}
        {' Open the Schedule or Tasks module for details.'}
      </div>
    )}
    {workspace?.hierarchy && <div className="workspace-hierarchy">
      <div><span className="eyebrow">DEVELOPMENT</span><strong>{workspace.hierarchy.development.name}</strong><small>{workspace.hierarchy.development.code}</small></div>
      <span className="hierarchy-arrow">→</span>
      <div><span className="eyebrow">PHASE {workspace.hierarchy.development_phase.sequence ?? ''}</span><strong>{workspace.hierarchy.development_phase.name}</strong><small>{workspace.hierarchy.development_phase.code}</small></div>
      <span className="hierarchy-arrow">→</span>
      <div><span className="eyebrow">PROJECT</span><strong>{project.name}</strong><small>{project.code}</small></div>
    </div>}

    {/* Module cards — now clickable */}
    {workspace?.modules && <div className="workspace-module-grid">
      {workspace.modules.map((mod) => {
        const isOpen = activeModule === mod.key
        return <article
          className={`workspace-module-card${mod.enabled ? '' : ' disabled'}${isOpen ? ' active' : ''}`}
          key={mod.key}
          onClick={() => mod.enabled ? toggleModule(mod.key as WorkspaceModule) : undefined}
          style={mod.enabled ? { cursor: 'pointer' } : undefined}
          aria-expanded={mod.enabled ? isOpen : undefined}
        >
          <span className="eyebrow">{mod.enabled ? (isOpen ? 'OPEN ▲' : 'CLICK TO OPEN ▼') : 'ACCESS REQUIRED'}</span>
          <strong>{mod.label}</strong>
        </article>
      })}
    </div>}

    {/* Active module inline panel */}
    {activeModule && workspace?.modules?.find((m) => m.key === activeModule)?.enabled && (
      <section className="panel projects-directory module-inline-panel" aria-label={`${activeModule} module`}>
        <div className="panel-heading">
          <div>
            <span className="eyebrow">PROJECT MODULE</span>
            <h3>{workspace.modules.find((m) => m.key === activeModule)?.label ?? activeModule}</h3>
          </div>
          <button className="button-secondary" onClick={() => setActiveModule(null)} type="button">Close</button>
        </div>
        {renderModuleContent(activeModule)}
      </section>
    )}

    {/* Planning summary stats (shown when no module is open or overview is open) */}
    {canPlan && (!activeModule || activeModule === 'overview') && (
      <div className="project-facts">
        <span><small>Task progress</small>{progress ? `${progress.progress_percent ?? 0}%` : 'Loading…'}</span>
        <span><small>Tasks complete</small>{progress ? `${progress.completed_task_count ?? 0} / ${progress.task_count ?? 0}` : 'Loading…'}</span>
        <span><small>Milestones</small>{progress ? `${progress.achieved_milestone_count ?? 0} / ${progress.milestone_count ?? 0} achieved` : 'Loading…'}</span>
        <span><small>Overdue tasks</small><span className={overdueTasks.length > 0 ? 'status-badge at_risk' : ''}>{schedule ? String(overdueTasks.length) : 'Loading…'}</span></span>
        <span><small>Schedule items</small>{schedule ? String((schedule.tasks as unknown[] | undefined)?.length ?? 0) : 'Loading…'}</span>
      </div>
    )}

    {/* Open risks summary */}
    {canViewIssues && (!activeModule || activeModule === 'overview') && (
      <section aria-labelledby="project-risks-title" className="projects-directory">
        <div className="panel-heading">
          <div><span className="eyebrow">RISK REGISTER</span><h3 id="project-risks-title">Open risks</h3></div>
          {!risksLoading && <span className="record-count">{risks.length} open</span>}
        </div>
        {risksLoading ? <p className="api-loading">Loading risks…</p> : risks.length === 0 ? (
          <p className="api-loading">No open risks recorded for this project.</p>
        ) : <>
          <div className="project-facts">
            {risksByLevel.critical > 0 && <span><small>Critical</small><span className="status-badge at_risk">{risksByLevel.critical}</span></span>}
            {risksByLevel.high > 0 && <span><small>High</small><span className="status-badge in_progress">{risksByLevel.high}</span></span>}
            {risksByLevel.medium > 0 && <span><small>Medium</small><span className="status-badge planning">{risksByLevel.medium}</span></span>}
            {risksByLevel.low > 0 && <span><small>Low</small><span className="status-badge completed">{risksByLevel.low}</span></span>}
          </div>
          <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Risk</th><th>Category</th><th>Level</th><th>Score</th><th>Status</th><th>Due</th></tr></thead><tbody>
            {topRisks.map((r) => <tr key={r.id}>
              <td>{r.title}</td>
              <td>{r.category.replaceAll('_', ' ')}</td>
              <td><span className={`status-badge ${r.risk_level === 'critical' ? 'at_risk' : r.risk_level === 'high' ? 'in_progress' : r.risk_level === 'medium' ? 'planning' : 'completed'}`}>{r.risk_level}</span></td>
              <td>{r.risk_score}</td>
              <td>{r.status.replaceAll('_', ' ')}</td>
              <td>{r.due_date || '—'}</td>
            </tr>)}
          </tbody></table></div>
          {risks.length > 5 && <p className="api-loading">Showing top 5 of {risks.length} open risks. View all in Issues &amp; Risks.</p>}
        </>}
      </section>
    )}

    {/* Sites section */}
    <section aria-labelledby="project-sites-title" className="projects-directory">
      <div className="panel-heading">
        <div><span className="eyebrow">PROJECT WORK AREAS</span><h3 id="project-sites-title">Sites</h3></div>
        {canManage && <button className="button-primary" onClick={() => { setEditingSite(null); setShowSiteForm((o) => !o); setSiteNotice('') }} type="button">{showSiteForm ? 'Close form' : 'Add site'}</button>}
      </div>
      {siteNotice && <div className="api-notice" role="status">{siteNotice}</div>}
      {showSiteForm && canManage && <form className="api-form" onSubmit={saveSite}>
        <div className="api-form-grid">
          <label>Site name<input key={`site-name-${editingSite?.id ?? 'new'}`} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingSite))} required maxLength={200} defaultValue={editingSite?.name ?? ''} /></label>
          <label>Site code<input key={`site-code-${editingSite?.id ?? 'new'}`} name="code" onChange={(e) => markCodeManual(e.currentTarget)} required maxLength={50} defaultValue={editingSite?.code ?? ''} /></label>
          <label className="api-form-wide">Location description<input key={`site-location-${editingSite?.id ?? 'new'}`} name="location" maxLength={255} defaultValue={editingSite?.location ?? ''} /></label>
          <label className="api-form-wide">Description<textarea key={`site-desc-${editingSite?.id ?? 'new'}`} name="description" rows={2} defaultValue={editingSite?.description ?? ''} /></label>
        </div>
        <div className="api-form-actions">
          <button className="button-secondary" onClick={() => { setShowSiteForm(false); setEditingSite(null) }} type="button">Cancel</button>
          <button className="button-primary" disabled={siteSaving} type="submit">{siteSaving ? 'Saving…' : editingSite ? 'Save site' : 'Create site'}</button>
        </div>
      </form>}
      {siteLoading ? <p className="api-loading">Loading sites…</p> : sites.length ? <>
        <label className="filter-control">Selected site
          <select aria-label="Select project site" onChange={(e) => setSelectedSiteId(e.target.value)} value={selectedSiteId}>
            <option value="">Select a site</option>
            {sites.map((s) => <option disabled={s.status === 'inactive'} key={s.id} value={s.id}>{s.code} · {s.name}{s.status === 'inactive' ? ' (inactive)' : ''}</option>)}
          </select>
        </label>
        {selectedSite && <div className="project-facts"><span><small>Site</small>{selectedSite.name}</span><span><small>Code</small>{selectedSite.code}</span><span><small>Status</small>{selectedSite.status}</span><span><small>Location</small>{selectedSite.location || 'Not set'}</span></div>}
        <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Site</th><th>Location</th><th>Status</th><th>Updated</th><th>Actions</th></tr></thead><tbody>
          {sites.map((s) => <tr key={s.id}>
            <td><button className="project-link" onClick={() => setDetailSite(s)} type="button">{s.name}</button><div className="project-meta">{s.code}</div></td>
            <td>{s.location || '—'}</td>
            <td><span className={`status-badge ${s.status}`}>{s.status}</span></td>
            <td>{new Date(s.updated_at).toLocaleDateString()}</td>
            <td><div className="row-actions">
              <button className="text-button" onClick={() => setDetailSite(s)} type="button">View</button>
              {canManage && <button className="text-button" onClick={() => { setEditingSite(s); setShowSiteForm(true); setSiteNotice('') }} type="button">Edit</button>}
              {canManage && <button className="text-button" onClick={() => void toggleSiteStatus(s)} type="button">{s.status === 'active' ? 'Deactivate' : 'Reactivate'}</button>}
              {canManage && <button className="text-button danger-text" onClick={() => void deleteSite(s)} type="button">Delete</button>}
            </div></td>
          </tr>)}
        </tbody></table></div>
      </> : <EmptyState description={canManage ? 'Add verified work areas to this project. Existing project records remain available without a site assignment.' : 'No sites have been configured for this project yet.'} icon="site" title="No sites configured" />}
    </section>
    <DetailModal
      open={Boolean(detailSite)}
      eyebrow="PROJECT SITE"
      title={detailSite?.name ?? ''}
      subtitle={detailSite ? `Code: ${detailSite.code}` : undefined}
      fields={detailSite ? [
        { label: 'Project', value: project.name },
        { label: 'Status', value: <span className={`status-badge ${detailSite.status}`}>{detailSite.status}</span> },
        { label: 'Location', value: detailSite.location || 'Not set' },
        { label: 'Updated', value: new Date(detailSite.updated_at).toLocaleDateString() },
      ] : []}
      description={detailSite?.description ?? ''}
      actions={detailSite && canManage ? (
        <button
          className="button-primary"
          onClick={() => {
            setEditingSite(detailSite)
            setShowSiteForm(true)
            setDetailSite(null)
          }}
          type="button"
        >
          Edit site
        </button>
      ) : undefined}
      onClose={() => setDetailSite(null)}
    />
  </section>
}
