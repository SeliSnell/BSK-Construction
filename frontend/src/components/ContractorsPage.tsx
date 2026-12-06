import { Fragment, useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Assignment = { id: string; project: string; contractor: string; role_title: string }
type Contractor = { id: string; name: string; code: string }
type Contract = { id: string; assignment: string; project_code: string; project_name: string; contractor_name: string; contract_number: string; contract_type: string; value: string; status: string; start_date: string | null; end_date: string | null }
type Submission = { id: string; contract: string; period_start: string; period_end: string; completion_percent: string; description: string; status: string; reviewer_comment: string; created_by: number | null }
type Props = { organizationId: string; projects: Project[]; userId: number; canManage: boolean; canSubmit: boolean }

function apiError(error: unknown) {
  if (!(error instanceof ApiError)) return 'The contractor service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

export function ContractorsPage({ organizationId, projects, userId, canManage, canSubmit }: Props) {
  const [assignments, setAssignments] = useState<Assignment[]>([])
  const [contractors, setContractors] = useState<Contractor[]>([])
  const [contracts, setContracts] = useState<Contract[]>([])
  const [submissions, setSubmissions] = useState<Submission[]>([])
  const [tab, setTab] = useState<'contracts' | 'progress'>('contracts')
  const [showForm, setShowForm] = useState(false)
  const [editingSubmission, setEditingSubmission] = useState<Submission | null>(null)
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
          apiList<Contractor>(
            `/api/projects/contractors/?organization=${encodeURIComponent(organizationId)}&page_size=100`,
            signal,
          ),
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

  async function saveRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    const editing = tab === 'progress' ? editingSubmission : null
    const path = tab === 'contracts'
      ? '/api/contractors/contracts/'
      : `/api/contractors/progress-submissions/${editing ? `${editing.id}/` : ''}`
    try {
      await apiRequest(path, { method: editing ? 'PATCH' : 'POST', body: JSON.stringify(values) })
      setShowForm(false); setEditingSubmission(null)
      setNotice(tab === 'contracts' ? 'Contract created.' : editing ? 'Progress claim updated.' : 'Progress claim saved as a draft.')
      await reload()
    } catch (cause) { setError(apiError(cause)) } finally { setSaving(false) }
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
  const selectedRows = tab === 'contracts' ? contracts : submissions
  const canCreateCurrentRecord = tab === 'contracts' ? canManage : canManage || canSubmit
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">PROJECT DELIVERY</span><h1>Contractors</h1><p>Review project contracts and contractor progress claims.</p></div>{canCreateCurrentRecord && <button className="button-primary" onClick={() => { if (showForm) { setShowForm(false); setEditingSubmission(null) } else { setEditingSubmission(null); setShowForm(true) } }} type="button">{showForm ? 'Close form' : tab === 'contracts' ? 'Add contract' : 'New progress claim'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Contractor sections"><button aria-selected={tab === 'contracts'} className={tab === 'contracts' ? 'active' : ''} onClick={() => { setTab('contracts'); setShowForm(false); setEditingSubmission(null) }} role="tab" type="button">Contracts</button><button aria-selected={tab === 'progress'} className={tab === 'progress' ? 'active' : ''} onClick={() => { setTab('progress'); setShowForm(false); setEditingSubmission(null) }} role="tab" type="button">Progress claims</button></div>
    {showForm && canCreateCurrentRecord && <form className="panel api-form" key={editingSubmission?.id ?? `${tab}-new`} onSubmit={saveRecord}><div className="panel-heading"><div><span className="eyebrow">CONTRACT MANAGEMENT</span><h2>{tab === 'contracts' ? 'Create project contract' : editingSubmission ? 'Edit progress claim' : 'Record contractor progress'}</h2></div></div><div className="api-form-grid">
      {tab === 'contracts' ? <><label>Project assignment<select name="assignment" required defaultValue=""><option value="">Select contractor assignment</option>{assignments.map((item) => <option key={item.id} value={item.id}>{project(item.project)?.code} · {contractorName(item.contractor)} · {item.role_title || 'Contractor'}</option>)}</select></label><label>Contract number<input name="contract_number" required /></label><label>Contract type<select name="contract_type" defaultValue="lump_sum"><option value="lump_sum">Lump sum</option><option value="unit_price">Unit price</option><option value="cost_plus">Cost plus</option><option value="time_and_materials">Time and materials</option><option value="framework">Framework</option><option value="other">Other</option></select></label><label>Contract value (GHS)<input name="value" min="0" required step="0.01" type="number" /></label><label>Start date<input name="start_date" type="date" /></label><label>End date<input name="end_date" type="date" /></label><label className="api-form-wide">Description<textarea name="description" rows={2} /></label></> : <><label>Contract<select name="contract" required defaultValue={editingSubmission?.contract ?? ''}><option value="">Select contract</option>{contracts.map((item) => <option key={item.id} value={item.id}>{item.contract_number} · {item.project_code} · {item.contractor_name}</option>)}</select></label><label>Completion percentage<input defaultValue={editingSubmission?.completion_percent ?? ''} max="100" min="0" name="completion_percent" required step="0.01" type="number" /></label><label>Period start<input defaultValue={editingSubmission?.period_start ?? ''} name="period_start" required type="date" /></label><label>Period end<input defaultValue={editingSubmission?.period_end ?? ''} name="period_end" required type="date" /></label><label className="api-form-wide">Progress description<textarea defaultValue={editingSubmission?.description ?? ''} name="description" rows={3} /></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); setEditingSubmission(null) }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : editingSubmission ? 'Save changes' : 'Save draft'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>{tab === 'contracts' ? 'Project contracts' : 'Contractor progress claims'}</h2></div><span className="record-count">{selectedRows.length} records</span></div>
      {loading ? <p className="api-loading">Loading contractor records…</p> : selectedRows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>{tab === 'contracts' ? <tr><th>Contract</th><th>Project</th><th>Contractor</th><th>Type</th><th>Value</th><th>Status</th><th>Dates</th></tr> : <tr><th>Contract</th><th>Period</th><th>Progress</th><th>Status</th><th>Decision</th><th>Actions</th></tr>}</thead><tbody>
        {tab === 'contracts' && contracts.map((item) => { const linked = assignment(item.assignment); const projectRecord = linked ? project(linked.project) : undefined; return <tr key={item.id}><td>{item.contract_number}</td><td>{projectRecord?.name ?? item.project_name}</td><td>{linked ? contractorName(linked.contractor) : item.contractor_name}</td><td>{item.contract_type.replaceAll('_', ' ')}</td><td>GHS {Number(item.value).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.status}</td><td>{item.start_date || '—'} – {item.end_date || '—'}</td></tr> })}
        {tab === 'progress' && submissions.map((item) => <Fragment key={item.id}><tr><td>{contracts.find((contract) => contract.id === item.contract)?.contract_number ?? 'Contract'}</td><td>{item.period_start} – {item.period_end}</td><td>{item.completion_percent}%</td><td>{item.status}</td><td>{item.reviewer_comment || '—'}</td><td><div className="row-actions">{(canManage || (canSubmit && item.created_by === userId)) && ['draft', 'returned'].includes(item.status) && <><button className="text-button" onClick={() => { setEditingSubmission(item); setShowForm(true); setNotice('') }} type="button">Edit</button><button className="text-button" disabled={transitioningId === item.id} onClick={() => void transition(item, 'submit')} type="button">{transitioningId === item.id ? 'Submitting…' : 'Submit'}</button></>}{canManage && item.status === 'submitted' && <button className="text-button" onClick={() => { setReviewingId((current) => current === item.id ? '' : item.id); setReviewerComment(item.reviewer_comment); setError('') }} type="button">{reviewingId === item.id ? 'Close review' : 'Review'}</button>}</div></td></tr>{reviewingId === item.id && canManage && item.status === 'submitted' && <tr><td colSpan={6}><div className="review-controls"><label>Reviewer feedback<textarea onChange={(event) => setReviewerComment(event.target.value)} rows={2} value={reviewerComment} /></label><div className="row-actions"><button className="text-button" disabled={transitioningId === item.id} onClick={() => void transition(item, 'review', 'approved')} type="button">{transitioningId === item.id ? 'Saving…' : 'Approve'}</button><button className="text-button danger-text" disabled={transitioningId === item.id} onClick={() => void transition(item, 'review', 'returned')} type="button">Return for correction</button></div></div></td></tr>}</Fragment>)}
      </tbody></table></div> : <EmptyState description="Contract records and progress claims are loaded from the contractor APIs." icon="contractors" title="No contractor records yet" />}
    </section>
  </div>
}
