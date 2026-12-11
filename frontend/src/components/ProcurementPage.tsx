import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

function localDate() {
  const value = new Date()
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}

type Project = { id: string; code: string; name: string }
type ReportContext = { project: string; site: string | null; report: string; report_date: string }
type Material = { id: string; name: string; code: string; unit_of_measure: string }
type Supplier = { id: string; organization: string; name: string; code: string; status: string; email: string; phone: string }
type MaterialRequest = { id: string; project: string; site: string | null; need_by: string | null; priority: string; purpose: string; status: string; reviewer_comment: string; items: { id: string; material: string; material_name: string; unit_of_measure: string; quantity: string }[] }
type PurchaseRequest = { id: string; material_request: string; status: string; notes: string; reviewer_comment: string; items: { id: string; material_name: string; unit_of_measure: string; quantity: string; estimated_unit_cost: string }[] }
type PurchaseOrder = { id: string; purchase_request: string; supplier: string; order_number: string; order_date: string; expected_delivery_date: string | null; status: string; items: { id: string; material_name: string; quantity: string; unit_price: string; line_total: string }[] }
type Delivery = { id: string; purchase_order: string; stock_location: string | null; delivery_note_number: string; delivery_date: string; status: string; items: { material_name: string; accepted_quantity: string; rejected_quantity: string }[] }
type Location = { id: string; code: string; name: string; project: string | null; is_active: boolean }
type Props = { organizationId: string; organizationName: string; projects: Project[]; permissions: Set<string> }
type Tab = 'requests' | 'purchases' | 'orders' | 'deliveries' | 'suppliers'

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The procurement service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

