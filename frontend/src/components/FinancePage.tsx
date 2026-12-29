import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'
import { DetailModal } from './DetailModal'

type Project = { id: string; code: string; name: string; approved_budget: string }
type BudgetCategory = { id: string; organization: string; code: string; name: string; description: string; is_active: boolean }
type BudgetLine = { id: string; budget: string; category: string; category_name: string; description: string; amount: string }
type Budget = { id: string; project: string; original_amount: string; current_amount: string; status: string; currency: string; notes: string; lines: BudgetLine[] }
type Contract = { id: string; assignment: string; contract_number: string; value: string; status: string }
type Revision = { id: string; budget: string; previous_amount: string; revised_amount: string; reason: string; status: string }
type Expense = { id: string; project: string; category: string; description: string; amount: string; incurred_on: string; reference: string; status: string }
type PaymentRequest = { id: string; project: string; category: string; contract: string | null; payee_name: string; invoice_reference: string; description: string; amount: string; requested_on: string; due_date: string | null; status: string; decision_note: string }
type ContractorPayment = { id: string; payment_request: string; contract: string; amount: string; paid_on: string; payment_reference: string }
type ApprovalDefinition = { id: string; name: string; record_type: string; minimum_amount: string; maximum_amount: string | null; approver_permission: string; approval_level: number; is_active: boolean }
type ApprovalDecision = { decision: string; reviewer_name: string; comment: string; decided_at: string }
type ApprovalStep = { id: string; definition_name: string; approval_level: number; approver_permission: string; status: string; decision: ApprovalDecision | null }
export type ApprovalRequest = { id: string; organization: string; project: string; project_name: string; record_type: string; source_label: string; amount: string; status: string; current_level: number; requester_name: string; submitted_at: string; steps: ApprovalStep[]; can_decide: boolean; can_cancel: boolean }
type FinancialSummary = { project_id: string; project_code: string; project_name: string; currency: string; original_approved_budget: string; approved_revision_count: number; approved_revision_adjustment: string; current_approved_budget: string; approved_expenses: string; contractor_payments_recorded: string; total_recorded_expenditure: string; pending_payment_request_count: number; pending_payment_request_amount: string; approved_unpaid_payment_request_count: number; approved_unpaid_payment_request_amount: string; remaining_budget: string; budget_utilization_percentage: string | null }
type Props = { organizationId: string; organizationName: string; projects: Project[]; permissions: Set<string>; activeProjectId?: string }
type Tab = 'summary' | 'approval-queue' | 'categories' | 'budgets' | 'allocations' | 'revisions' | 'expenses' | 'payments' | 'paid' | 'approvals'
type FinanceRecordTab = Exclude<Tab, 'summary' | 'approval-queue'>
type EditableResource = 'budget-categories' | 'budgets' | 'budget-lines' | 'expenses' | 'payment-requests' | 'approval-definitions'
type FinanceEdit = { tab: FinanceRecordTab; resource: EditableResource; id: string; values: Record<string, string> }
export type ApprovalAction = 'approve' | 'reject' | 'return'

function errMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The finance service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

function localDate() {
  const value = new Date()
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}

