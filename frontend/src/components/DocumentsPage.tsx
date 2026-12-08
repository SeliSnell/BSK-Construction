import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDownload, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Category = { id: string; name: string; organization: string; description: string }
type WorkPackage = { id: string; project: string; name: string; code: string }
type Task = { id: string; project: string; work_package: string; name: string; code: string }
type DocumentRecord = { id: string; project: string; category: string; category_name: string; work_package: string | null; task: string | null; title: string; description: string; latest_version: number; created_at: string; updated_at: string }
type Version = { id: string; version_number: number; file_name: string; file_extension: string; file_size: number; change_notes: string; created_at: string }

function errorText(cause: unknown) { return cause instanceof ApiError ? cause.message : 'The document request could not be completed.' }
function formatSize(bytes: number) { return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB` }

export function DocumentsPage({ projects, organizationId, canManage }: { projects: Project[]; organizationId: string; canManage: boolean }) {
  const [categories, setCategories] = useState<Category[]>([])
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [packages, setPackages] = useState<WorkPackage[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [expandedId, setExpandedId] = useState('')
  const [versionsByDocument, setVersionsByDocument] = useState<Record<string, Version[]>>({})
  const [formProjectId, setFormProjectId] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const [categoryResult, documentResults, packageResults, taskResults] = await Promise.all([
        apiList<Category>(`/api/documents/categories/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
        Promise.all(projects.map(async (project) => unwrapList(await apiList<DocumentRecord>(`/api/documents/?project=${encodeURIComponent(project.id)}&page_size=100`, signal)))),
        Promise.all(projects.map(async (project) => unwrapList(await apiList<WorkPackage>(`/api/projects/work-packages/?project=${encodeURIComponent(project.id)}&page_size=100`, signal).catch(() => [])))),
        Promise.all(projects.map(async (project) => unwrapList(await apiList<Task>(`/api/projects/tasks/?project=${encodeURIComponent(project.id)}&page_size=100`, signal).catch(() => [])))),
      ])
      setCategories(unwrapList(categoryResult)); setDocuments(documentResults.flat())
      setPackages(packageResults.flat()); setTasks(taskResults.flat()); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projects])

  useEffect(() => { if (!selectedProjectId && projects.length) setSelectedProjectId(projects[0].id) }, [projects, selectedProjectId])
  useEffect(() => { if (!formProjectId && projects.length) setFormProjectId(projects[0].id) }, [projects, formProjectId])
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    if (!form.get('work_package')) form.set('work_package', '')
    if (!form.get('task')) form.set('task', '')
    try {
      await apiRequest('/api/documents/', { method: 'POST', body: form })
      setShowForm(false); setNotice('Document uploaded as version 1.'); await reload()
    } catch (cause) { setError(errorText(cause)) }
    finally { setSaving(false) }
  }

  async function loadVersions(document: DocumentRecord) {
    if (expandedId === document.id) { setExpandedId(''); return }
    setExpandedId(document.id); setError('')
    if (versionsByDocument[document.id]) return
    try {
      const result = await apiList<Version>(`/api/documents/${document.id}/versions/?page_size=100`)
      setVersionsByDocument((current) => ({ ...current, [document.id]: unwrapList(result) }))
    } catch (cause) { setError(errorText(cause)) }
  }

  async function uploadVersion(document: DocumentRecord, event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    try {
      const version = await apiRequest<Version>(`/api/documents/${document.id}/versions/`, { method: 'POST', body: form })
      setVersionsByDocument((current) => ({ ...current, [document.id]: [version, ...(current[document.id] ?? [])] }))
      setNotice(`Uploaded ${version.file_name} as version ${version.version_number}.`); await reload()
    } catch (cause) { setError(errorText(cause)) }
    finally { setSaving(false) }
  }

  async function downloadVersion(document: DocumentRecord, version: Version) {
    try {
      const blob = await apiDownload(`/api/documents/${document.id}/versions/${version.id}/download/`)
      const url = URL.createObjectURL(blob); const anchor = window.document.createElement('a')
      anchor.href = url; anchor.download = version.file_name; anchor.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) { setError(errorText(cause)) }
  }

  const projectLabel = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const filteredDocuments = documents.filter((document) => selectedProjectId === 'all' || document.project === selectedProjectId)
  const projectPackages = packages.filter((item) => item.project === formProjectId)
  const projectTasks = tasks.filter((item) => item.project === formProjectId)

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">PROJECT RECORDS</span><h1>Documents</h1><p>Browse project documents, inspect immutable versions, and upload new records.</p></div>{canManage && <button className="button-primary" onClick={() => setShowForm((value) => !value)} type="button">{showForm ? 'Close form' : 'Upload document'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    {showForm && canManage && <form className="panel api-form" onSubmit={(event) => void submit(event)}><div className="api-form-grid">
      <label>Project<select name="project" onChange={(event) => setFormProjectId(event.target.value)} required value={formProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
      <label>Category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.filter((category) => category.organization === organizationId).map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>
      <label>Document title<input maxLength={200} name="title" required /></label>
      <label>File<input accept=".pdf,.jpg,.jpeg,.png,.webp" name="file" required type="file" /></label>
      <label>Work package<select name="work_package" defaultValue=""><option value="">No work package</option>{projectPackages.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
      <label>Task<select name="task" defaultValue=""><option value="">No task</option>{projectTasks.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
      <label className="api-form-wide">Description<textarea name="description" rows={2} /></label>
      <label className="api-form-wide">Version notes<textarea name="change_notes" rows={2} /></label>
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving || !projects.length || !categories.length} type="submit">{saving ? 'Uploading…' : 'Upload version 1'}</button></div></form>}
    <section className="panel governance-toolbar"><label className="filter-control">Project<select aria-label="Filter documents by project" onChange={(event) => setSelectedProjectId(event.target.value)} value={selectedProjectId}><option value="all">All assigned projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label></section>
    <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">DOCUMENT REGISTER</span><h2>Project documents</h2></div><span className="record-count">{filteredDocuments.length} records</span></div>
      {loading ? <p className="api-loading">Loading documents…</p> : filteredDocuments.length ? <div className="governance-record-list">{filteredDocuments.map((document) => <article className="governance-record" key={document.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectLabel(document.project)} · {document.category_name}</span><h3>{document.title}</h3></div><button aria-expanded={expandedId === document.id} className="text-button" onClick={() => void loadVersions(document)} type="button">{expandedId === document.id ? 'Hide versions' : `Versions (${document.latest_version})`}</button></div><p>{document.description || 'No description provided.'}</p>{expandedId === document.id && <div className="document-version-list">{(versionsByDocument[document.id] ?? []).map((version) => <div className="document-version-row" key={version.id}><div><strong>Version {version.version_number} · {version.file_name}</strong><span>{formatSize(version.file_size)} · {new Date(version.created_at).toLocaleDateString()} {version.change_notes && `· ${version.change_notes}`}</span></div><button className="text-button" onClick={() => void downloadVersion(document, version)} type="button">Download</button></div>)}{canManage && <form className="document-version-upload" onSubmit={(event) => void uploadVersion(document, event)}><label>Upload a new version<input accept=".pdf,.jpg,.jpeg,.png,.webp" name="file" required type="file" /></label><label>Change notes<input name="change_notes" /></label><button className="button-secondary" disabled={saving} type="submit">{saving ? 'Uploading…' : 'Add version'}</button></form>}</div>}</article>)}</div> : <EmptyState description={canManage ? 'Upload a project document to create a versioned record.' : 'Documents shared with your assigned projects will appear here.'} icon="documents" title="No documents in this scope" />}
    </section>
  </div>
}
