import { Fragment, useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { CONTRACTOR_ROLES, markCodeManual, suggestCodeFromName, todayLocalIso } from '../formHelpers'
import { DetailModal, type DetailField } from './DetailModal'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Contractor = {
  id: string; organization: string; name: string; code: string; description: string
  contact_name: string; contact_phone: string; contact_email: string; is_active: boolean
}
type Assignment = {
  id: string; project: string; contractor: string; role_title: string
  scope_of_work: string; start_date: string | null; end_date: string | null; status: string
}
type Contract = {
  id: string; assignment: string; project_code: string; project_name: string
  contractor_name: string; contract_number: string; contract_type: string
  description: string; value: string; status: string; start_date: string | null
  end_date: string | null; notes: string
}
type Submission = {
  id: string; contract: string; period_start: string; period_end: string
  completion_percent: string; description: string; status: string
  reviewer_comment: string; created_by: number | null
}
type Tab = 'contractors' | 'assignments' | 'contracts' | 'progress'
type Props = { organizationId: string; projects: Project[]; userId: number; canManage: boolean; canSubmit: boolean; activeProjectId?: string }

function apiError(error: unknown) {
  if (!(error instanceof ApiError)) return 'The contractor service could not be reached.'
  if (error.details && typeof error.details === 'object') {
    const formatted = Object.entries(error.details as Record<string, unknown>)
      .map(([field, detail]) => {
        const text = Array.isArray(detail) ? detail.join(' ') : String(detail)
        return field === 'non_field_errors' ? text : `${field.replaceAll('_', ' ')}: ${text}`
      })
      .filter(Boolean)
      .join(' · ')
    if (formatted) return formatted
  }
  return typeof error.details === 'string' ? error.details : error.message
}

export function ContractorsPage({ organizationId, projects, userId, canManage, canSubmit, activeProjectId }: Props) {
  const [assignments, setAssignments] = useState<Assignment[]>([])
  const [contractors, setContractors] = useState<Contractor[]>([])
  const [contracts, setContracts] = useState<Contract[]>([])
  const [submissions, setSubmissions] = useState<Submission[]>([])
  const [tab, setTab] = useState<Tab>(canManage ? 'contractors' : 'contracts')
  const [showForm, setShowForm] = useState(false)
  const [editingContractor, setEditingContractor] = useState<Contractor | null>(null)
  const [editingAssignment, setEditingAssignment] = useState<Assignment | null>(null)
  const [roleChoice, setRoleChoice] = useState('')
  const [customRoleTitle, setCustomRoleTitle] = useState('')
  const [editingContract, setEditingContract] = useState<Contract | null>(null)
  const [editingSubmission, setEditingSubmission] = useState<Submission | null>(null)
  const [detailItem, setDetailItem] = useState<
    | { kind: 'contractor'; record: Contractor }
    | { kind: 'assignment'; record: Assignment }
    | { kind: 'contract'; record: Contract }
    | { kind: 'submission'; record: Submission }
    | null
  >(null)
  const [reviewingId, setReviewingId] = useState('')
  const [reviewerComment, setReviewerComment] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [transitioningId, setTransitioningId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const projectScope = projects.map((project) => project.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const [contractRows, submissionRows] = await Promise.all([
        apiList<Contract>('/api/contractors/contracts/?page_size=100', signal),
        apiList<Submission>('/api/contractors/progress-submissions/?page_size=100', signal),
      ])
      const allowed = new Set(projectScope.split(',').filter(Boolean))
      let visibleAssignments: Assignment[] = []
      let visibleContractors: Contractor[] = []
      if (canManage) {
        const projectIds = projectScope.split(',').filter(Boolean)
        const [assignmentRows, contractorRows] = await Promise.all([
          Promise.all(projectIds.map((projectId) => apiList<Assignment>(
            `/api/projects/contractor-assignments/?project=${encodeURIComponent(projectId)}&page_size=100`,
            signal,
          ))),
          organizationId
            ? apiList<Contractor>(
              `/api/projects/contractors/?organization=${encodeURIComponent(organizationId)}&page_size=100`,
              signal,
            )
            : Promise.resolve([] as Contractor[]),
        ])
        visibleAssignments = assignmentRows.flatMap((rows) => unwrapList(rows)).filter((item) => allowed.has(item.project))
        visibleContractors = unwrapList(contractorRows)
      }
      const assignmentIds = new Set(visibleAssignments.map((item) => item.id))
      const visibleContracts = unwrapList(contractRows).filter((item) => !canManage || assignmentIds.has(item.assignment))
      const contractIds = new Set(visibleContracts.map((item) => item.id))
      setAssignments(visibleAssignments); setContractors(visibleContractors); setContracts(visibleContracts)
      setSubmissions(unwrapList(submissionRows).filter((item) => contractIds.has(item.contract))); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(apiError(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [canManage, organizationId, projectScope])

  // oxlint-disable-next-line react/set-state-in-effect -- Contractor records are committed after the API requests resolve.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  function closeForm() {
    setShowForm(false)
    setEditingContractor(null)
    setEditingAssignment(null)
    setRoleChoice('')
    setCustomRoleTitle('')
    setEditingContract(null)
    setEditingSubmission(null)
  }

  function openEditAssignment(item: Assignment) {
    closeForm()
    setEditingAssignment(item)
    const isPreset = (CONTRACTOR_ROLES as readonly string[]).includes(item.role_title)
    setRoleChoice(item.role_title ? (isPreset ? item.role_title : '__other__') : '')
    setCustomRoleTitle(isPreset ? '' : item.role_title)
    setShowForm(true)
  }

  async function saveRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    const values: Record<string, unknown> = Object.fromEntries(form.entries())
    let path = ''
    let method: 'POST' | 'PATCH' = 'POST'
    let successMessage = ''

    if (tab === 'contractors') {
      values.organization = organizationId
      values.is_active = values.is_active === 'true'
      method = editingContractor ? 'PATCH' : 'POST'
      path = `/api/projects/contractors/${editingContractor ? `${editingContractor.id}/` : ''}`
      successMessage = editingContractor ? 'Contractor updated.' : 'Contractor created.'
    } else if (tab === 'assignments') {
      if (!values.start_date) values.start_date = null
      if (!values.end_date) values.end_date = null
      values.role_title = roleChoice === '__other__' ? customRoleTitle.trim() : roleChoice
      method = editingAssignment ? 'PATCH' : 'POST'
      path = `/api/projects/contractor-assignments/${editingAssignment ? `${editingAssignment.id}/` : ''}`
      successMessage = editingAssignment ? 'Contractor assignment updated.' : 'Contractor assigned to project.'
    } else if (tab === 'contracts') {
      if (!values.start_date) values.start_date = null
      if (!values.end_date) values.end_date = null
      method = editingContract ? 'PATCH' : 'POST'
      path = `/api/contractors/contracts/${editingContract ? `${editingContract.id}/` : ''}`
      successMessage = editingContract ? 'Contract updated.' : 'Contract created.'
    } else {
      method = editingSubmission ? 'PATCH' : 'POST'
      path = `/api/contractors/progress-submissions/${editingSubmission ? `${editingSubmission.id}/` : ''}`
      successMessage = editingSubmission ? 'Progress claim updated.' : 'Progress claim saved as a draft.'
    }

    try {
      await apiRequest(path, { method, body: JSON.stringify(values) })
      closeForm()
      setNotice(successMessage)
      await reload()
    } catch (cause) { setError(apiError(cause)) } finally { setSaving(false) }
  }

  async function deleteRecord(endpoint: string, id: string, label: string) {
    if (!window.confirm(`Delete "${label}"? This cannot be undone.`)) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`${endpoint}${id}/`)
      setNotice('Record deleted.')
      await reload()
    } catch (cause) { setError(apiError(cause)) }
    finally { setSaving(false) }
  }

  async function transition(row: Submission, action: 'submit' | 'review', decision?: 'approved' | 'returned') {
    if (decision === 'returned' && !reviewerComment.trim()) {
      setError('Add reviewer feedback before returning this claim.')
      return
    }
    setError(''); setNotice('')
    setTransitioningId(row.id)
    try {
      const updated = await apiRequest<Submission>(
        `/api/contractors/progress-submissions/${row.id}/${action}/`,
        {
          method: 'POST',
          body: JSON.stringify(
            decision
              ? { decision, reviewer_comment: reviewerComment.trim() }
              : {},
          ),
        },
      )
      setSubmissions((current) => current.map((item) => item.id === updated.id ? updated : item))
      setReviewingId(''); setReviewerComment('')
      setNotice(decision === 'approved' ? 'Progress submission approved.' : decision === 'returned' ? 'Progress submission returned.' : 'Progress submission sent for review.')
    } catch (cause) { setError(apiError(cause)) } finally { setTransitioningId('') }
  }

  const project = (id: string) => projects.find((item) => item.id === id)
  const contractorName = (id: string) => contractors.find((item) => item.id === id)?.name ?? 'Contractor'
  const assignment = (id: string) => assignments.find((item) => item.id === id)
  const activeTab: Tab = !canManage && (tab === 'contractors' || tab === 'assignments') ? 'contracts' : tab
  const selectedRows = activeTab === 'contractors' ? contractors
    : activeTab === 'assignments' ? assignments
    : activeTab === 'contracts' ? contracts
    : submissions
  const canCreateCurrentRecord = activeTab === 'progress' ? canManage || canSubmit : canManage
  const tabs: readonly [Tab, string][] = canManage
    ? [['contractors', 'Contractors'], ['assignments', 'Assignments'], ['contracts', 'Contracts'], ['progress', 'Progress claims']]
    : [['contracts', 'Contracts'], ['progress', 'Progress claims']]

  return <div className="workspace-module">
    <div className="page-heading">
      <div><span className="eyebrow">PROJECT DELIVERY</span><h1>Contractors</h1><p>Register contractors, assign them to projects, manage contracts, and review progress claims.</p></div>
      {canCreateCurrentRecord && (
        <button className="button-primary" onClick={() => showForm ? closeForm() : (closeForm(), setShowForm(true))} type="button">
          {showForm ? 'Close form' : activeTab === 'contractors' ? 'Add contractor' : activeTab === 'assignments' ? 'Assign contractor' : activeTab === 'contracts' ? 'Add contract' : 'New progress claim'}
        </button>
      )}
    </div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Contractor sections">
      {tabs.map(([id, label]) => (
        <button aria-selected={activeTab === id} className={activeTab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); closeForm() }} role="tab" type="button">{label}</button>
      ))}
    </div>

    {showForm && canCreateCurrentRecord && (
      <form className="panel api-form" key={editingContractor?.id ?? editingAssignment?.id ?? editingContract?.id ?? editingSubmission?.id ?? `${activeTab}-new`} onSubmit={saveRecord}>
        <div className="panel-heading"><div><span className="eyebrow">CONTRACTOR MANAGEMENT</span><h2>
          {activeTab === 'contractors' ? (editingContractor ? 'Edit contractor' : 'Register contractor')
            : activeTab === 'assignments' ? (editingAssignment ? 'Edit project assignment' : 'Assign contractor to project')
            : activeTab === 'contracts' ? (editingContract ? 'Edit project contract' : 'Create project contract')
            : (editingSubmission ? 'Edit progress claim' : 'Record contractor progress')}
        </h2></div></div>
        <div className="api-form-grid">
          {activeTab === 'contractors' ? <>
            <label>Contractor name<input defaultValue={editingContractor?.name ?? ''} maxLength={200} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingContractor))} required /></label>
            <label>Code<input defaultValue={editingContractor?.code ?? ''} maxLength={50} name="code" onChange={(e) => markCodeManual(e.currentTarget)} required /></label>
            <label>Contact name<input defaultValue={editingContractor?.contact_name ?? ''} maxLength={150} name="contact_name" /></label>
            <label>Contact phone<input defaultValue={editingContractor?.contact_phone ?? ''} maxLength={50} name="contact_phone" /></label>
            <label>Contact email<input defaultValue={editingContractor?.contact_email ?? ''} name="contact_email" type="email" /></label>
            <label>Status<select defaultValue={editingContractor ? String(editingContractor.is_active) : 'true'} name="is_active"><option value="true">Active</option><option value="false">Inactive</option></select></label>
            <label className="api-form-wide">Description<textarea defaultValue={editingContractor?.description ?? ''} name="description" rows={2} /></label>
          </> : activeTab === 'assignments' ? <>
            <label>Project<select defaultValue={editingAssignment?.project ?? activeProjectId ?? (projects.length === 1 ? projects[0].id : '')} name="project" required><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
            <label>Contractor<select defaultValue={editingAssignment?.contractor ?? ''} name="contractor" required><option value="">Select contractor</option>{contractors.filter((c) => c.is_active || c.id === editingAssignment?.contractor).map((c) => <option key={c.id} value={c.id}>{c.code} · {c.name}</option>)}</select></label>
            <label>Role title<select onChange={(e) => setRoleChoice(e.target.value)} value={roleChoice}><option value="">Select role</option>{CONTRACTOR_ROLES.map((r) => <option key={r} value={r}>{r}</option>)}<option value="__other__">Other (specify)</option></select></label>
            {roleChoice === '__other__' && <label>Custom role title<input maxLength={150} onChange={(e) => setCustomRoleTitle(e.target.value)} placeholder="Enter role title" required value={customRoleTitle} /></label>}
            <label>Status<select defaultValue={editingAssignment?.status ?? 'active'} name="status"><option value="planned">Planned</option><option value="active">Active</option><option value="suspended">Suspended</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
            <label>Start date<input defaultValue={editingAssignment?.start_date ?? todayLocalIso()} name="start_date" type="date" /></label>
            <label>End date<input defaultValue={editingAssignment?.end_date ?? ''} name="end_date" type="date" /></label>
            <label className="api-form-wide">Scope of work<textarea defaultValue={editingAssignment?.scope_of_work ?? ''} name="scope_of_work" rows={2} /></label>
          </> : activeTab === 'contracts' ? <>
            <label>Project assignment<select name="assignment" required defaultValue={editingContract?.assignment ?? ''}><option value="">Select contractor assignment</option>{assignments.map((item) => <option key={item.id} value={item.id}>{project(item.project)?.code} · {contractorName(item.contractor)} · {item.role_title || 'Contractor'}</option>)}</select></label>
            <label>Contract number<input defaultValue={editingContract?.contract_number ?? ''} name="contract_number" required /></label>
            <label>Contract type<select name="contract_type" defaultValue={editingContract?.contract_type ?? 'lump_sum'}><option value="lump_sum">Lump sum</option><option value="unit_price">Unit price</option><option value="cost_plus">Cost plus</option><option value="time_and_materials">Time and materials</option><option value="framework">Framework</option><option value="other">Other</option></select></label>
            <label>Contract value (GHS)<input defaultValue={editingContract?.value ?? ''} name="value" min="0" required step="0.01" type="number" /></label>
            <label>Status<select name="status" defaultValue={editingContract?.status ?? 'active'}><option value="draft">Draft</option><option value="active">Active</option><option value="suspended">Suspended</option><option value="completed">Completed</option><option value="terminated">Terminated</option><option value="closed">Closed</option></select></label>
            <label>Start date<input defaultValue={editingContract?.start_date ?? todayLocalIso()} name="start_date" type="date" /></label>
            <label>End date<input defaultValue={editingContract?.end_date ?? ''} name="end_date" type="date" /></label>
            <label className="api-form-wide">Description<textarea defaultValue={editingContract?.description ?? ''} name="description" rows={2} /></label>
          </> : <>
            <label>Contract<select name="contract" required defaultValue={editingSubmission?.contract ?? ''}><option value="">Select contract</option>{contracts.map((item) => <option key={item.id} value={item.id}>{item.contract_number} · {item.project_code} · {item.contractor_name}</option>)}</select></label>
            <label>Completion percentage<input defaultValue={editingSubmission?.completion_percent ?? ''} max="100" min="0" name="completion_percent" required step="0.01" type="number" /></label>
            <label>Period start<input defaultValue={editingSubmission?.period_start ?? ''} name="period_start" required type="date" /></label>
            <label>Period end<input defaultValue={editingSubmission?.period_end ?? ''} name="period_end" required type="date" /></label>
            <label className="api-form-wide">Progress description<textarea defaultValue={editingSubmission?.description ?? ''} name="description" rows={3} /></label>
          </>}
        </div>
        <div className="api-form-actions"><button className="button-secondary" onClick={closeForm} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div>
      </form>
    )}

    <section className="panel projects-directory">
      <div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>
        {activeTab === 'contractors' ? 'Registered contractors'
          : activeTab === 'assignments' ? 'Project contractor assignments'
          : activeTab === 'contracts' ? 'Project contracts'
          : 'Contractor progress claims'}
      </h2></div><span className="record-count">{selectedRows.length} records</span></div>
      {loading ? <p className="api-loading">Loading contractor records…</p> : selectedRows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>
        {activeTab === 'contractors' ? <tr><th>Contractor</th><th>Contact</th><th>Phone / Email</th><th>Status</th><th>Actions</th></tr>
          : activeTab === 'assignments' ? <tr><th>Project</th><th>Contractor</th><th>Role</th><th>Status</th><th>Dates</th><th>Actions</th></tr>
          : activeTab === 'contracts' ? <tr><th>Contract</th><th>Project</th><th>Contractor</th><th>Type</th><th>Value</th><th>Status</th><th>Dates</th><th>Actions</th></tr>
          : <tr><th>Contract</th><th>Period</th><th>Progress</th><th>Status</th><th>Decision</th><th>Actions</th></tr>}
      </thead><tbody>
        {activeTab === 'contractors' && contractors.map((item) => (
          <tr key={item.id}>
            <td><button className="project-link" onClick={() => setDetailItem({ kind: 'contractor', record: item })} type="button">{item.name}</button><span className="project-meta">{item.code}</span></td>
            <td>{item.contact_name || '—'}</td>
            <td>{[item.contact_phone, item.contact_email].filter(Boolean).join(' · ') || '—'}</td>
            <td><span className={`status-badge ${item.is_active ? 'active' : 'inactive'}`}>{item.is_active ? 'active' : 'inactive'}</span></td>
            <td><div className="row-actions">
              <button className="text-button" onClick={() => setDetailItem({ kind: 'contractor', record: item })} type="button">View</button>
              {canManage && <button className="text-button" onClick={() => { closeForm(); setEditingContractor(item); setShowForm(true) }} type="button">Edit</button>}
              {canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('/api/projects/contractors/', item.id, item.name)} type="button">Delete</button>}
            </div></td>
          </tr>
        ))}
        {activeTab === 'assignments' && assignments.map((item) => (
          <tr key={item.id}>
            <td>{project(item.project)?.name ?? 'Project'}</td>
            <td><button className="project-link" onClick={() => setDetailItem({ kind: 'assignment', record: item })} type="button">{contractorName(item.contractor)}</button></td>
            <td>{item.role_title || '—'}</td>
            <td><span className={`status-badge ${item.status}`}>{item.status}</span></td>
            <td>{item.start_date || '—'} – {item.end_date || '—'}</td>
            <td><div className="row-actions">
              <button className="text-button" onClick={() => setDetailItem({ kind: 'assignment', record: item })} type="button">View</button>
              {canManage && <button className="text-button" onClick={() => openEditAssignment(item)} type="button">Edit</button>}
              {canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('/api/projects/contractor-assignments/', item.id, `${contractorName(item.contractor)} assignment`)} type="button">Delete</button>}
            </div></td>
          </tr>
        ))}
        {activeTab === 'contracts' && contracts.map((item) => {
          const linked = assignment(item.assignment)
          const projectRecord = linked ? project(linked.project) : undefined
          return <tr key={item.id}>
            <td><button className="project-link" onClick={() => setDetailItem({ kind: 'contract', record: item })} type="button">{item.contract_number}</button></td>
            <td>{projectRecord?.name ?? item.project_name}</td>
            <td>{linked ? contractorName(linked.contractor) : item.contractor_name}</td>
            <td>{item.contract_type.replaceAll('_', ' ')}</td>
            <td>GHS {Number(item.value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td>
            <td><span className={`status-badge ${item.status}`}>{item.status}</span></td>
            <td>{item.start_date || '—'} – {item.end_date || '—'}</td>
            <td><div className="row-actions">
              <button className="text-button" onClick={() => setDetailItem({ kind: 'contract', record: item })} type="button">View</button>
              {canManage && <button className="text-button" onClick={() => { closeForm(); setEditingContract(item); setShowForm(true) }} type="button">Edit</button>}
              {canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('/api/contractors/contracts/', item.id, item.contract_number)} type="button">Delete</button>}
            </div></td>
          </tr>
        })}
        {activeTab === 'progress' && submissions.map((item) => <Fragment key={item.id}><tr>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'submission', record: item })} type="button">{contracts.find((contract) => contract.id === item.contract)?.contract_number ?? 'Contract'}</button></td>
          <td>{item.period_start} – {item.period_end}</td>
          <td>{item.completion_percent}%</td>
          <td><span className={`status-badge ${item.status}`}>{item.status}</span></td>
          <td>{item.reviewer_comment || '—'}</td>
          <td><div className="row-actions">
            <button className="text-button" onClick={() => setDetailItem({ kind: 'submission', record: item })} type="button">View</button>
            {(canManage || (canSubmit && item.created_by === userId)) && ['draft', 'returned'].includes(item.status) && <>
              <button className="text-button" onClick={() => { closeForm(); setEditingSubmission(item); setShowForm(true); setNotice('') }} type="button">Edit</button>
              <button className="text-button" disabled={transitioningId === item.id} onClick={() => void transition(item, 'submit')} type="button">{transitioningId === item.id ? 'Submitting…' : 'Submit'}</button>
            </>}
            {canManage && item.status === 'submitted' && <button className="text-button" onClick={() => { setReviewingId((current) => current === item.id ? '' : item.id); setReviewerComment(item.reviewer_comment); setError('') }} type="button">{reviewingId === item.id ? 'Close review' : 'Review'}</button>}
          </div></td>
        </tr>{reviewingId === item.id && canManage && item.status === 'submitted' && <tr><td colSpan={6}><div className="review-controls"><label>Reviewer feedback<textarea onChange={(event) => setReviewerComment(event.target.value)} rows={2} value={reviewerComment} /></label><div className="row-actions"><button className="text-button" disabled={transitioningId === item.id} onClick={() => void transition(item, 'review', 'approved')} type="button">{transitioningId === item.id ? 'Saving…' : 'Approve'}</button><button className="text-button danger-text" disabled={transitioningId === item.id} onClick={() => void transition(item, 'review', 'returned')} type="button">Return for correction</button></div></div></td></tr>}</Fragment>)}
      </tbody></table></div> : <EmptyState description="Contractor records, project assignments, contracts, and progress claims are loaded from the live APIs." icon="contractors" title="No contractor records yet" />}
    </section>

    <DetailModal
      open={Boolean(detailItem)}
      eyebrow={detailItem?.kind === 'contractor' ? 'CONTRACTOR' : detailItem?.kind === 'assignment' ? 'PROJECT ASSIGNMENT' : detailItem?.kind === 'contract' ? 'CONTRACT' : 'PROGRESS CLAIM'}
      title={(() => {
        if (!detailItem) return ''
        if (detailItem.kind === 'contractor') return detailItem.record.name
        if (detailItem.kind === 'assignment') return `${contractorName(detailItem.record.contractor)} — ${project(detailItem.record.project)?.code ?? 'Project'}`
        if (detailItem.kind === 'contract') return detailItem.record.contract_number
        return contracts.find((c) => c.id === detailItem.record.contract)?.contract_number ?? 'Progress claim'
      })()}
      subtitle={detailItem?.kind === 'contractor' ? `Code: ${detailItem.record.code}` : undefined}
      fields={(() => {
        if (!detailItem) return [] as DetailField[]
        if (detailItem.kind === 'contractor') {
          const item = detailItem.record
          return [
            { label: 'Contact name', value: item.contact_name || 'Not set' },
            { label: 'Phone', value: item.contact_phone || 'Not set' },
            { label: 'Email', value: item.contact_email || 'Not set' },
            { label: 'Status', value: item.is_active ? 'Active' : 'Inactive' },
          ]
        }
        if (detailItem.kind === 'assignment') {
          const item = detailItem.record
          return [
            { label: 'Project', value: project(item.project)?.name ?? 'Project' },
            { label: 'Contractor', value: contractorName(item.contractor) },
            { label: 'Role title', value: item.role_title || 'Not set' },
            { label: 'Status', value: item.status },
            { label: 'Start date', value: item.start_date || 'Not set' },
            { label: 'End date', value: item.end_date || 'Not set' },
          ]
        }
        if (detailItem.kind === 'contract') {
          const item = detailItem.record
          return [
            { label: 'Project', value: item.project_name },
            { label: 'Contractor', value: item.contractor_name },
            { label: 'Type', value: item.contract_type.replaceAll('_', ' ') },
            { label: 'Value', value: `GHS ${Number(item.value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}` },
            { label: 'Status', value: item.status },
            { label: 'Start date', value: item.start_date || 'Not set' },
            { label: 'End date', value: item.end_date || 'Not set' },
          ]
        }
        const item = detailItem.record
        return [
          { label: 'Period', value: `${item.period_start} – ${item.period_end}` },
          { label: 'Claimed progress', value: `${item.completion_percent}%` },
          { label: 'Status', value: item.status },
          { label: 'Reviewer feedback', value: item.reviewer_comment || 'None' },
        ]
      })()}
      description={(() => {
        if (!detailItem) return undefined
        if (detailItem.kind === 'assignment') return detailItem.record.scope_of_work
        return detailItem.record.description
      })()}
      actions={detailItem && canManage && detailItem.kind !== 'submission' ? (
        <button
          className="button-primary"
          onClick={() => {
            closeForm()
            if (detailItem.kind === 'contractor') {
              setTab('contractors'); setEditingContractor(detailItem.record)
            } else if (detailItem.kind === 'assignment') {
              setTab('assignments'); openEditAssignment(detailItem.record)
              setDetailItem(null)
              return
            } else if (detailItem.kind === 'contract') {
              setTab('contracts'); setEditingContract(detailItem.record)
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
