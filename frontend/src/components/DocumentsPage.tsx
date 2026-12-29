import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDownload, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Category = { id: string; name: string; organization: string; description: string }
type WorkPackage = { id: string; project: string; name: string; code: string }
type Task = { id: string; project: string; work_package: string; name: string; code: string }
type DocumentRecord = { id: string; project: string; project_development_id: string; category: string; category_name: string; work_package: string | null; task: string | null; title: string; description: string; latest_version: number; created_at: string; updated_at: string }
type Version = { id: string; version_number: number; file_name: string; file_extension: string; file_size: number; change_notes: string; created_at: string }
type Relationship = { id: string; name: string; scope: string; project: string | null; development: string | null; status: string; effective_from: string; effective_until: string | null }
type Grant = { relationship: string; content_category: string; status: string; effective_from: string; effective_until: string | null }
type Disclosure = { id: string; document_version: string; document_id: string; document_title: string; version_number: number; file_name: string; project_id: string; project_name: string; project_code: string; status: 'draft' | 'published' | 'withdrawn'; audience_relationships: string[]; audience_groups: string[]; audience_names: string[]; published_recipient_names: string[]; is_current: boolean; can_approve: boolean; can_withdraw: boolean }

function errorText(cause: unknown) { return cause instanceof ApiError ? cause.message : 'The document request could not be completed.' }
function formatSize(bytes: number) { return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB` }

export function DocumentsPage({ projects, organizationId, canViewDocuments, canManageDocuments, canManageDisclosures, canRequestDisclosures, activeProjectId }: { projects: Project[]; organizationId: string; canViewDocuments: boolean; canManageDocuments: boolean; canManageDisclosures: boolean; canRequestDisclosures: boolean; activeProjectId?: string }) {
  const [categories, setCategories] = useState<Category[]>([])
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [packages, setPackages] = useState<WorkPackage[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [relationships, setRelationships] = useState<Relationship[]>([])
  const [documentGrants, setDocumentGrants] = useState<Grant[]>([])
  const [disclosures, setDisclosures] = useState<Disclosure[]>([])
  const [selectedRecipients, setSelectedRecipients] = useState<Record<string, string[]>>({})
  const [selectedProjectId, setSelectedProjectId] = useState(activeProjectId ?? '')
  const [showForm, setShowForm] = useState(false)
  const [expandedId, setExpandedId] = useState('')
  const [versionsByDocument, setVersionsByDocument] = useState<Record<string, Version[]>>({})
  const [formProjectId, setFormProjectId] = useState(activeProjectId ?? '')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const [
        categoryResult,
        documentResults,
        packageResults,
        taskResults,
        relationshipResult,
        grantResult,
        disclosureResult,
      ] = await Promise.all([
        canManageDocuments ? apiList<Category>(`/api/documents/categories/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal) : Promise.resolve(null),
        canViewDocuments ? Promise.all(projects.map(async (project) => unwrapList(await apiList<DocumentRecord>(`/api/documents/?project=${encodeURIComponent(project.id)}&page_size=100`, signal)))) : Promise.resolve([]),
        canManageDocuments ? Promise.all(projects.map(async (project) => unwrapList(await apiList<WorkPackage>(`/api/projects/work-packages/?project=${encodeURIComponent(project.id)}&page_size=100`, signal).catch(() => [])))) : Promise.resolve([]),
        canManageDocuments ? Promise.all(projects.map(async (project) => unwrapList(await apiList<Task>(`/api/projects/tasks/?project=${encodeURIComponent(project.id)}&page_size=100`, signal).catch(() => [])))) : Promise.resolve([]),
        canRequestDisclosures ? apiList<Relationship>(`/api/investor-relations/relationships/?organization=${encodeURIComponent(organizationId)}&page_size=200`, signal) : Promise.resolve(null),
        canRequestDisclosures ? apiList<Grant>(`/api/investor-relations/grants/?page_size=200`, signal) : Promise.resolve(null),
        canManageDisclosures ? apiList<Disclosure>(`/api/investor-relations/management/document-disclosures/?page_size=200`, signal) : Promise.resolve(null),
      ])
      setCategories(categoryResult ? unwrapList(categoryResult) : [])
      setDocuments(documentResults.flat())
      setPackages(packageResults.flat()); setTasks(taskResults.flat())
      setRelationships(relationshipResult ? unwrapList(relationshipResult) : [])
      setDocumentGrants(grantResult ? unwrapList(grantResult) : [])
      setDisclosures(disclosureResult ? unwrapList(disclosureResult) : [])
      setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [canManageDisclosures, canManageDocuments, canRequestDisclosures, canViewDocuments, organizationId, projects])

  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) {
      setSelectedProjectId(activeProjectId)
      setFormProjectId(activeProjectId)
    } else if (!selectedProjectId && projects.length) setSelectedProjectId(projects[0].id)
  }, [activeProjectId, projects, selectedProjectId])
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

  function eligibleRelationships(document: DocumentRecord) {
    const today = new Date().toISOString().slice(0, 10)
    return relationships.filter((relationship) => {
      const relationshipActive = relationship.status === 'active'
        && relationship.effective_from <= today
        && (!relationship.effective_until || relationship.effective_until >= today)
      const matchesProject = relationship.scope === 'project'
        ? relationship.project === document.project
        : relationship.scope === 'development'
          ? relationship.development === document.project_development_id
          : false
      const hasDocumentGrant = documentGrants.some((grant) =>
        grant.relationship === relationship.id
        && grant.content_category === 'documents'
        && grant.status === 'active'
        && grant.effective_from <= today
        && (!grant.effective_until || grant.effective_until >= today)
      )
      return relationshipActive && matchesProject && hasDocumentGrant
    })
  }

  function toggleRecipient(documentId: string, relationshipId: string) {
    setSelectedRecipients((current) => {
      const selected = current[documentId] ?? []
      return {
        ...current,
        [documentId]: selected.includes(relationshipId)
          ? selected.filter((id) => id !== relationshipId)
          : [...selected, relationshipId],
      }
    })
  }

  async function requestDisclosure(document: DocumentRecord) {
    const version = versionsByDocument[document.id]?.find(
      (item) => item.version_number === document.latest_version,
    )
    const recipients = selectedRecipients[document.id] ?? []
    if (!version || !recipients.length) {
      setError('Load the latest version and select at least one active, document-authorized relationship.')
      return
    }
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest('/api/investor-relations/management/document-disclosures/', {
        method: 'POST',
        body: JSON.stringify({
          document_version: version.id,
          audience_relationships: recipients,
        }),
      })
      setSelectedRecipients((current) => ({ ...current, [document.id]: [] }))
      setNotice('Document submitted for independent investor approval.')
      await reload()
    } catch (cause) { setError(errorText(cause)) }
    finally { setSaving(false) }
  }

  async function approveDisclosure(disclosure: Disclosure) {
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest(`/api/investor-relations/management/document-disclosures/${disclosure.id}/approve/`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
      setNotice('Document version approved for the selected investor relationships.')
      await reload()
    } catch (cause) { setError(errorText(cause)) }
    finally { setSaving(false) }
  }

  async function withdrawDisclosure(disclosure: Disclosure) {
    const reason = window.prompt('Why is this document being withdrawn from investor access?')
    if (!reason?.trim()) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiRequest(`/api/investor-relations/management/document-disclosures/${disclosure.id}/withdraw/`, {
        method: 'POST',
        body: JSON.stringify({ reason }),
      })
      setNotice('Document access withdrawn for all published recipients.')
      await reload()
    } catch (cause) { setError(errorText(cause)) }
    finally { setSaving(false) }
  }

  const projectLabel = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const filteredDocuments = documents.filter((document) => selectedProjectId === 'all' || document.project === selectedProjectId)
  const projectPackages = packages.filter((item) => item.project === formProjectId)
  const projectTasks = tasks.filter((item) => item.project === formProjectId)

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">PROJECT RECORDS</span><h1>Documents</h1><p>Browse project records and review the specific versions approved for investor access.</p></div>{canManageDocuments && <button className="button-primary" onClick={() => setShowForm((value) => !value)} type="button">{showForm ? 'Close form' : 'Upload document'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    {showForm && canManageDocuments && <form className="panel api-form" onSubmit={(event) => void submit(event)}><div className="api-form-grid">
      <label>Project<select name="project" onChange={(event) => setFormProjectId(event.target.value)} required value={formProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
      <label>Category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.filter((category) => category.organization === organizationId).map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>
      <label>Document title<input maxLength={200} name="title" required /></label>
      <label>File<input accept=".pdf,.jpg,.jpeg,.png,.webp" name="file" required type="file" /></label>
      <label>Work package<select name="work_package" defaultValue=""><option value="">No work package</option>{projectPackages.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
      <label>Task<select name="task" defaultValue=""><option value="">No task</option>{projectTasks.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
      <label className="api-form-wide">Description<textarea name="description" rows={2} /></label>
      <label className="api-form-wide">Version notes<textarea name="change_notes" rows={2} /></label>
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving || !projects.length || !categories.length} type="submit">{saving ? 'Uploading…' : 'Upload version 1'}</button></div></form>}
    {canManageDisclosures && <section className="panel investor-document-disclosure-queue">
      <div className="panel-heading"><div><span className="eyebrow">CONTROLLED DISCLOSURE</span><h2>Investor document approvals</h2></div><span className="record-count">{disclosures.length} requests</span></div>
      {loading ? <p className="api-loading">Loading disclosure requests…</p> : disclosures.length ? <div className="investor-document-disclosure-list">
        {disclosures.map((disclosure) => <article className="investor-document-disclosure" key={disclosure.id}>
          <div><span className="eyebrow">{disclosure.project_code} · {disclosure.project_name} · version {disclosure.version_number}</span><h3>{disclosure.document_title}</h3><p>{disclosure.file_name} · {disclosure.status}{disclosure.status === 'published' && !disclosure.is_current ? ' · outdated source, hidden from investors' : ''}</p>
            <small>{disclosure.status === 'published' ? 'Published to' : 'Selected audience'}: {(disclosure.status === 'published' ? disclosure.published_recipient_names : disclosure.audience_names).join(', ') || 'No valid recipients'}</small>
          </div>
          <div className="investor-document-disclosure-actions">
            {disclosure.can_approve && <button className="button-primary" disabled={saving} onClick={() => void approveDisclosure(disclosure)} type="button">{disclosure.status === 'published' ? 'Re-approve' : 'Approve for investors'}</button>}
            {disclosure.can_withdraw && <button className="button-secondary" disabled={saving} onClick={() => void withdrawDisclosure(disclosure)} type="button">Withdraw access</button>}
          </div>
        </article>)}
      </div> : <EmptyState description="Document versions appear here when someone requests investor publication." icon="documents" title="No disclosure requests" />}
    </section>}
    {canViewDocuments && <>
      <section className="panel governance-toolbar"><label className="filter-control">Project<select aria-label="Filter documents by project" onChange={(event) => setSelectedProjectId(event.target.value)} value={selectedProjectId}><option value="all">All assigned projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label></section>
      <section className="panel governance-records"><div className="panel-heading"><div><span className="eyebrow">DOCUMENT REGISTER</span><h2>Project documents</h2></div><span className="record-count">{filteredDocuments.length} records</span></div>
        {loading ? <p className="api-loading">Loading documents…</p> : filteredDocuments.length ? <div className="governance-record-list">{filteredDocuments.map((document) => {
          const eligible = eligibleRelationships(document)
          const selected = selectedRecipients[document.id] ?? []
          return <article className="governance-record" key={document.id}>
            <div className="governance-record-heading"><div><span className="eyebrow">{projectLabel(document.project)} · {document.category_name}</span><h3>{document.title}</h3></div><button aria-expanded={expandedId === document.id} className="text-button" onClick={() => void loadVersions(document)} type="button">{expandedId === document.id ? 'Hide versions' : `Versions (${document.latest_version})`}</button></div>
            <p>{document.description || 'No description provided.'}</p>
            {expandedId === document.id && <div className="document-version-list">
              {(versionsByDocument[document.id] ?? []).map((version) => <div className="document-version-row" key={version.id}><div><strong>Version {version.version_number} · {version.file_name}</strong><span>{formatSize(version.file_size)} · {new Date(version.created_at).toLocaleDateString()} {version.change_notes && `· ${version.change_notes}`}</span></div><button className="text-button" onClick={() => void downloadVersion(document, version)} type="button">Download</button></div>)}
              {canManageDocuments && <form className="document-version-upload" onSubmit={(event) => void uploadVersion(document, event)}><label>Upload a new version<input accept=".pdf,.jpg,.jpeg,.png,.webp" name="file" required type="file" /></label><label>Change notes<input name="change_notes" /></label><button className="button-secondary" disabled={saving} type="submit">{saving ? 'Uploading…' : 'Add version'}</button></form>}
              {canRequestDisclosures && <div className="investor-document-request">
                <div><span className="eyebrow">INVESTOR ACCESS</span><strong>Request approval for the latest version</strong><p>Only the selected, independently approved version is downloadable by its recipients.</p></div>
                {eligible.length ? <fieldset><legend>Select active relationships with a document grant</legend>{eligible.map((relationship) => <label key={relationship.id}><input checked={selected.includes(relationship.id)} onChange={() => toggleRecipient(document.id, relationship.id)} type="checkbox" />{relationship.name}</label>)}</fieldset> : <p className="api-loading">No active document-granted relationships match this project.</p>}
                <button className="button-primary" disabled={saving || !selected.length || !(versionsByDocument[document.id] ?? []).some((item) => item.version_number === document.latest_version)} onClick={() => void requestDisclosure(document)} type="button">{saving ? 'Submitting…' : 'Send for approval'}</button>
              </div>}
            </div>}
          </article>
        })}</div> : <EmptyState description={canManageDocuments ? 'Upload a project document to create a versioned record.' : 'Documents in your assigned project scope will appear here.'} icon="documents" title="No documents in this scope" />}
      </section>
    </>}
  </div>
}
