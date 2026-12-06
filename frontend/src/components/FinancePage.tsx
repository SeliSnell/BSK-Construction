import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string; approved_budget: string }
type BudgetCategory = { id: string; organization: string; code: string; name: string; is_active: boolean }
type Budget = { id: string; project: string; original_amount: string; current_amount: string; status: string; currency: string; lines: { id: string; category: string; category_name: string; amount: string }[] }
type Contract = { id: string; assignment: string; contract_number: string; value: string; status: string }
type Revision = { id: string; budget: string; previous_amount: string; revised_amount: string; reason: string; status: string }
type Expense = { id: string; project: string; category: string; description: string; amount: string; incurred_on: string; status: string }
type PaymentRequest = { id: string; project: string; category: string; contract: string | null; payee_name: string; description: string; amount: string; requested_on: string; status: string; decision_note: string }
type ContractorPayment = { id: string; payment_request: string; contract: string; amount: string; paid_on: string; payment_reference: string }
type ApprovalDefinition = { id: string; name: string; record_type: string; minimum_amount: string; maximum_amount: string | null; approver_permission: string; approval_level: number; is_active: boolean }
type Props = { organizationId: string; organizationName: string; projects: Project[]; permissions: Set<string> }
type Tab = 'categories' | 'budgets' | 'allocations' | 'revisions' | 'expenses' | 'payments' | 'paid' | 'approvals'

function errMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The finance service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

function localDate() {
  const value = new Date()
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}