export function ProcurementPage({ organizationId, organizationName, projects, permissions }: Props) {
  const canRequest = permissions.has('materials-request')
  const canProcure = permissions.has('procurement-manage')
  const canSubmitPurchase = permissions.has('purchase-requests-submit')
  const canReviewPurchase = permissions.has('purchase-requests-approve')
  const canReceive = permissions.has('goods-receive') || canProcure
  const canViewProcurement = permissions.has('procurement-view') || canProcure
  const canManageSuppliers = permissions.has('suppliers-manage')
  const [reportContext] = useState<ReportContext | null>(() => {
    try {
      const saved = sessionStorage.getItem('site-workflow-context')
      if (!saved) return null
      sessionStorage.removeItem('site-workflow-context')
      return JSON.parse(saved) as ReportContext
    } catch { return null }
  })
  const [materials, setMaterials] = useState<Material[]>([])
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [requests, setRequests] = useState<MaterialRequest[]>([])
  const [purchaseRequests, setPurchaseRequests] = useState<PurchaseRequest[]>([])
  const [orders, setOrders] = useState<PurchaseOrder[]>([])
  const [deliveries, setDeliveries] = useState<Delivery[]>([])
  const [locations, setLocations] = useState<Location[]>([])
  const [tab, setTab] = useState<Tab>('requests')
  const [showForm, setShowForm] = useState(Boolean(reportContext && canRequest))
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [receivingId, setReceivingId] = useState('')
  const [receivingLocation, setReceivingLocation] = useState('')
  const [selectedPurchaseRequestId, setSelectedPurchaseRequestId] = useState('')
  const [selectedOrderId, setSelectedOrderId] = useState('')
  const [todayDate] = useState(localDate)
  const projectScope = projects.map((project) => project.id).join(',')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const org = encodeURIComponent(organizationId)
      const empty = Promise.resolve([])
      const projectIds = projectScope.split(',').filter(Boolean)
      const canViewInventory = permissions.has('inventory-view') || permissions.has('inventory-manage')
      const locationRequests = canReceive
        ? canViewInventory
          ? [apiList<Location>(`/api/inventory/stock-locations/?organization=${org}&page_size=100`, signal)]
          : projectIds.map((projectId) => apiList<Location>(`/api/inventory/stock-locations/?organization=${org}&project=${encodeURIComponent(projectId)}&page_size=100`, signal))
        : [empty]
      const [materialRows, supplierRows, requestRows, purchaseRows, orderRows, deliveryRows, locationPages] = await Promise.all([
        canRequest || permissions.has('inventory-view') ? apiList<Material>(`/api/inventory/materials/?organization=${org}&page_size=100`, signal) : empty,
        canViewProcurement || canManageSuppliers ? apiList<Supplier>(`/api/procurement/suppliers/?organization=${org}&page_size=100`, signal) : empty,
        canRequest || canViewProcurement ? apiList<MaterialRequest>('/api/procurement/material-requests/?page_size=100', signal) : empty,
        canSubmitPurchase || canReviewPurchase || canViewProcurement ? apiList<PurchaseRequest>('/api/procurement/purchase-requests/?page_size=100', signal) : empty,
        canSubmitPurchase || canReviewPurchase || canViewProcurement ? apiList<PurchaseOrder>('/api/procurement/purchase-orders/?page_size=100', signal) : empty,
        canReceive || canViewProcurement ? apiList<Delivery>('/api/procurement/deliveries/?page_size=100', signal) : empty,
        Promise.all(locationRequests),
      ])
      const allowedProjectIds = new Set(projectIds)
      const scopedRequests = unwrapList(requestRows as MaterialRequest[]).filter((item) => allowedProjectIds.has(item.project))
      const requestIds = new Set(scopedRequests.map((item) => item.id))
      const scopedPurchaseRequests = unwrapList(purchaseRows as PurchaseRequest[]).filter((item) => requestIds.has(item.material_request))
      const purchaseIds = new Set(scopedPurchaseRequests.map((item) => item.id))
      const scopedOrders = unwrapList(orderRows as PurchaseOrder[]).filter((item) => purchaseIds.has(item.purchase_request))
      const orderIds = new Set(scopedOrders.map((item) => item.id))
      const uniqueLocations = new Map<string, Location>()
      locationPages.flatMap((page) => unwrapList(page as Location[])).forEach((location) => uniqueLocations.set(location.id, location))
      setMaterials(unwrapList(materialRows as Material[])); setSuppliers(unwrapList(supplierRows as Supplier[]))
      setRequests(scopedRequests); setPurchaseRequests(scopedPurchaseRequests); setOrders(scopedOrders)
      setDeliveries(unwrapList(deliveryRows as Delivery[]).filter((item) => orderIds.has(item.purchase_order)))
      setLocations([...uniqueLocations.values()].filter((location) => location.is_active)); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projectScope, canRequest, canSubmitPurchase, canReviewPurchase, canReceive, canViewProcurement, canManageSuppliers, permissions])

  // oxlint-disable-next-line react/set-state-in-effect -- Procurement records are committed after the API calls complete.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form.entries())
    let path = ''
    let payload: Record<string, unknown> = values
    if (tab === 'requests') {
      path = '/api/procurement/material-requests/'
      const items = [0, 1, 2].map((index) => ({ material: form.get(`material_${index}`), quantity: form.get(`quantity_${index}`), notes: '' }))
        .filter((item) => item.material && item.quantity)
      payload = { project: values.project, site: values.site || null, need_by: values.need_by || null, priority: values.priority, purpose: values.purpose, work_package: null, task: null, items }
    } else if (tab === 'purchases') {
      path = '/api/procurement/purchase-requests/'
      payload = { material_request: values.material_request, notes: values.notes }
    } else if (tab === 'suppliers') {
      path = '/api/procurement/suppliers/'
      payload = { ...values, organization: organizationId, status: 'active' }
    } else if (tab === 'orders') {
      path = '/api/procurement/purchase-orders/'
      const source = purchaseRequests.find((item) => item.id === values.purchase_request)
      payload = { ...values, items: source?.items.map((line) => ({ purchase_request_line: line.id, quantity: form.get(`quantity_${line.id}`) || line.quantity, unit_price: form.get(`price_${line.id}`) || line.estimated_unit_cost })) ?? [] }
    } else if (tab === 'deliveries') {
      path = '/api/procurement/deliveries/'
      const order = orders.find((item) => item.id === values.purchase_order)
      payload = { ...values, items: order?.items.map((line) => ({ purchase_order_line: line.id, accepted_quantity: form.get(`accepted_${line.id}`) || '0', rejected_quantity: form.get(`rejected_${line.id}`) || '0' })).filter((line) => Number(line.accepted_quantity) + Number(line.rejected_quantity) > 0) ?? [] }
    }
    try {
      await apiRequest(path, { method: 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setNotice(tab === 'requests' ? 'Material request saved as a draft.' : tab === 'purchases' ? 'Purchase request created.' : tab === 'orders' ? 'Purchase order saved as a draft.' : tab === 'deliveries' ? 'Delivery saved as a draft.' : 'Supplier added.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) } finally { setSaving(false) }
  }

  async function transition(kind: 'requests' | 'purchases' | 'orders', id: string, action: string, decision?: string) {
    setError(''); setNotice('')
    const note = decision === 'returned' ? window.prompt('Add a return comment (optional):') ?? '' : ''
    try {
      const path = kind === 'requests' ? `/api/procurement/material-requests/${id}/${action}/` : kind === 'purchases' ? `/api/procurement/purchase-requests/${id}/${action}/` : `/api/procurement/purchase-orders/${id}/${action}/`
      await apiRequest(path, { method: 'POST', body: JSON.stringify(decision ? { decision, reviewer_comment: note } : {}) })
      setNotice(action === 'issue' ? 'Purchase order issued.' : decision === 'approved' ? 'Request approved.' : decision === 'returned' ? 'Request returned.' : 'Request submitted for review.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
  }

  async function confirmDelivery(delivery: Delivery) {
    if (!receivingLocation) { setError('Choose the stock location receiving accepted goods.'); return }
    try {
      await apiRequest(`/api/procurement/deliveries/${delivery.id}/confirm/`, { method: 'POST', body: JSON.stringify({ stock_location: receivingLocation }) })
      setReceivingId(''); setReceivingLocation(''); setNotice('Goods receipt confirmed and stock balances updated.'); await reload()
    } catch (cause) { setError(errorMessage(cause)) }
  }

  const projectName = (id: string) => projects.find((project) => project.id === id)?.name ?? 'Project'
  const visible: Record<Tab, unknown[]> = { requests, purchases: purchaseRequests, orders, deliveries, suppliers }
  const count = visible[tab].length
  const canCreate = tab === 'requests' ? canRequest : tab === 'purchases' ? canSubmitPurchase : tab === 'orders' ? canProcure : tab === 'deliveries' ? canReceive : tab === 'suppliers' ? canManageSuppliers : false
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Procurement</h1><p>Follow material requests from the site through purchasing and goods receipt.</p></div>{canCreate && <button className="button-primary" onClick={() => setShowForm((open) => !open)} type="button">{showForm ? 'Close form' : tab === 'requests' ? 'New material request' : tab === 'purchases' ? 'Create purchase request' : tab === 'orders' ? 'Create purchase order' : tab === 'deliveries' ? 'Record delivery' : 'Add supplier'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Procurement sections" className="module-tabs" role="tablist">{([['requests', 'Material requests'], ['purchases', 'Purchase requests'], ['orders', 'Purchase orders'], ['deliveries', 'Deliveries'], ['suppliers', 'Suppliers']] as const).map(([id, label]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false) }} role="tab" type="button">{label}</button>)}</div>
    {showForm && canCreate && <form className="panel api-form" onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">PROCUREMENT WORKFLOW</span><h2>{tab === 'requests' ? 'Request site materials' : tab === 'purchases' ? 'Create purchase request' : tab === 'orders' ? 'Create purchase order' : tab === 'deliveries' ? 'Record delivery' : 'Add supplier'}</h2></div></div><div className="api-form-grid">
      {tab === 'requests' && <><label>Project<select name="project" required defaultValue={reportContext?.project ?? ''}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label><input name="site" type="hidden" value={reportContext?.site ?? ''} /><label>Need by<input name="need_by" type="date" defaultValue={reportContext?.report_date ?? ''} /></label><label>Priority<select name="priority" defaultValue="normal"><option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label><label className="api-form-wide">Purpose<textarea name="purpose" required rows={2} /></label>{[0, 1, 2].map((index) => <div className="api-item-row" key={index}><label>Material<select name={`material_${index}`} defaultValue=""><option value="">Optional item {index + 1}</option>{materials.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name} ({item.unit_of_measure})</option>)}</select></label><label>Quantity<input min="0.001" name={`quantity_${index}`} step="0.001" type="number" /></label></div>)}</>}
      {tab === 'purchases' && <><label>Approved material request<select name="material_request" required defaultValue=""><option value="">Select approved request</option>{requests.filter((item) => item.status === 'approved' && !purchaseRequests.some((purchase) => purchase.material_request === item.id)).map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.purpose.slice(0, 60)}</option>)}</select></label><label>Procurement notes<input name="notes" /></label></>}
      {tab === 'orders' && <><label>Approved purchase request<select name="purchase_request" onChange={(event) => setSelectedPurchaseRequestId(event.target.value)} required value={selectedPurchaseRequestId}><option value="">Select approved purchase request</option>{purchaseRequests.filter((item) => item.status === 'approved' && !orders.some((order) => order.purchase_request === item.id)).map((item) => <option key={item.id} value={item.id}>{projectName(requests.find((request) => request.id === item.material_request)?.project ?? '')} · {item.id.slice(0, 8)}</option>)}</select></label><label>Supplier<select name="supplier" required defaultValue=""><option value="">Select supplier</option>{suppliers.filter((supplier) => supplier.status === 'active').map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}</select></label><label>Order number<input name="order_number" required /></label><label>Order date<input name="order_date" required type="date" defaultValue={todayDate} /></label><label>Expected delivery<input name="expected_delivery_date" type="date" /></label>{(purchaseRequests.find((item) => item.id === selectedPurchaseRequestId)?.items ?? []).map((line) => <div className="api-item-row" key={line.id}><span>{line.material_name} ({line.unit_of_measure}) · requested {line.quantity}</span><label>Order quantity<input name={`quantity_${line.id}`} min="0.001" max={line.quantity} step="0.001" type="number" defaultValue={line.quantity} /></label><label>Unit price GHS<input name={`price_${line.id}`} min="0" step="0.01" type="number" defaultValue={line.estimated_unit_cost} /></label></div>)}<label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'deliveries' && <><label>Issued purchase order<select name="purchase_order" onChange={(event) => setSelectedOrderId(event.target.value)} required value={selectedOrderId}><option value="">Select issued purchase order</option>{orders.filter((item) => item.status === 'issued').map((item) => <option key={item.id} value={item.id}>{item.order_number}</option>)}</select></label><label>Delivery note<input name="delivery_note_number" /></label><label>Delivery date<input name="delivery_date" required type="date" defaultValue={todayDate} /></label>{(orders.find((item) => item.id === selectedOrderId)?.items ?? []).map((line) => <div className="api-item-row" key={line.id}><span>{line.material_name} · ordered {line.quantity}</span><label>Accepted<input name={`accepted_${line.id}`} min="0" max={line.quantity} step="0.001" type="number" defaultValue={line.quantity} /></label><label>Rejected<input name={`rejected_${line.id}`} min="0" max={line.quantity} step="0.001" type="number" defaultValue="0" /></label></div>)}<label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'suppliers' && <><label>Supplier name<input name="name" required /></label><label>Supplier code<input name="code" /></label><label>Contact person<input name="contact_person" /></label><label>Email<input name="email" type="email" /></label><label>Phone<input name="phone" /></label><label className="api-form-wide">Address<input name="address" /></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>{tab === 'requests' ? 'Material requests' : tab === 'purchases' ? 'Purchase requests' : tab === 'orders' ? 'Purchase orders' : tab === 'deliveries' ? 'Goods received' : 'Suppliers'}</h2></div><span className="record-count">{count} records</span></div>
      {loading ? <p className="api-loading">Loading procurement records…</p> : count ? <ProcurementTable tab={tab} requests={requests} purchaseRequests={purchaseRequests} orders={orders} deliveries={deliveries} suppliers={suppliers} projects={projects} locations={locations} receivingId={receivingId} receivingLocation={receivingLocation} setReceivingId={setReceivingId} setReceivingLocation={setReceivingLocation} onTransition={transition} onConfirm={confirmDelivery} canRequest={canRequest} canReviewMaterials={canProcure} canSubmitPurchase={canSubmitPurchase} canReviewPurchase={canReviewPurchase} canProcure={canProcure} canReceive={canReceive} /> : <EmptyState description="Requests and supplier records will appear here from the procurement APIs." icon="procurement" title="No procurement records" />}
    </section>
  </div>
}

function ProcurementTable(props: { tab: Tab; requests: MaterialRequest[]; purchaseRequests: PurchaseRequest[]; orders: PurchaseOrder[]; deliveries: Delivery[]; suppliers: Supplier[]; projects: Project[]; locations: Location[]; receivingId: string; receivingLocation: string; setReceivingId: (id: string) => void; setReceivingLocation: (id: string) => void; onTransition: (kind: 'requests' | 'purchases' | 'orders', id: string, action: string, decision?: string) => void; onConfirm: (delivery: Delivery) => void; canRequest: boolean; canReviewMaterials: boolean; canSubmitPurchase: boolean; canReviewPurchase: boolean; canProcure: boolean; canReceive: boolean }) {
  const project = (id: string) => props.projects.find((item) => item.id === id)?.name ?? 'Project'
  return <div className="table-scroll"><table className="project-table expanded"><thead>{props.tab === 'requests' ? <tr><th>Project</th><th>Purpose / items</th><th>Need by</th><th>Priority</th><th>Status</th><th>Actions</th></tr> : props.tab === 'purchases' ? <tr><th>Source request</th><th>Items</th><th>Status</th><th>Review comment</th><th>Actions</th></tr> : props.tab === 'orders' ? <tr><th>Order</th><th>Supplier</th><th>Purchase request</th><th>Lines</th><th>Status</th><th>Actions</th></tr> : props.tab === 'deliveries' ? <tr><th>Delivery note</th><th>Order</th><th>Date</th><th>Lines</th><th>Status</th><th>Actions</th></tr> : <tr><th>Supplier</th><th>Code</th><th>Email</th><th>Phone</th><th>Status</th></tr>}</thead><tbody>
    {props.tab === 'requests' && props.requests.map((item) => <tr key={item.id}><td>{project(item.project)}</td><td>{item.purpose}<div className="project-meta">{item.items.map((line) => `${line.material_name} × ${line.quantity} ${line.unit_of_measure}`).join(' · ')}</div></td><td>{item.need_by || '—'}</td><td>{item.priority}</td><td>{item.status}</td><td><div className="row-actions">{props.canRequest && ['draft', 'returned'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('requests', item.id, 'submit')} type="button">Submit</button>}{props.canReviewMaterials && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('requests', item.id, 'review', 'approved')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('requests', item.id, 'review', 'returned')} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'purchases' && props.purchaseRequests.map((item) => <tr key={item.id}><td>{props.requests.find((request) => request.id === item.material_request)?.purpose ?? 'Material request'}</td><td>{item.items.map((line) => `${line.material_name} × ${line.quantity}`).join(' · ')}</td><td>{item.status}</td><td>{item.reviewer_comment || '—'}</td><td><div className="row-actions">{props.canSubmitPurchase && ['draft', 'returned'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('purchases', item.id, 'submit')} type="button">Submit</button>}{props.canReviewPurchase && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('purchases', item.id, 'review', 'approved')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('purchases', item.id, 'review', 'returned')} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'orders' && props.orders.map((item) => <tr key={item.id}><td>{item.order_number}</td><td>{props.suppliers.find((supplier) => supplier.id === item.supplier)?.name ?? 'Supplier'}</td><td>{item.purchase_request.slice(0, 8)}</td><td>{item.items.map((line) => `${line.material_name} × ${line.quantity}`).join(' · ')}</td><td>{item.status}</td><td>{props.canProcure && item.status === 'draft' && <button className="text-button" onClick={() => props.onTransition('orders', item.id, 'issue')} type="button">Issue order</button>}</td></tr>)}
    {props.tab === 'deliveries' && props.deliveries.map((item) => {
      const order = props.orders.find((entry) => entry.id === item.purchase_order)
      const purchase = props.purchaseRequests.find((entry) => entry.id === order?.purchase_request)
      const projectId = props.requests.find((entry) => entry.id === purchase?.material_request)?.project
      const validLocations = props.locations.filter((location) => !location.project || location.project === projectId)
      return <tr key={item.id}><td>{item.delivery_note_number || item.id.slice(0, 8)}</td><td>{order?.order_number ?? 'Order'}</td><td>{item.delivery_date}</td><td>{item.items.map((line) => `${line.material_name}: accepted ${line.accepted_quantity}, rejected ${line.rejected_quantity}`).join(' · ')}</td><td>{item.status}</td><td>{props.canReceive && item.status === 'draft' && (props.receivingId === item.id ? <div className="row-actions"><select aria-label="Receiving stock location" onChange={(event) => props.setReceivingLocation(event.target.value)} value={props.receivingLocation}><option value="">Select stock location</option>{validLocations.map((location) => <option key={location.id} value={location.id}>{location.code ? `${location.code} · ` : ''}{location.name}</option>)}</select><button className="text-button" onClick={() => props.onConfirm(item)} type="button">Confirm receipt</button></div> : <button className="text-button" onClick={() => { props.setReceivingId(item.id); props.setReceivingLocation('') }} type="button">Receive goods</button>)}</td></tr>
    })}
    {props.tab === 'suppliers' && props.suppliers.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.code || '—'}</td><td>{item.email || '—'}</td><td>{item.phone || '—'}</td><td>{item.status}</td></tr>)}
  </tbody></table></div>
}