function financeMoney(amount: string | number, currency = 'GHS') {
  return `${currency} ${Number(amount).toLocaleString('en-GH', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function FinancePage({ organizationId, organizationName, projects, permissions, activeProjectId }: Props) {
  const canView = permissions.has('finance-view') || permissions.has('finance-manage')
  const canManage = permissions.has('finance-manage')
  const canSubmit = permissions.has('payments-submit')
  const canPay = permissions.has('payments-approve') || canManage
  const canApproveBudgets = permissions.has('budgets-approve')
  const canConfigure = permissions.has('approvals-configure')
  const canReadApprovalQueue = canView || canSubmit || canPay || canApproveBudgets || permissions.has('approvals-review')
  const [categories, setCategories] = useState<BudgetCategory[]>([])
  const [contracts, setContracts] = useState<Contract[]>([])
  const [budgets, setBudgets] = useState<Budget[]>([])
  const [revisions, setRevisions] = useState<Revision[]>([])
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [paymentRequests, setPaymentRequests] = useState<PaymentRequest[]>([])
  const [payments, setPayments] = useState<ContractorPayment[]>([])
  const [definitions, setDefinitions] = useState<ApprovalDefinition[]>([])
  const [summaries, setSummaries] = useState<FinancialSummary[]>([])
  const [approvalRequests, setApprovalRequests] = useState<ApprovalRequest[]>([])
  const [tab, setTab] = useState<Tab>(canView ? 'budgets' : 'approval-queue')
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<FinanceEdit | null>(null)
  const [paymentEntryMode, setPaymentEntryMode] = useState<'request' | 'record'>('request')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [approvalBusyId, setApprovalBusyId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [selectedPaymentRequestId, setSelectedPaymentRequestId] = useState('')
  const [selectedProjectId, setSelectedProjectId] = useState(activeProjectId ?? projects[0]?.id ?? '')
  const [expenseCategoryId, setExpenseCategoryId] = useState('')
  const [showInlineCategory, setShowInlineCategory] = useState(false)
  const [inlineCategoryName, setInlineCategoryName] = useState('')
  const [inlineCategoryCode, setInlineCategoryCode] = useState('')
  const [inlineCategorySaving, setInlineCategorySaving] = useState(false)
  const [selectedDetail, setSelectedDetail] = useState<
    | { kind: 'budget'; record: Budget }
    | { kind: 'expense'; record: Expense }
    | { kind: 'payment'; record: PaymentRequest }
    | null
  >(null)
  const fieldValue = (name: string, fallback = '') => editing?.tab === tab
    ? editing.values[name] ?? fallback
    : fallback

  useEffect(() => {
    if (activeProjectId && projects.some((project) => project.id === activeProjectId)) {
      setSelectedProjectId(activeProjectId)
    }
  }, [activeProjectId, projects])

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const org = encodeURIComponent(organizationId)
      const noRows = Promise.resolve([])
      const [categoryRows, budgetRows, revisionRows, expenseRows, requestRows, paymentRows, definitionRows, contractRows, summaryRows, approvalRows] = await Promise.all([
        canView || canApproveBudgets || canSubmit || canPay ? apiList<BudgetCategory>(`/api/finance/budget-categories/?organization=${org}&page_size=100`, signal) : noRows,
        canView || canApproveBudgets ? apiList<Budget>(`/api/finance/budgets/?page_size=100`, signal) : noRows,
        canView || canApproveBudgets ? apiList<Revision>('/api/finance/budget-revisions/?page_size=100', signal) : noRows,
        canView || canPay ? apiList<Expense>('/api/finance/expenses/?page_size=100', signal) : noRows,
        canView || canSubmit || canPay ? apiList<PaymentRequest>('/api/finance/payment-requests/?page_size=100', signal) : noRows,
        canView || canPay ? apiList<ContractorPayment>('/api/finance/contractor-payments/?page_size=100', signal) : noRows,
        canConfigure ? apiList<ApprovalDefinition>(`/api/finance/approval-definitions/?organization=${org}&page_size=100`, signal) : noRows,
        canView ? apiList<Contract>('/api/contractors/contracts/?page_size=100', signal) : noRows,
        canView ? apiList<FinancialSummary>(`/api/finance/summaries/?page_size=100`, signal) : noRows,
        canReadApprovalQueue ? apiList<ApprovalRequest>('/api/finance/approval-requests/?page_size=100', signal) : noRows,
      ])
      const scopedBudgets = unwrapList(budgetRows as Budget[])
      const budgetIds = new Set(scopedBudgets.map((item) => item.id))
      const scopedRequests = unwrapList(requestRows as PaymentRequest[])
      const requestIds = new Set(scopedRequests.map((item) => item.id))
      setCategories(unwrapList(categoryRows as BudgetCategory[])); setBudgets(scopedBudgets)
      setRevisions(unwrapList(revisionRows as Revision[]).filter((item) => budgetIds.has(item.budget)))
      setExpenses(unwrapList(expenseRows as Expense[]))
      setPaymentRequests(scopedRequests); setPayments(unwrapList(paymentRows as ContractorPayment[]).filter((item) => requestIds.has(item.payment_request)))
      setDefinitions(unwrapList(definitionRows as ApprovalDefinition[])); setContracts(unwrapList(contractRows as Contract[]))
      setSummaries(unwrapList(summaryRows as FinancialSummary[]))
      setApprovalRequests(unwrapList(approvalRows as ApprovalRequest[]))
      setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, canView, canSubmit, canPay, canApproveBudgets, canConfigure, canReadApprovalQueue])

  // oxlint-disable-next-line react/set-state-in-effect -- Finance records are committed after the API calls complete.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  function editRecord(record: FinanceEdit) {
    setTab(record.tab)
    if (record.tab === 'payments') setPaymentEntryMode('request')
    setEditing(record)
    setShowForm(true)
    setError('')
    setNotice('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form.entries())
    let path = ''
    let payload: Record<string, unknown> = values
    if (tab === 'categories') { path = '/api/finance/budget-categories/'; payload = { ...values, organization: organizationId } }
    else if (tab === 'budgets') { path = '/api/finance/budgets/'; payload = values }
    else if (tab === 'allocations') { path = '/api/finance/budget-lines/'; payload = values }
    else if (tab === 'revisions') { path = '/api/finance/budget-revisions/'; payload = values }
    else if (tab === 'expenses') { path = '/api/finance/expenses/'; payload = values }
    else if (tab === 'payments' && paymentEntryMode === 'request') { path = '/api/finance/payment-requests/'; payload = { ...values, contract: values.contract || null, due_date: values.due_date || null } }
    else if (tab === 'payments' && paymentEntryMode === 'record') { path = '/api/finance/contractor-payments/'; const request = paymentRequests.find((item) => item.id === values.payment_request); payload = { ...values, contract: request?.contract, amount: request?.amount } }
    else if (tab === 'approvals') { path = '/api/finance/approval-definitions/'; payload = { ...values, organization: organizationId, maximum_amount: values.maximum_amount || null, approval_level: Number(values.approval_level) } }
    if (editing) path = `/api/finance/${editing.resource}/${editing.id}/`
    try {
      await apiRequest(path, { method: editing ? 'PATCH' : 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setEditing(null); setNotice(editing ? 'Finance record updated.' : 'Finance record saved.'); await reload()
    } catch (cause) { setError(errMessage(cause)) } finally { setSaving(false) }
  }

  async function transition(resource: string, id: string, action: string, payload: Record<string, unknown> = {}) {
    try {
      await apiRequest(`/api/finance/${resource}/${id}/${action}/`, { method: 'POST', body: JSON.stringify(payload) })
      setNotice(action === 'approve' ? 'Approval decision recorded.' : action === 'reject' ? 'Record rejected.' : action === 'return' ? 'Record returned for revision.' : 'Record submitted for approval.')
      setError(''); await reload()
    } catch (cause) { setError(errMessage(cause)) }
  }

  async function decideApproval(id: string, action: ApprovalAction, comment: string) {
    setApprovalBusyId(id); setError(''); setNotice('')
    try {
      const pathAction = action === 'return' ? 'return' : action
      const updated = await apiRequest<ApprovalRequest>(`/api/finance/approval-requests/${id}/${pathAction}/`, {
        method: 'POST',
        body: JSON.stringify({ comment }),
      })
      setApprovalRequests((current) => current.map((request) => request.id === id ? updated : request))
      await reload()
      setNotice(action === 'approve'
        ? updated.status === 'approved' ? 'Approval completed.' : `Approval recorded; request advanced to level ${updated.current_level}.`
        : action === 'reject' ? 'Approval request rejected.' : 'Approval request returned for revision.')
      return true
    } catch (cause) {
      setError(errMessage(cause))
      return false
    } finally {
      setApprovalBusyId('')
    }
  }

  async function createInlineCategory() {
    if (!canManage) return
    setInlineCategorySaving(true)
    setError('')
    try {
      const created = await apiRequest<BudgetCategory>('/api/finance/budget-categories/', {
        method: 'POST',
        body: JSON.stringify({
          organization: organizationId,
          name: inlineCategoryName.trim(),
          code: inlineCategoryCode.trim(),
          description: '',
          is_active: true,
        }),
      })
      setCategories((current) => {
        const exists = current.some((category) => category.id === created.id)
        return exists ? current : [...current, created]
      })
      setExpenseCategoryId(created.id)
      setInlineCategoryName('')
      setInlineCategoryCode('')
      setShowInlineCategory(false)
      setNotice(`Budget category ${created.name} created and selected.`)
    } catch (cause) {
      setError(errMessage(cause))
    } finally {
      setInlineCategorySaving(false)
    }
  }

  async function cancelApproval(id: string) {
    setApprovalBusyId(id); setError(''); setNotice('')
    try {
      const updated = await apiRequest<ApprovalRequest>(`/api/finance/approval-requests/${id}/cancel/`, {
        method: 'POST',
        body: JSON.stringify({ comment: '' }),
      })
      setApprovalRequests((current) => current.map((request) => request.id === id ? updated : request))
      await reload()
      setNotice('Approval request cancelled. The related finance record has been withdrawn.')
      return true
    } catch (cause) {
      setError(errMessage(cause))
      return false
    } finally {
      setApprovalBusyId('')
    }
  }

  const project = (id: string) => projects.find((item) => item.id === id)
  const rowCounts: Record<Tab, number> = { summary: summaries.length, 'approval-queue': approvalRequests.length, categories: categories.length, budgets: budgets.length, allocations: budgets.reduce((total, item) => total + item.lines.length, 0), revisions: revisions.length, expenses: expenses.length, payments: paymentRequests.length, paid: payments.length, approvals: definitions.length }
  const canCreate = tab === 'categories' ? canManage : tab === 'budgets' || tab === 'allocations' ? canManage : tab === 'revisions' ? canManage : tab === 'expenses' ? canManage : tab === 'payments' ? paymentEntryMode === 'request' ? canSubmit || canManage : canPay : tab === 'approvals' ? canConfigure : false
  const rows = rowCounts[tab]
  const financeTabs: Array<[Tab, string]> = [
    ...(canView ? [['summary', 'Summary'] as [Tab, string]] : []),
    ...(canReadApprovalQueue ? [['approval-queue', 'Approval queue'] as [Tab, string]] : []),
    ...(canView || canApproveBudgets ? [['budgets', 'Budgets'] as [Tab, string]] : []),
    ...(canView || canManage ? [['allocations', 'Budget categories'] as [Tab, string]] : []),
    ...(canView || canApproveBudgets ? [['revisions', 'Revisions'] as [Tab, string]] : []),
    ...(canView || canPay ? [['expenses', 'Expenses'] as [Tab, string]] : []),
    ...(canView || canSubmit || canPay ? [['payments', 'Payment requests'] as [Tab, string]] : []),
    ...(canView || canPay ? [['paid', 'Contractor payments'] as [Tab, string]] : []),
    ...(canView || canManage ? [['categories', 'Categories'] as [Tab, string]] : []),
    ...(canConfigure ? [['approvals', 'Approval rules'] as [Tab, string]] : []),
  ]
  const tabHeading = tab === 'summary' ? 'Financial summary' : tab === 'approval-queue' ? 'Approval queue' : tab === 'approvals' ? 'Approval rules' : tab[0].toUpperCase() + tab.slice(1)
  const scopedBudgets = budgets.filter((item) => !selectedProjectId || item.project === selectedProjectId)
  const scopedBudgetIds = new Set(scopedBudgets.map((item) => item.id))
  const scopedExpenses = expenses.filter((item) => !selectedProjectId || item.project === selectedProjectId)
  const scopedRequests = paymentRequests.filter((item) => !selectedProjectId || item.project === selectedProjectId)
  const scopedRevisions = revisions.filter((item) => scopedBudgetIds.has(item.budget))
  const scopedSummaries = summaries.filter((item) => !selectedProjectId || item.project_id === selectedProjectId)
  const scopedApprovalRequests = approvalRequests.filter((item) => !selectedProjectId || item.project === selectedProjectId)

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Finance</h1><p>Budgets, expenses, payment requests, approvals, and project financial summaries.</p></div>{canCreate && <button className="button-primary" onClick={() => { setShowForm((open) => !open); setEditing(null) }} type="button">{showForm ? 'Close form' : tab === 'categories' ? 'Add category' : tab === 'budgets' ? 'New project budget' : tab === 'allocations' ? 'Add budget allocation' : tab === 'revisions' ? 'Request revision' : tab === 'expenses' ? 'New expense' : tab === 'approvals' ? 'New approval rule' : paymentEntryMode === 'request' ? 'New payment request' : 'Record contractor payment'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="planning-project-context">
      <label>Project
        <select aria-label="Finance project" value={selectedProjectId} onChange={(event) => { setSelectedProjectId(event.target.value); setShowForm(false); setEditing(null) }}>
          {projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}
        </select>
      </label>
      {selectedProjectId && <span className="project-meta">Showing finance records for {project(selectedProjectId)?.name}</span>}
    </div>
    <div className="module-tabs" role="tablist" aria-label="Finance sections">{financeTabs.map(([id, label]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false); setEditing(null); setPaymentEntryMode('request') }} role="tab" type="button">{label}</button>)}</div>
    {tab === 'payments' && canPay && <div className="module-tabs secondary-tabs" role="group" aria-label="Payment actions"><button className={paymentEntryMode === 'request' ? 'active' : ''} onClick={() => { setPaymentEntryMode('request'); setShowForm(false); setEditing(null) }} type="button">Requests</button><button className={paymentEntryMode === 'record' ? 'active' : ''} onClick={() => { setPaymentEntryMode('record'); setShowForm(false); setEditing(null) }} type="button">Record payment</button></div>}
    {showForm && canCreate && <form className="panel api-form" key={editing?.id ?? `${tab}-${paymentEntryMode}`} onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">{editing ? 'EDIT FINANCE RECORD' : 'FINANCIAL CONTROL'}</span><h2>{editing ? `Edit ${tab === 'categories' ? 'budget category' : tab === 'budgets' ? 'project budget' : tab === 'allocations' ? 'budget allocation' : tab === 'expenses' ? 'expense' : tab === 'approvals' ? 'approval rule' : 'payment request'}` : tab === 'categories' ? 'Budget category' : tab === 'budgets' ? 'Project budget' : tab === 'allocations' ? 'Budget category allocation' : tab === 'revisions' ? 'Budget revision request' : tab === 'expenses' ? 'Project expense' : tab === 'approvals' ? 'Approval definition' : paymentEntryMode === 'request' ? 'Payment request' : 'Record contractor payment'}</h2></div></div><div className="api-form-grid">
      {tab === 'categories' && <><label>Category name<input name="name" required defaultValue={fieldValue('name')} /></label><label>Code<input name="code" required defaultValue={fieldValue('code')} /></label><label className="api-form-wide">Description<textarea name="description" rows={2} defaultValue={fieldValue('description')} /></label><label>Status<select name="is_active" defaultValue={fieldValue('is_active', 'true')}><option value="true">Active</option><option value="false">Inactive</option></select></label></>}
      {tab === 'budgets' && <><label>Project<select name="project" required defaultValue={fieldValue('project', selectedProjectId)}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label><label>Approved budget (GHS)<input name="original_amount" min="0" required step="0.01" type="number" defaultValue={fieldValue('original_amount')} /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} defaultValue={fieldValue('notes')} /></label></>}
      {tab === 'allocations' && <><label>Project budget<select name="budget" required defaultValue={fieldValue('budget')}><option value="">Select project budget</option>{budgets.filter((item) => ['draft', 'returned', 'rejected'].includes(item.status)).map((item) => <option key={item.id} value={item.id}>{project(item.project)?.name} · GHS {Number(item.original_amount).toLocaleString('en-GH')}</option>)}</select></label><label>Budget category<select name="category" required defaultValue={fieldValue('category')}><option value="">Select category</option>{categories.filter((item) => item.is_active || item.id === fieldValue('category')).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Allocated amount (GHS)<input name="amount" min="0" required step="0.01" type="number" defaultValue={fieldValue('amount')} /></label><label className="api-form-wide">Description<input name="description" defaultValue={fieldValue('description')} /></label></>}
      {tab === 'revisions' && <><label>Approved budget<select name="budget" required defaultValue=""><option value="">Select budget</option>{budgets.filter((item) => item.status === 'approved').map((item) => <option key={item.id} value={item.id}>{project(item.project)?.name} · GHS {Number(item.current_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</option>)}</select></label><label>Revised amount (GHS)<input name="revised_amount" min="0" required step="0.01" type="number" /></label><label className="api-form-wide">Reason<textarea name="reason" required rows={2} /></label></>}
      {tab === 'expenses' && <>
        <label>Project<select name="project" required defaultValue={fieldValue('project', selectedProjectId)}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
        <label>Budget category
          <select name="category" required value={editing ? fieldValue('category', expenseCategoryId) : expenseCategoryId} onChange={(event) => setExpenseCategoryId(event.target.value)}>
            <option value="">Select category</option>
            {categories.filter((item) => item.is_active || item.id === fieldValue('category')).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          {canManage && <button className="text-button" onClick={() => setShowInlineCategory((open) => !open)} type="button">{showInlineCategory ? 'Cancel new category' : '+ Add category'}</button>}
        </label>
        {showInlineCategory && canManage && <div className="api-form api-form-wide inline-category-form">
          <label>Category name<input required value={inlineCategoryName} onChange={(event) => setInlineCategoryName(event.target.value)} /></label>
          <label>Category code<input required value={inlineCategoryCode} onChange={(event) => setInlineCategoryCode(event.target.value)} placeholder="site-mobilization" /></label>
          <button className="button-secondary" disabled={inlineCategorySaving || !inlineCategoryName.trim() || !inlineCategoryCode.trim()} onClick={() => void createInlineCategory()} type="button">{inlineCategorySaving ? 'Saving…' : 'Create & select'}</button>
        </div>}
        <label>Description<input name="description" required defaultValue={fieldValue('description')} /></label>
        <label>Amount (GHS)<input name="amount" min="0" required step="0.01" type="number" defaultValue={fieldValue('amount')} /></label>
        <label>Incurred on<input name="incurred_on" required type="date" defaultValue={fieldValue('incurred_on', localDate())} /></label>
        <label>Reference<input name="reference" defaultValue={fieldValue('reference')} /></label>
      </>}
      {tab === 'payments' && paymentEntryMode === 'request' && <><label>Project<select name="project" required defaultValue={fieldValue('project', selectedProjectId)}><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label><label>Budget category<select name="category" required defaultValue={fieldValue('category')}><option value="">Select category</option>{categories.filter((item) => item.is_active || item.id === fieldValue('category')).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Payee name<input name="payee_name" required defaultValue={fieldValue('payee_name')} /></label><label>Invoice reference<input name="invoice_reference" defaultValue={fieldValue('invoice_reference')} /></label><label>Amount (GHS)<input name="amount" min="0.01" required step="0.01" type="number" defaultValue={fieldValue('amount')} /></label><label>Requested on<input name="requested_on" required type="date" defaultValue={fieldValue('requested_on', localDate())} /></label><label>Due date<input name="due_date" type="date" defaultValue={fieldValue('due_date')} /></label><label>Contract (optional)<select name="contract" defaultValue={fieldValue('contract')}><option value="">No contract</option>{fieldValue('contract') && !contracts.some((item) => item.id === fieldValue('contract')) && <option value={fieldValue('contract')}>Current contract</option>}{contracts.map((item) => <option key={item.id} value={item.id}>{item.contract_number} · GHS {Number(item.value).toLocaleString('en-GH')}</option>)}</select></label><label className="api-form-wide">Description<input name="description" required defaultValue={fieldValue('description')} /></label></>}
      {tab === 'payments' && paymentEntryMode === 'record' && <><label>Approved contractor payment request<select name="payment_request" onChange={(event) => setSelectedPaymentRequestId(event.target.value)} required value={selectedPaymentRequestId}><option value="">Select approved request</option>{paymentRequests.filter((item) => item.status === 'approved' && item.contract).map((item) => <option key={item.id} value={item.id}>{item.payee_name} · GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</option>)}</select></label><label>Contract number<input readOnly value={contracts.find((contract) => contract.id === paymentRequests.find((item) => item.id === selectedPaymentRequestId)?.contract)?.contract_number ?? 'Select a payment request'} /></label><label>Approved amount (GHS)<input readOnly value={paymentRequests.find((item) => item.id === selectedPaymentRequestId)?.amount ?? ''} /></label><label>Paid on<input name="paid_on" required type="date" defaultValue={localDate()} /></label><label>Payment reference<input name="payment_reference" required /></label><input name="payment_request" type="hidden" value={selectedPaymentRequestId} /></>}
      {tab === 'approvals' && <><label>Definition name<input name="name" required defaultValue={fieldValue('name')} /></label><label>Record type<select name="record_type" defaultValue={fieldValue('record_type', 'payment_request')}><option value="budget">Project budget</option><option value="budget_revision">Budget revision</option><option value="expense">Expense</option><option value="payment_request">Payment request</option></select></label><label>Minimum amount<input name="minimum_amount" min="0" required step="0.01" type="number" defaultValue={fieldValue('minimum_amount', '0')} /></label><label>Maximum amount (optional)<input name="maximum_amount" min="0" step="0.01" type="number" defaultValue={fieldValue('maximum_amount')} /></label><label>Approver permission<select name="approver_permission" defaultValue={fieldValue('approver_permission', 'payments-approve')}><option value="payments-approve">Payments approve</option><option value="budgets-approve">Budgets approve</option><option value="approvals-review">Approvals review</option></select></label><label>Approval level<input name="approval_level" min="1" required type="number" defaultValue={fieldValue('approval_level', '1')} /></label><label>Status<select name="is_active" defaultValue={fieldValue('is_active', 'true')}><option value="true">Active</option><option value="false">Inactive</option></select></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); setEditing(null) }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : editing ? 'Save changes' : 'Save record'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">{tab === 'summary' ? 'PROJECT FINANCIAL POSITION' : tab === 'approval-queue' ? 'FINANCIAL REVIEW WORKFLOW' : 'LIVE FINANCE RECORDS'}</span><h2>{tabHeading}</h2></div><span className="record-count">{rows} {tab === 'summary' ? 'projects' : tab === 'approval-queue' ? 'requests' : 'records'}</span></div>{loading ? <p className="api-loading">Loading finance records…</p> : tab === 'summary' ? <FinancialSummary summaries={scopedSummaries} /> : tab === 'approval-queue' ? <ApprovalQueue requests={scopedApprovalRequests} busyId={approvalBusyId} onDecision={decideApproval} onCancel={cancelApproval} /> : <FinanceTable tab={tab} categories={categories} budgets={scopedBudgets} revisions={scopedRevisions} expenses={scopedExpenses} requests={scopedRequests} payments={payments} definitions={definitions} projects={projects} permissions={permissions} onTransition={transition} onEdit={editRecord} onReload={() => void reload()} onView={(kind, record) => {
        if (kind === 'budget') setSelectedDetail({ kind: 'budget', record: record as Budget })
        if (kind === 'expense') setSelectedDetail({ kind: 'expense', record: record as Expense })
        if (kind === 'payment') setSelectedDetail({ kind: 'payment', record: record as PaymentRequest })
      }} />}
    </section>
    <DetailModal
      open={Boolean(selectedDetail)}
      eyebrow={selectedDetail ? 'FINANCE' : undefined}
      title={selectedDetail?.kind === 'budget' ? project(selectedDetail.record.project)?.name ?? 'Project budget' : selectedDetail?.kind === 'expense' ? selectedDetail.record.description : selectedDetail?.record.payee_name ?? ''}
      fields={selectedDetail?.kind === 'budget'
        ? [
            { label: 'Project', value: project(selectedDetail.record.project)?.name ?? '—' },
            { label: 'Original', value: financeMoney(selectedDetail.record.original_amount, selectedDetail.record.currency) },
            { label: 'Current', value: financeMoney(selectedDetail.record.current_amount, selectedDetail.record.currency) },
            { label: 'Status', value: selectedDetail.record.status },
            { label: 'Notes', value: selectedDetail.record.notes || '—' },
          ]
        : selectedDetail?.kind === 'expense'
          ? [
              { label: 'Project', value: project(selectedDetail.record.project)?.name ?? '—' },
              { label: 'Amount', value: financeMoney(selectedDetail.record.amount) },
              { label: 'Incurred on', value: selectedDetail.record.incurred_on },
              { label: 'Reference', value: selectedDetail.record.reference || '—' },
              { label: 'Status', value: selectedDetail.record.status },
            ]
          : selectedDetail
            ? [
                { label: 'Project', value: project(selectedDetail.record.project)?.name ?? '—' },
                { label: 'Payee', value: selectedDetail.record.payee_name },
                { label: 'Amount', value: financeMoney(selectedDetail.record.amount) },
                { label: 'Invoice', value: selectedDetail.record.invoice_reference || '—' },
                { label: 'Status', value: selectedDetail.record.status },
              ]
            : []}
      onClose={() => setSelectedDetail(null)}
    />
  </div>
}

function FinancialSummary({ summaries }: { summaries: FinancialSummary[] }) {
  if (!summaries.length) return <EmptyState description="Financial summaries are available for projects in your assigned scope." icon="finance" title="No project summaries" />

  const totals = summaries.reduce((result, item) => ({
    budget: result.budget + Number(item.current_approved_budget),
    recorded: result.recorded + Number(item.total_recorded_expenditure),
    pending: result.pending + Number(item.pending_payment_request_amount),
    approvedUnpaid: result.approvedUnpaid + Number(item.approved_unpaid_payment_request_amount),
    remaining: result.remaining + Number(item.remaining_budget),
    pendingCount: result.pendingCount + item.pending_payment_request_count,
  }), { budget: 0, recorded: 0, pending: 0, approvedUnpaid: 0, remaining: 0, pendingCount: 0 })
  const utilization = totals.budget > 0 ? `${((totals.budget - totals.remaining) / totals.budget * 100).toFixed(1)}%` : 'Not available'

  return <>
    <div className="finance-summary-grid">
      <article className="metric-card"><span className="metric-label">Current approved budget</span><strong className="metric-value">{financeMoney(totals.budget)}</strong><span className="metric-change">{summaries.length} assigned projects</span></article>
      <article className="metric-card"><span className="metric-label">Recorded expenditure</span><strong className="metric-value">{financeMoney(totals.recorded)}</strong><span className="metric-change">Approved expenses and recorded payments</span></article>
      <article className="metric-card"><span className="metric-label">Pending requests</span><strong className="metric-value">{financeMoney(totals.pending)}</strong><span className="metric-change">{totals.pendingCount} requests awaiting approval</span></article>
      <article className="metric-card"><span className="metric-label">Approved, unpaid</span><strong className="metric-value">{financeMoney(totals.approvedUnpaid)}</strong><span className="metric-change">Approved payment requests not yet recorded as paid</span></article>
      <article className="metric-card"><span className="metric-label">Remaining budget</span><strong className="metric-value">{financeMoney(totals.remaining)}</strong><span className="metric-change">After approved expenses and payment commitments</span></article>
      <article className="metric-card"><span className="metric-label">Budget utilization</span><strong className="metric-value">{utilization}</strong><span className="metric-change">Weighted across current approved budgets</span></article>
    </div>
    <p className="finance-summary-note">Approved and paid payment requests reserve project budget; recorded contractor payments are shown separately in expenditure.</p>
    <div className="table-scroll"><table className="project-table expanded"><thead><tr><th>Project</th><th>Current approved budget</th><th>Recorded expenditure</th><th>Pending requests</th><th>Approved, unpaid</th><th>Remaining budget</th><th>Utilization</th></tr></thead><tbody>
      {summaries.map((item) => <tr key={item.project_id}><td><strong>{item.project_code}</strong><br />{item.project_name}</td><td>{financeMoney(item.current_approved_budget, item.currency)}<small className="finance-summary-detail">Original {financeMoney(item.original_approved_budget, item.currency)} · {item.approved_revision_count} revisions · adjustment {financeMoney(item.approved_revision_adjustment, item.currency)}</small></td><td>{financeMoney(item.total_recorded_expenditure, item.currency)}</td><td>{item.pending_payment_request_count} · {financeMoney(item.pending_payment_request_amount, item.currency)}</td><td>{item.approved_unpaid_payment_request_count} · {financeMoney(item.approved_unpaid_payment_request_amount, item.currency)}</td><td>{financeMoney(item.remaining_budget, item.currency)}</td><td>{item.budget_utilization_percentage === null ? 'Not available' : `${item.budget_utilization_percentage}%`}</td></tr>)}
    </tbody></table></div>
  </>
}

export function ApprovalQueue(props: { requests: ApprovalRequest[]; busyId: string; onDecision: (id: string, action: ApprovalAction, comment: string) => Promise<boolean>; onCancel: (id: string) => Promise<boolean> }) {
  const [filter, setFilter] = useState<'all' | 'actionable'>('all')
  const [reviewingId, setReviewingId] = useState('')
  const [comment, setComment] = useState('')
  const [commentError, setCommentError] = useState('')
  const [confirmCancelId, setConfirmCancelId] = useState('')
  const visibleRequests = filter === 'actionable' ? props.requests.filter((request) => request.can_decide) : props.requests

  async function submitDecision(request: ApprovalRequest, action: ApprovalAction) {
    if (action !== 'approve' && !comment.trim()) {
      setCommentError('Enter a reason before returning or rejecting this request.')
      return
    }
    setCommentError('')
    if (await props.onDecision(request.id, action, comment.trim())) {
      setReviewingId('')
      setComment('')
    }
  }

  async function cancelRequest(request: ApprovalRequest) {
    if (await props.onCancel(request.id)) setConfirmCancelId('')
  }

  return <>
    <div className="module-tabs secondary-tabs" aria-label="Filter approval requests" role="group">
      <button aria-pressed={filter === 'all'} className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')} type="button">All requests</button>
      <button aria-pressed={filter === 'actionable'} className={filter === 'actionable' ? 'active' : ''} onClick={() => setFilter('actionable')} type="button">Needs my action</button>
    </div>
    {visibleRequests.length ? <div className="table-scroll"><table className="project-table expanded finance-approval-table"><thead><tr><th>Project / record</th><th>Requested by</th><th>Amount</th><th>Status</th><th>Routing and history</th><th>Actions</th></tr></thead><tbody>
      {visibleRequests.map((request) => <tr key={request.id}>
        <td data-label="Project / record"><strong>{request.project_name}</strong><small className="finance-summary-detail">{request.record_type.replaceAll('_', ' ')} · {request.source_label || 'Finance record'}</small><small className="finance-summary-detail">Submitted {new Date(request.submitted_at).toLocaleDateString('en-GH')}</small></td>
        <td data-label="Requested by">{request.requester_name || 'Unknown requester'}</td>
        <td data-label="Amount">{financeMoney(request.amount)}</td>
        <td data-label="Status"><span className={`status-badge ${request.status.replaceAll('_', '-')}`}>{request.status.replaceAll('_', ' ')}</span><small className="finance-summary-detail">Current level {request.current_level}</small></td>
        <td data-label="Routing and history"><details className="finance-approval-history"><summary>{request.steps.length} approval {request.steps.length === 1 ? 'step' : 'steps'}</summary><ol>{request.steps.map((step) => <li key={step.id}><strong>Level {step.approval_level} · {step.definition_name}</strong><span className="finance-summary-detail">{step.approver_permission.replaceAll('-', ' ')} · {step.status.replaceAll('_', ' ')}</span>{step.decision && <span className="finance-summary-detail">{step.decision.decision.replaceAll('_', ' ')} by {step.decision.reviewer_name || 'reviewer'} · {new Date(step.decision.decided_at).toLocaleDateString('en-GH')}{step.decision.comment ? ` · “${step.decision.comment}”` : ''}</span>}</li>)}</ol></details></td>
        <td data-label="Actions"><div className="finance-approval-actions">
          {request.can_decide && <button className="text-button" disabled={props.busyId === request.id} onClick={() => { setReviewingId(reviewingId === request.id ? '' : request.id); setComment(''); setCommentError('') }} type="button">{reviewingId === request.id ? 'Close review' : 'Review request'}</button>}
          {request.can_cancel && <button className="text-button danger-text" disabled={props.busyId === request.id} onClick={() => setConfirmCancelId(confirmCancelId === request.id ? '' : request.id)} type="button">Cancel request</button>}
          {reviewingId === request.id && request.can_decide && <div className="review-controls"><label>Decision note (required to reject or return)<textarea aria-label={`Decision note for ${request.source_label || request.record_type}`} onChange={(event) => { setComment(event.target.value); setCommentError('') }} rows={3} value={comment} /></label>{commentError && <span className="finance-validation-error" role="alert">{commentError}</span>}<div className="row-actions"><button className="text-button" disabled={props.busyId === request.id} onClick={() => void submitDecision(request, 'approve')} type="button">Approve</button><button className="text-button danger-text" disabled={props.busyId === request.id} onClick={() => void submitDecision(request, 'return')} type="button">Return</button><button className="text-button danger-text" disabled={props.busyId === request.id} onClick={() => void submitDecision(request, 'reject')} type="button">Reject</button></div></div>}
          {confirmCancelId === request.id && request.can_cancel && <div className="review-controls"><span>Cancel this approval request and withdraw the finance record?</span><div className="row-actions"><button className="text-button danger-text" disabled={props.busyId === request.id} onClick={() => void cancelRequest(request)} type="button">Confirm cancel</button><button className="text-button" onClick={() => setConfirmCancelId('')} type="button">Keep request</button></div></div>}
        </div></td>
      </tr>)}
    </tbody></table></div> : <EmptyState description={filter === 'actionable' ? 'No visible financial requests are waiting for your decision.' : 'Submitted finance records and their approval history will appear here.'} icon="finance" title={filter === 'actionable' ? 'Nothing to review' : 'No approval requests'} />}
  </>
}

function FinanceTable(props: { tab: FinanceRecordTab; categories: BudgetCategory[]; budgets: Budget[]; revisions: Revision[]; expenses: Expense[]; requests: PaymentRequest[]; payments: ContractorPayment[]; definitions: ApprovalDefinition[]; projects: Project[]; permissions: Set<string>; onTransition: (resource: string, id: string, action: string, payload?: Record<string, unknown>) => void; onEdit: (record: FinanceEdit) => void; onReload: () => void; onView: (kind: 'budget' | 'expense' | 'payment', record: Budget | Expense | PaymentRequest) => void }) {
  const projectName = (id: string) => props.projects.find((item) => item.id === id)?.name ?? 'Project'
  const categoryName = (id: string) => props.categories.find((item) => item.id === id)?.name ?? 'Category'
  const canManageEditableRecord = (status: string) => props.permissions.has('finance-manage') && ['draft', 'returned', 'rejected'].includes(status)
  return <div className="table-scroll"><table className="project-table expanded"><thead>{props.tab === 'budgets' ? <tr><th>Project</th><th>Original</th><th>Current</th><th>Category allocations</th><th>Status</th><th>Actions</th></tr> : props.tab === 'allocations' ? <tr><th>Project</th><th>Category</th><th>Amount</th><th>Budget status</th><th>Actions</th></tr> : props.tab === 'revisions' ? <tr><th>Budget</th><th>Prior amount</th><th>Requested amount</th><th>Reason</th><th>Status</th><th>Actions</th></tr> : props.tab === 'expenses' ? <tr><th>Project</th><th>Expense</th><th>Category</th><th>Amount</th><th>Date</th><th>Status</th><th>Actions</th></tr> : props.tab === 'payments' ? <tr><th>Project</th><th>Payee</th><th>Purpose</th><th>Category</th><th>Amount</th><th>Status</th><th>Actions</th></tr> : props.tab === 'paid' ? <tr><th>Request</th><th>Contract</th><th>Amount</th><th>Paid date</th><th>Reference</th></tr> : props.tab === 'categories' ? <tr><th>Code</th><th>Category</th><th>Status</th><th>Actions</th></tr> : <tr><th>Approval rule</th><th>Record type</th><th>Amount band</th><th>Approver permission</th><th>Level</th><th>Status</th><th>Actions</th></tr>}</thead><tbody>
    {props.tab === 'budgets' && props.budgets.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>GHS {Number(item.original_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>GHS {Number(item.current_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.lines.map((line) => `${line.category_name}: GHS ${Number(line.amount).toLocaleString('en-GH')}`).join(' · ') || 'No categories'}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView('budget', item)} type="button">View</button>{canManageEditableRecord(item.status) && <button className="text-button" onClick={() => props.onEdit({ tab: 'budgets', resource: 'budgets', id: item.id, values: { project: item.project, original_amount: item.original_amount, notes: item.notes ?? '' } })} type="button">Edit</button>}{canManageEditableRecord(item.status) && <button className="text-button" onClick={() => props.onTransition('budgets', item.id, 'submit')} type="button">{item.status === 'draft' ? 'Submit for approval' : 'Resubmit for approval'}</button>} {canManageEditableRecord(item.status) && <button className="text-button danger-text" onClick={async () => { if (window.confirm(`Delete budget for ${projectName(item.project)}?`)) { await apiDelete(`/api/finance/budgets/${item.id}/`); props.onReload() } }} type="button">Delete</button>}</div></td></tr>)}
    {props.tab === 'revisions' && props.revisions.map((item) => <tr key={item.id}><td>{props.budgets.find((budget) => budget.id === item.budget) ? projectName(props.budgets.find((budget) => budget.id === item.budget)!.project) : 'Budget'}</td><td>GHS {Number(item.previous_amount).toLocaleString('en-GH')}</td><td>GHS {Number(item.revised_amount).toLocaleString('en-GH')}</td><td>{item.reason}</td><td>{item.status}</td><td /></tr>)}
    {props.tab === 'expenses' && props.expenses.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.description}</td><td>{categoryName(item.category)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.incurred_on}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView('expense', item)} type="button">View</button>{canManageEditableRecord(item.status) && <button className="text-button" onClick={() => props.onEdit({ tab: 'expenses', resource: 'expenses', id: item.id, values: { project: item.project, category: item.category, description: item.description, amount: item.amount, incurred_on: item.incurred_on, reference: item.reference ?? '' } })} type="button">Edit</button>}{canManageEditableRecord(item.status) && <button className="text-button" onClick={() => props.onTransition('expenses', item.id, 'submit')} type="button">{item.status === 'draft' ? 'Submit' : 'Resubmit'}</button>}{canManageEditableRecord(item.status) && <button className="text-button danger-text" onClick={async () => { if (window.confirm('Delete this expense?')) { await apiDelete(`/api/finance/expenses/${item.id}/`); props.onReload() } }} type="button">Delete</button>}</div></td></tr>)}
    {props.tab === 'payments' && props.requests.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.payee_name}</td><td>{item.description}</td><td>{categoryName(item.category)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView('payment', item)} type="button">View</button>{(props.permissions.has('payments-submit') || props.permissions.has('finance-manage')) && ['draft', 'rejected', 'returned'].includes(item.status) && <><button className="text-button" onClick={() => props.onEdit({ tab: 'payments', resource: 'payment-requests', id: item.id, values: { project: item.project, category: item.category, contract: item.contract ?? '', payee_name: item.payee_name, invoice_reference: item.invoice_reference ?? '', description: item.description, amount: item.amount, requested_on: item.requested_on, due_date: item.due_date ?? '' } })} type="button">Edit</button><button className="text-button" onClick={() => props.onTransition('payment-requests', item.id, 'submit')} type="button">{item.status === 'draft' ? 'Submit' : 'Resubmit'}</button><button className="text-button danger-text" onClick={async () => { if (window.confirm('Delete this payment request?')) { await apiDelete(`/api/finance/payment-requests/${item.id}/`); props.onReload() } }} type="button">Delete</button></>}</div></td></tr>)}
    {props.tab === 'paid' && props.payments.map((item) => <tr key={item.id}><td>{props.requests.find((request) => request.id === item.payment_request)?.payee_name ?? 'Payment request'}</td><td>{item.contract.slice(0, 8)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.paid_on}</td><td>{item.payment_reference}</td></tr>)}
    {props.tab === 'allocations' && props.budgets.flatMap((budget) => budget.lines.map((line) => <tr key={line.id}><td>{projectName(budget.project)}</td><td>{line.category_name}</td><td>GHS {Number(line.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{budget.status}</td><td>{canManageEditableRecord(budget.status) && <button className="text-button" onClick={() => props.onEdit({ tab: 'allocations', resource: 'budget-lines', id: line.id, values: { budget: line.budget, category: line.category, amount: line.amount, description: line.description ?? '' } })} type="button">Edit</button>}</td></tr>))}
    {props.tab === 'categories' && props.categories.map((item) => <tr key={item.id}><td>{item.code}</td><td>{item.name}</td><td>{item.is_active ? 'Active' : 'Inactive'}</td><td>{props.permissions.has('finance-manage') && <button className="text-button" onClick={() => props.onEdit({ tab: 'categories', resource: 'budget-categories', id: item.id, values: { code: item.code, name: item.name, description: item.description ?? '', is_active: String(item.is_active) } })} type="button">Edit</button>}</td></tr>)}
    {props.tab === 'approvals' && props.definitions.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.record_type.replaceAll('_', ' ')}</td><td>GHS {Number(item.minimum_amount).toLocaleString('en-GH')} – {item.maximum_amount !== null ? `GHS ${Number(item.maximum_amount).toLocaleString('en-GH')}` : 'No maximum'}</td><td>{item.approver_permission}</td><td>{item.approval_level}</td><td>{item.is_active ? 'Active' : 'Inactive'}</td><td>{props.permissions.has('approvals-configure') && <button className="text-button" onClick={() => props.onEdit({ tab: 'approvals', resource: 'approval-definitions', id: item.id, values: { name: item.name, record_type: item.record_type, minimum_amount: item.minimum_amount, maximum_amount: item.maximum_amount ?? '', approver_permission: item.approver_permission, approval_level: String(item.approval_level), is_active: String(item.is_active) } })} type="button">Edit</button>}</td></tr>)}
    </tbody></table>{(props.tab === 'budgets' ? props.budgets.length : props.tab === 'allocations' ? props.budgets.reduce((total, item) => total + item.lines.length, 0) : props.tab === 'revisions' ? props.revisions.length : props.tab === 'expenses' ? props.expenses.length : props.tab === 'payments' ? props.requests.length : props.tab === 'paid' ? props.payments.length : props.tab === 'categories' ? props.categories.length : props.definitions.length) === 0 && <EmptyState description="Finance entries are loaded from the finance API and filtered to your assigned projects." icon="finance" title="No records in this section" />}</div>
}
