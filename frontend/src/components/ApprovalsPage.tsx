import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { ApprovalQueue, type ApprovalAction, type ApprovalRequest } from './FinancePage'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type MaterialRequest = { id: string; project: string; purpose: string; priority: string; need_by: string | null; status: string; submitted_at: string | null; reviewer_comment: string; items: { id: string; material_name: string; quantity: string; unit_of_measure: string }[] }
type PurchaseRequest = { id: string; material_request: string; status: string; notes: string; submitted_at: string | null; reviewer_comment: string; items: { id: string; material_name: string; quantity: string; unit_of_measure: string; estimated_unit_cost: string }[] }
type Tab = 'finance' | 'materials' | 'purchases'

function errorMessage(cause: unknown) {
  if (!(cause instanceof ApiError)) return 'The approval service could not be reached.'
  if (cause.details && typeof cause.details === 'object') return Object.values(cause.details as Record<string, unknown>).flat().join(' ') || cause.message
  return cause.message
}

export function ApprovalsPage({ organizationId, projects, permissions, activeProjectId }: { organizationId: string; projects: Project[]; permissions: Set<string>; activeProjectId?: string }) {
  const canReadFinance = ['finance-view', 'finance-manage', 'payments-submit', 'payments-approve', 'budgets-approve', 'approvals-review'].some((permission) => permissions.has(permission))
  const canReviewMaterials = permissions.has('procurement-manage')
  const canReviewPurchases = permissions.has('purchase-requests-approve')
  const canReadProcurement = permissions.has('procurement-view') || canReviewMaterials
  const availableTabs = useMemo(() => [
    ...(canReadFinance ? [['finance', 'Financial approvals'] as const] : []),
    ...(canReviewMaterials ? [['materials', 'Material requests'] as const] : []),
    ...(canReviewPurchases ? [['purchases', 'Purchase requests'] as const] : []),
  ], [canReadFinance, canReviewMaterials, canReviewPurchases])
  const [tab, setTab] = useState<Tab>(availableTabs[0]?.[0] ?? 'finance')
  const [projectFilter, setProjectFilter] = useState(activeProjectId ?? 'all')
  const [financeRequests, setFinanceRequests] = useState<ApprovalRequest[]>([])
  const [materialRequests, setMaterialRequests] = useState<MaterialRequest[]>([])
  const [purchaseRequests, setPurchaseRequests] = useState<PurchaseRequest[]>([])
  const [busyId, setBusyId] = useState('')
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const projectIds = useMemo(() => new Set(projects.map((project) => project.id)), [projects])

  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) setProjectFilter(activeProjectId)
  }, [activeProjectId, projects])

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const [financeResult, materialResult, purchaseResult, sourceResult] = await Promise.all([
        canReadFinance ? apiList<ApprovalRequest>('/api/finance/approval-requests/?page_size=100', signal) : Promise.resolve([] as ApprovalRequest[]),
        canReviewMaterials ? apiList<MaterialRequest>('/api/procurement/material-requests/?status=submitted&page_size=100', signal) : Promise.resolve([] as MaterialRequest[]),
        canReviewPurchases ? apiList<PurchaseRequest>('/api/procurement/purchase-requests/?status=submitted&page_size=100', signal) : Promise.resolve([] as PurchaseRequest[]),
        canReviewPurchases && canReadProcurement ? apiList<MaterialRequest>('/api/procurement/material-requests/?page_size=100', signal).catch(() => []) : Promise.resolve([] as MaterialRequest[]),
      ])
      setFinanceRequests(unwrapList(financeResult).filter((request) => !organizationId || request.organization === organizationId))
      setMaterialRequests(unwrapList(materialResult).filter((request) => projectIds.has(request.project)))
      const scopedSources = unwrapList(sourceResult).filter((request) => projectIds.has(request.project))
      const sourceIds = new Set(scopedSources.map((request) => request.id))
      setPurchaseRequests(unwrapList(purchaseResult).filter((request) => sourceIds.has(request.material_request)))
      setError('')
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorMessage(cause))
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projectIds, canReadFinance, canReadProcurement, canReviewMaterials, canReviewPurchases])

  // oxlint-disable-next-line react/set-state-in-effect -- Review records are loaded asynchronously from their APIs.
  useEffect(() => { if (availableTabs.length && !availableTabs.some(([id]) => id === tab)) setTab(availableTabs[0][0]) }, [availableTabs, tab])
  // oxlint-disable-next-line react/set-state-in-effect -- The API request resolves before page state is updated.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  async function decideFinance(id: string, action: ApprovalAction, comment: string) {
    setBusyId(id); setError(''); setNotice('')
    try {
      const pathAction = action === 'return' ? 'return' : action
      const updated = await apiRequest<ApprovalRequest>(`/api/finance/approval-requests/${id}/${pathAction}/`, { method: 'POST', body: JSON.stringify({ comment }) })
      setNotice(action === 'approve' ? updated.status === 'approved' ? 'Approval completed.' : `Approval recorded; request advanced to level ${updated.current_level}.` : action === 'reject' ? 'Approval request rejected.' : 'Approval request returned for revision.')
      await reload()
      return true
    } catch (cause) { setError(errorMessage(cause)); return false }
    finally { setBusyId('') }
  }

  async function cancelFinance(id: string) {
    setBusyId(id); setError(''); setNotice('')
    try {
      await apiRequest(`/api/finance/approval-requests/${id}/cancel/`, { method: 'POST', body: JSON.stringify({ comment: '' }) })
      setNotice('Approval request cancelled and withdrawn.')
      await reload()
      return true
    } catch (cause) { setError(errorMessage(cause)); return false }
    finally { setBusyId('') }
  }

  async function reviewProcurement(kind: 'material' | 'purchase', id: string, decision: 'approved' | 'returned') {
    const key = `${kind}:${id}`
    setBusyId(key); setError(''); setNotice('')
    const resource = kind === 'material' ? 'material-requests' : 'purchase-requests'
    const note = notes[key]?.trim() ?? ''
    try {
      await apiRequest(`/api/procurement/${resource}/${id}/review/`, { method: 'POST', body: JSON.stringify({ decision, reviewer_comment: note }) })
      setNotes((current) => ({ ...current, [key]: '' }))
      setNotice(decision === 'approved' ? 'Request approved.' : 'Request returned with your comment.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setBusyId('') }
  }

  const projectName = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const sourceRequests = useMemo(() => new Map(materialRequests.map((request) => [request.id, request])), [materialRequests])
  const financeRequestsVisible = financeRequests.filter((request) => projectFilter === 'all' || request.project === projectFilter)
  const materialRequestsVisible = materialRequests.filter((request) => projectFilter === 'all' || request.project === projectFilter)
  const purchaseRequestsVisible = purchaseRequests.filter((request) => {
    if (projectFilter === 'all') return true
    const source = materialRequests.find((item) => item.id === request.material_request)
    return source?.project === projectFilter
  })
  const visibleCounts: Record<Tab, number> = {
    finance: financeRequestsVisible.filter((request) => request.can_decide).length,
    materials: materialRequestsVisible.length,
    purchases: purchaseRequestsVisible.length,
  }

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">MANAGEMENT WORKFLOWS</span><h1>Approvals</h1><p>Review finance, material, and purchase requests that are in your authorized scope.</p></div></div>
    <section className="panel governance-toolbar"><label className="filter-control">Project<select aria-label="Filter approval requests by project" onChange={(event) => setProjectFilter(event.target.value)} value={projectFilter}><option value="all">All assigned projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label></section>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}
    {notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Approval queues">{availableTabs.map(([id, title]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => setTab(id)} role="tab" type="button">{title}<span className="tab-count">{visibleCounts[id]}</span></button>)}</div>
    <section className="panel projects-directory">
      <div className="panel-heading"><div><span className="eyebrow">{tab === 'finance' ? 'FINANCIAL WORKFLOW' : tab === 'materials' ? 'SITE MATERIALS' : 'PROCUREMENT WORKFLOW'}</span><h2>{tab === 'finance' ? 'Finance approval requests' : tab === 'materials' ? 'Material requests awaiting review' : 'Purchase requests awaiting review'}</h2></div><span className="record-count">{visibleCounts[tab]} requests</span></div>
      {loading ? <p className="api-loading">Loading approval requests…</p> : tab === 'finance' ? <ApprovalQueue requests={financeRequestsVisible} busyId={busyId} onDecision={decideFinance} onCancel={cancelFinance} /> : tab === 'materials' ? materialRequestsVisible.length ? <div className="approval-review-list">{materialRequestsVisible.map((request) => <article className="governance-record" key={request.id}><div className="governance-record-heading"><div><span className="eyebrow">{projectName(request.project)} · {request.priority} priority · Submitted {request.submitted_at ? new Date(request.submitted_at).toLocaleDateString('en-GB') : 'date unavailable'}</span><h3>{request.purpose || 'Material request'}</h3></div><span className="status-badge submitted">submitted</span></div><p>{request.items.map((item) => `${item.material_name} × ${item.quantity} ${item.unit_of_measure}`).join(' · ') || 'No line items'}</p><label className="approval-review-note">Review comment<input onChange={(event) => setNotes((current) => ({ ...current, [`material:${request.id}`]: event.target.value }))} placeholder="Optional comment; required for a useful return" value={notes[`material:${request.id}`] ?? ''} /></label><div className="governance-record-actions"><button className="button-primary" disabled={busyId === `material:${request.id}`} onClick={() => void reviewProcurement('material', request.id, 'approved')} type="button">Approve request</button><button className="button-secondary" disabled={busyId === `material:${request.id}`} onClick={() => void reviewProcurement('material', request.id, 'returned')} type="button">Return request</button></div></article>)}</div> : <EmptyState description="Submitted field material requests will appear here when they are ready for review." icon="approvals" title="No material requests to review" /> : purchaseRequestsVisible.length ? <div className="approval-review-list">{purchaseRequestsVisible.map((request) => { const source = sourceRequests.get(request.material_request); return <article className="governance-record" key={request.id}><div className="governance-record-heading"><div><span className="eyebrow">{source ? projectName(source.project) : 'Project request'} · Submitted {request.submitted_at ? new Date(request.submitted_at).toLocaleDateString('en-GB') : 'date unavailable'}</span><h3>{source?.purpose || `Purchase request ${request.id.slice(0, 8)}`}</h3></div><span className="status-badge submitted">submitted</span></div><p>{request.items.map((item) => `${item.material_name} × ${item.quantity} ${item.unit_of_measure} · GHS ${Number(item.estimated_unit_cost).toLocaleString('en-GH', { minimumFractionDigits: 2 })}`).join(' · ') || request.notes || 'No line items'}</p><label className="approval-review-note">Review comment<input onChange={(event) => setNotes((current) => ({ ...current, [`purchase:${request.id}`]: event.target.value }))} placeholder="Optional comment; required for a useful return" value={notes[`purchase:${request.id}`] ?? ''} /></label><div className="governance-record-actions"><button className="button-primary" disabled={busyId === `purchase:${request.id}`} onClick={() => void reviewProcurement('purchase', request.id, 'approved')} type="button">Approve request</button><button className="button-secondary" disabled={busyId === `purchase:${request.id}`} onClick={() => void reviewProcurement('purchase', request.id, 'returned')} type="button">Return request</button></div></article>})}</div> : <EmptyState description="Submitted purchase requests will appear here when they need procurement approval." icon="approvals" title="No purchase requests to review" />}
    </section>
  </div>
}