export function FinancePage({ organizationId, organizationName, projects, permissions }: Props) {
  const canView = permissions.has('finance-view') || permissions.has('finance-manage')
  const canManage = permissions.has('finance-manage')
  const canSubmit = permissions.has('payments-submit')
  const canPay = permissions.has('payments-approve') || canManage
  const canApproveBudgets = permissions.has('budgets-approve')
  const canConfigure = permissions.has('approvals-configure')
  const [categories, setCategories] = useState<BudgetCategory[]>([])
  const [contracts, setContracts] = useState<Contract[]>([])
  const [budgets, setBudgets] = useState<Budget[]>([])
  const [revisions, setRevisions] = useState<Revision[]>([])
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [paymentRequests, setPaymentRequests] = useState<PaymentRequest[]>([])
  const [payments, setPayments] = useState<ContractorPayment[]>([])
  const [definitions, setDefinitions] = useState<ApprovalDefinition[]>([])
  const [tab, setTab] = useState<Tab>('budgets')
  const [showForm, setShowForm] = useState(false)
  const [paymentEntryMode, setPaymentEntryMode] = useState<'request' | 'record'>('request')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [selectedPaymentRequestId, setSelectedPaymentRequestId] = useState('')
  const projectScope = projects.map((project) => project.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const org = encodeURIComponent(organizationId)
      const noRows = Promise.resolve([])
      const [categoryRows, budgetRows, revisionRows, expenseRows, requestRows, paymentRows, definitionRows, contractRows] = await Promise.all([
        canView || canApproveBudgets ? apiList<BudgetCategory>(`/api/finance/budget-categories/?organization=${org}&page_size=100`, signal) : noRows,
        canView || canApproveBudgets ? apiList<Budget>(`/api/finance/budgets/?page_size=100`, signal) : noRows,
        canView ? apiList<Revision>('/api/finance/budget-revisions/?page_size=100', signal) : noRows,
        canView ? apiList<Expense>('/api/finance/expenses/?page_size=100', signal) : noRows,
        canView || canSubmit || canPay ? apiList<PaymentRequest>('/api/finance/payment-requests/?page_size=100', signal) : noRows,
        canView || canPay ? apiList<ContractorPayment>('/api/finance/contractor-payments/?page_size=100', signal) : noRows,
        canConfigure ? apiList<ApprovalDefinition>(`/api/finance/approval-definitions/?organization=${org}&page_size=100`, signal) : noRows,
        canView ? apiList<Contract>('/api/contractors/contracts/?page_size=100', signal) : noRows,
      ])
      const projectIds = new Set(projectScope.split(',').filter(Boolean))
      const scopedBudgets = unwrapList(budgetRows as Budget[]).filter((item) => projectIds.has(item.project))
      const budgetIds = new Set(scopedBudgets.map((item) => item.id))
      const scopedRequests = unwrapList(requestRows as PaymentRequest[]).filter((item) => projectIds.has(item.project))
      const requestIds = new Set(scopedRequests.map((item) => item.id))
      setCategories(unwrapList(categoryRows as BudgetCategory[])); setBudgets(scopedBudgets)
      setRevisions(unwrapList(revisionRows as Revision[]).filter((item) => budgetIds.has(item.budget)))
      setExpenses(unwrapList(expenseRows as Expense[]).filter((item) => projectIds.has(item.project)))
      setPaymentRequests(scopedRequests); setPayments(unwrapList(paymentRows as ContractorPayment[]).filter((item) => requestIds.has(item.payment_request)))
      setDefinitions(unwrapList(definitionRows as ApprovalDefinition[])); setContracts(unwrapList(contractRows as Contract[])); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projectScope, canView, canSubmit, canPay, canApproveBudgets, canConfigure])

  // oxlint-disable-next-line react/set-state-in-effect -- Finance records are committed after the API calls complete.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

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
    try {
      await apiRequest(path, { method: 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setNotice('Finance record saved.'); await reload()
    } catch (cause) { setError(errMessage(cause)) } finally { setSaving(false) }
  }

  async function transition(resource: string, id: string, action: string, payload: Record<string, unknown> = {}) {
    try {
      await apiRequest(`/api/finance/${resource}/${id}/${action}/`, { method: 'POST', body: JSON.stringify(payload) })
      setNotice(action === 'approve' ? 'Record approved.' : action === 'reject' ? 'Record returned.' : 'Record submitted.')
      setError(''); await reload()
    } catch (cause) { setError(errMessage(cause)) }
  }

  const project = (id: string) => projects.find((item) => item.id === id)
  const rowCounts: Record<Tab, number> = { categories: categories.length, budgets: budgets.length, allocations: budgets.reduce((total, item) => total + item.lines.length, 0), revisions: revisions.length, expenses: expenses.length, payments: paymentRequests.length, paid: payments.length, approvals: definitions.length }
  const canCreate = tab === 'categories' ? canManage : tab === 'budgets' || tab === 'allocations' ? canManage : tab === 'revisions' ? canManage : tab === 'expenses' ? canManage : tab === 'payments' ? paymentEntryMode === 'request' ? canSubmit || canManage : canPay : tab === 'approvals' ? canConfigure : false
  const rows = rowCounts[tab]

  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Finance</h1><p>Budgets, revisions, expenses, payment requests, and approval rules from live records.</p></div>{canCreate && <button className="button-primary" onClick={() => setShowForm((open) => !open)} type="button">{showForm ? 'Close form' : tab === 'categories' ? 'Add category' : tab === 'budgets' ? 'New project budget' : tab === 'allocations' ? 'Add budget allocation' : tab === 'revisions' ? 'Request revision' : tab === 'expenses' ? 'New expense' : tab === 'approvals' ? 'New approval rule' : paymentEntryMode === 'request' ? 'New payment request' : 'Record contractor payment'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div className="module-tabs" role="tablist" aria-label="Finance sections">{([['budgets', 'Budgets'], ['allocations', 'Budget categories'], ['revisions', 'Revisions'], ['expenses', 'Expenses'], ['payments', 'Payment requests'], ['paid', 'Contractor payments'], ['categories', 'Categories'], ['approvals', 'Approval rules']] as const).map(([id, label]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false); setPaymentEntryMode('request') }} role="tab" type="button">{label}</button>)}</div>
    {tab === 'payments' && canPay && <div className="module-tabs secondary-tabs" role="group" aria-label="Payment actions"><button className={paymentEntryMode === 'request' ? 'active' : ''} onClick={() => { setPaymentEntryMode('request'); setShowForm(false) }} type="button">Requests</button><button className={paymentEntryMode === 'record' ? 'active' : ''} onClick={() => { setPaymentEntryMode('record'); setShowForm(false) }} type="button">Record payment</button></div>}
    {showForm && canCreate && <form className="panel api-form" onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">FINANCIAL CONTROL</span><h2>{tab === 'categories' ? 'Budget category' : tab === 'budgets' ? 'Project budget' : tab === 'allocations' ? 'Budget category allocation' : tab === 'revisions' ? 'Budget revision request' : tab === 'expenses' ? 'Project expense' : tab === 'approvals' ? 'Approval definition' : paymentEntryMode === 'request' ? 'Payment request' : 'Record contractor payment'}</h2></div></div><div className="api-form-grid">
      {tab === 'categories' && <><label>Category name<input name="name" required /></label><label>Code<input name="code" required /></label><label className="api-form-wide">Description<textarea name="description" rows={2} /></label></>}
      {tab === 'budgets' && <><label>Project<select name="project" required defaultValue=""><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label><label>Approved budget (GHS)<input name="original_amount" min="0" required step="0.01" type="number" /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'allocations' && <><label>Project budget<select name="budget" required defaultValue=""><option value="">Select project budget</option>{budgets.filter((item) => item.status === 'draft').map((item) => <option key={item.id} value={item.id}>{project(item.project)?.name} · GHS {Number(item.original_amount).toLocaleString('en-GH')}</option>)}</select></label><label>Budget category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Allocated amount (GHS)<input name="amount" min="0" required step="0.01" type="number" /></label></>}
      {tab === 'revisions' && <><label>Approved budget<select name="budget" required defaultValue=""><option value="">Select budget</option>{budgets.filter((item) => item.status === 'approved').map((item) => <option key={item.id} value={item.id}>{project(item.project)?.name} · GHS {Number(item.current_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</option>)}</select></label><label>Revised amount (GHS)<input name="revised_amount" min="0" required step="0.01" type="number" /></label><label className="api-form-wide">Reason<textarea name="reason" required rows={2} /></label></>}
      {tab === 'expenses' && <><label>Project<select name="project" required defaultValue=""><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label><label>Budget category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Description<input name="description" required /></label><label>Amount (GHS)<input name="amount" min="0" required step="0.01" type="number" /></label><label>Incurred on<input name="incurred_on" required type="date" defaultValue={localDate()} /></label><label>Reference<input name="reference" /></label></>}
      {tab === 'payments' && paymentEntryMode === 'request' && <><label>Project<select name="project" required defaultValue=""><option value="">Select project</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label><label>Budget category<select name="category" required defaultValue=""><option value="">Select category</option>{categories.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Payee name<input name="payee_name" required /></label><label>Invoice reference<input name="invoice_reference" /></label><label>Amount (GHS)<input name="amount" min="0.01" required step="0.01" type="number" /></label><label>Requested on<input name="requested_on" required type="date" defaultValue={localDate()} /></label><label>Due date<input name="due_date" type="date" /></label><label>Contract (optional)<select name="contract" defaultValue=""><option value="">No contract</option>{contracts.map((item) => <option key={item.id} value={item.id}>{item.contract_number} · GHS {Number(item.value).toLocaleString('en-GH')}</option>)}</select></label><label className="api-form-wide">Description<input name="description" required /></label></>}
      {tab === 'payments' && paymentEntryMode === 'record' && <><label>Approved contractor payment request<select name="payment_request" onChange={(event) => setSelectedPaymentRequestId(event.target.value)} required value={selectedPaymentRequestId}><option value="">Select approved request</option>{paymentRequests.filter((item) => item.status === 'approved' && item.contract).map((item) => <option key={item.id} value={item.id}>{item.payee_name} · GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</option>)}</select></label><label>Contract number<input readOnly value={contracts.find((contract) => contract.id === paymentRequests.find((item) => item.id === selectedPaymentRequestId)?.contract)?.contract_number ?? 'Select a payment request'} /></label><label>Approved amount (GHS)<input readOnly value={paymentRequests.find((item) => item.id === selectedPaymentRequestId)?.amount ?? ''} /></label><label>Paid on<input name="paid_on" required type="date" defaultValue={localDate()} /></label><label>Payment reference<input name="payment_reference" required /></label><input name="payment_request" type="hidden" value={selectedPaymentRequestId} /></>}
      {tab === 'approvals' && <><label>Definition name<input name="name" required /></label><label>Record type<select name="record_type" defaultValue="payment_request"><option value="budget">Project budget</option><option value="budget_revision">Budget revision</option><option value="expense">Expense</option><option value="payment_request">Payment request</option></select></label><label>Minimum amount<input name="minimum_amount" min="0" required step="0.01" type="number" defaultValue="0" /></label><label>Maximum amount (optional)<input name="maximum_amount" min="0" step="0.01" type="number" /></label><label>Approver permission<select name="approver_permission" defaultValue="payments-approve"><option value="payments-approve">Payments approve</option><option value="budgets-approve">Budgets approve</option><option value="approvals-review">Approvals review</option></select></label><label>Approval level<input name="approval_level" min="1" required type="number" defaultValue="1" /></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE FINANCE RECORDS</span><h2>{tab[0].toUpperCase() + tab.slice(1)}</h2></div><span className="record-count">{rows} records</span></div>{loading ? <p className="api-loading">Loading finance records…</p> : <FinanceTable tab={tab} categories={categories} budgets={budgets} revisions={revisions} expenses={expenses} requests={paymentRequests} payments={payments} definitions={definitions} projects={projects} permissions={permissions} onTransition={transition} onReload={() => void reload()} />}</section>
  </div>
}

function FinanceTable(props: { tab: Tab; categories: BudgetCategory[]; budgets: Budget[]; revisions: Revision[]; expenses: Expense[]; requests: PaymentRequest[]; payments: ContractorPayment[]; definitions: ApprovalDefinition[]; projects: Project[]; permissions: Set<string>; onTransition: (resource: string, id: string, action: string, payload?: Record<string, unknown>) => void; onReload: () => void }) {
  const projectName = (id: string) => props.projects.find((item) => item.id === id)?.name ?? 'Project'
  const categoryName = (id: string) => props.categories.find((item) => item.id === id)?.name ?? 'Category'
  return <div className="table-scroll"><table className="project-table expanded"><thead>{props.tab === 'budgets' ? <tr><th>Project</th><th>Original</th><th>Current</th><th>Category allocations</th><th>Status</th><th>Actions</th></tr> : props.tab === 'allocations' ? <tr><th>Project</th><th>Category</th><th>Amount</th><th>Budget status</th></tr> : props.tab === 'revisions' ? <tr><th>Budget</th><th>Prior amount</th><th>Requested amount</th><th>Reason</th><th>Status</th><th>Actions</th></tr> : props.tab === 'expenses' ? <tr><th>Project</th><th>Expense</th><th>Category</th><th>Amount</th><th>Date</th><th>Status</th><th>Actions</th></tr> : props.tab === 'payments' ? <tr><th>Project</th><th>Payee</th><th>Purpose</th><th>Category</th><th>Amount</th><th>Status</th><th>Actions</th></tr> : props.tab === 'paid' ? <tr><th>Request</th><th>Contract</th><th>Amount</th><th>Paid date</th><th>Reference</th></tr> : props.tab === 'categories' ? <tr><th>Code</th><th>Category</th><th>Status</th></tr> : <tr><th>Approval rule</th><th>Record type</th><th>Amount band</th><th>Approver permission</th><th>Level</th><th>Status</th></tr>}</thead><tbody>
    {props.tab === 'budgets' && props.budgets.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>GHS {Number(item.original_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>GHS {Number(item.current_amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.lines.map((line) => `${line.category_name}: GHS ${Number(line.amount).toLocaleString('en-GH')}`).join(' · ') || 'No categories'}</td><td>{item.status}</td><td>{props.permissions.has('budgets-approve') && item.status === 'draft' && <button className="text-button" onClick={() => props.onTransition('budgets', item.id, 'approve')} type="button">Approve budget</button>}</td></tr>)}
    {props.tab === 'revisions' && props.revisions.map((item) => <tr key={item.id}><td>{props.budgets.find((budget) => budget.id === item.budget) ? projectName(props.budgets.find((budget) => budget.id === item.budget)!.project) : 'Budget'}</td><td>GHS {Number(item.previous_amount).toLocaleString('en-GH')}</td><td>GHS {Number(item.revised_amount).toLocaleString('en-GH')}</td><td>{item.reason}</td><td>{item.status}</td><td>{props.permissions.has('budgets-approve') && item.status === 'pending' && <button className="text-button" onClick={() => props.onTransition('budget-revisions', item.id, 'approve')} type="button">Approve</button>}</td></tr>)}
    {props.tab === 'expenses' && props.expenses.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.description}</td><td>{categoryName(item.category)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.incurred_on}</td><td>{item.status}</td><td><div className="row-actions">{props.permissions.has('finance-manage') && ['draft', 'rejected'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('expenses', item.id, 'submit')} type="button">Submit</button>}{props.permissions.has('payments-approve') && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('expenses', item.id, 'approve')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('expenses', item.id, 'reject', { decision_note: 'Returned for correction' })} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'payments' && props.requests.map((item) => <tr key={item.id}><td>{projectName(item.project)}</td><td>{item.payee_name}</td><td>{item.description}</td><td>{categoryName(item.category)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.status}</td><td><div className="row-actions">{props.permissions.has('payments-submit') && ['draft', 'rejected'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('payment-requests', item.id, 'submit')} type="button">Submit</button>}{props.permissions.has('payments-approve') && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('payment-requests', item.id, 'approve')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('payment-requests', item.id, 'reject', { decision_note: 'Returned for correction' })} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'paid' && props.payments.map((item) => <tr key={item.id}><td>{props.requests.find((request) => request.id === item.payment_request)?.payee_name ?? 'Payment request'}</td><td>{item.contract.slice(0, 8)}</td><td>GHS {Number(item.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.paid_on}</td><td>{item.payment_reference}</td></tr>)}
    {props.tab === 'allocations' && props.budgets.flatMap((budget) => budget.lines.map((line) => <tr key={line.id}><td>{projectName(budget.project)}</td><td>{line.category_name}</td><td>GHS {Number(line.amount).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{budget.status}</td></tr>))}
    {props.tab === 'categories' && props.categories.map((item) => <tr key={item.id}><td>{item.code}</td><td>{item.name}</td><td>{item.is_active ? 'Active' : 'Inactive'}</td></tr>)}
    {props.tab === 'approvals' && props.definitions.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.record_type.replaceAll('_', ' ')}</td><td>GHS {Number(item.minimum_amount).toLocaleString('en-GH')} – {item.maximum_amount ? `GHS ${Number(item.maximum_amount).toLocaleString('en-GH')}` : 'No maximum'}</td><td>{item.approver_permission}</td><td>{item.approval_level}</td><td>{item.is_active ? 'Active' : 'Inactive'}</td></tr>)}
    </tbody></table>{(props.tab === 'budgets' ? props.budgets.length : props.tab === 'allocations' ? props.budgets.reduce((total, item) => total + item.lines.length, 0) : props.tab === 'revisions' ? props.revisions.length : props.tab === 'expenses' ? props.expenses.length : props.tab === 'payments' ? props.requests.length : props.tab === 'paid' ? props.payments.length : props.tab === 'categories' ? props.categories.length : props.definitions.length) === 0 && <EmptyState description="Finance entries are loaded from the finance API and filtered to your assigned projects." icon="finance" title="No records in this section" />}</div>
}
