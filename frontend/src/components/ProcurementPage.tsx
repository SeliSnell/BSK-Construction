import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { markCodeManual, suggestCodeFromName } from '../formHelpers'
import { DetailModal, type DetailField } from './DetailModal'
import { EmptyState } from './Feedback'

function localDate() {
  const value = new Date()
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}

type Project = { id: string; code: string; name: string }
type SiteOption = { id: string; project: string; code: string; name: string; status: string }
type ReportContext = { project: string; site: string | null; report: string; report_date: string }
type Material = { id: string; name: string; code: string; unit_of_measure: string }
type Supplier = {
  id: string; organization: string; name: string; code: string; status: string
  contact_person: string; email: string; phone: string; address: string; notes: string
}
type MaterialRequest = {
  id: string; project: string; site: string | null; need_by: string | null; priority: string
  purpose: string; status: string; reviewer_comment: string
  items: { id: string; material: string; material_name: string; unit_of_measure: string; quantity: string }[]
}
type PurchaseRequest = {
  id: string; material_request: string; status: string; notes: string; reviewer_comment: string
  items: { id: string; material_name: string; unit_of_measure: string; quantity: string; estimated_unit_cost: string }[]
}
type PurchaseOrder = {
  id: string; purchase_request: string; supplier: string; order_number: string
  order_date: string; expected_delivery_date: string | null; status: string; notes: string
  items: { id: string; material_name: string; quantity: string; unit_price: string; line_total: string }[]
}
type Delivery = {
  id: string; purchase_order: string; stock_location: string | null; delivery_note_number: string
  delivery_date: string; status: string; notes: string
  items: { material_name: string; accepted_quantity: string; rejected_quantity: string }[]
}
type Location = { id: string; code: string; name: string; project: string | null; is_active: boolean }
type Props = { organizationId: string; organizationName: string; projects: Project[]; permissions: Set<string>; activeProjectId?: string }
type Tab = 'requests' | 'purchases' | 'orders' | 'deliveries' | 'suppliers'

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The procurement service could not be reached.'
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

export function ProcurementPage({ organizationId, organizationName, projects, permissions, activeProjectId }: Props) {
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
  const [sites, setSites] = useState<SiteOption[]>([])
  const [tab, setTab] = useState<Tab>('requests')
  const [showForm, setShowForm] = useState(Boolean(reportContext && canRequest))
  const [editingSupplier, setEditingSupplier] = useState<Supplier | null>(null)
  const [detailItem, setDetailItem] = useState<
    | { kind: 'request'; record: MaterialRequest }
    | { kind: 'purchase'; record: PurchaseRequest }
    | { kind: 'order'; record: PurchaseOrder }
    | { kind: 'delivery'; record: Delivery }
    | { kind: 'supplier'; record: Supplier }
    | null
  >(null)
  const [requestProjectId, setRequestProjectId] = useState(reportContext?.project ?? activeProjectId ?? projects[0]?.id ?? '')
  const [requestSiteId, setRequestSiteId] = useState(reportContext?.site ?? '')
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
      const [materialRows, supplierRows, requestRows, purchaseRows, orderRows, deliveryRows, locationPages, siteRows] = await Promise.all([
        canRequest || permissions.has('inventory-view') ? apiList<Material>(`/api/inventory/materials/?organization=${org}&page_size=100`, signal) : empty,
        canViewProcurement || canManageSuppliers ? apiList<Supplier>(`/api/procurement/suppliers/?organization=${org}&page_size=100`, signal) : empty,
        canRequest || canViewProcurement ? apiList<MaterialRequest>('/api/procurement/material-requests/?page_size=100', signal) : empty,
        canSubmitPurchase || canReviewPurchase || canViewProcurement ? apiList<PurchaseRequest>('/api/procurement/purchase-requests/?page_size=100', signal) : empty,
        canSubmitPurchase || canReviewPurchase || canViewProcurement ? apiList<PurchaseOrder>('/api/procurement/purchase-orders/?page_size=100', signal) : empty,
        canReceive || canViewProcurement ? apiList<Delivery>('/api/procurement/deliveries/?page_size=100', signal) : empty,
        Promise.all(locationRequests),
        canRequest && organizationId && permissions.has('projects-view')
          ? apiList<SiteOption>(`/api/projects/sites/?organization=${org}&status=active&page_size=100`, signal).catch(() => [])
          : empty,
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
      setLocations([...uniqueLocations.values()].filter((location) => location.is_active))
      setSites(unwrapList(siteRows as SiteOption[]))
      setError('')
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
    let method: 'POST' | 'PATCH' = 'POST'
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
      method = editingSupplier ? 'PATCH' : 'POST'
      path = `/api/procurement/suppliers/${editingSupplier ? `${editingSupplier.id}/` : ''}`
      payload = { ...values, organization: organizationId, status: values.status || 'active' }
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
      await apiRequest(path, { method, body: JSON.stringify(payload) })
      setShowForm(false); setEditingSupplier(null)
      setNotice(tab === 'requests' ? 'Material request saved as a draft.' : tab === 'purchases' ? 'Purchase request created.' : tab === 'orders' ? 'Purchase order saved as a draft.' : tab === 'deliveries' ? 'Delivery saved as a draft.' : editingSupplier ? 'Supplier updated.' : 'Supplier added.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) } finally { setSaving(false) }
  }

  async function deleteSupplier(supplier: Supplier) {
    if (!window.confirm(`Delete supplier "${supplier.name}"? This cannot be undone.`)) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`/api/procurement/suppliers/${supplier.id}/`)
      if (editingSupplier?.id === supplier.id) { setEditingSupplier(null); setShowForm(false) }
      setNotice('Supplier deleted.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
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
  const siteName = (id: string | null) => id ? (sites.find((s) => s.id === id)?.name ?? 'Site') : 'Project-wide'
  const visible: Record<Tab, unknown[]> = { requests, purchases: purchaseRequests, orders, deliveries, suppliers }
  const count = visible[tab].length
  const canCreate = tab === 'requests' ? canRequest : tab === 'purchases' ? canSubmitPurchase : tab === 'orders' ? canProcure : tab === 'deliveries' ? canReceive : tab === 'suppliers' ? canManageSuppliers : false
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Procurement</h1><p>Follow material requests from the site through purchasing and goods receipt.</p></div>{canCreate && <button className="button-primary" onClick={() => { setEditingSupplier(null); setShowForm((open) => !open) }} type="button">{showForm ? 'Close form' : tab === 'requests' ? 'New material request' : tab === 'purchases' ? 'Create purchase request' : tab === 'orders' ? 'Create purchase order' : tab === 'deliveries' ? 'Record delivery' : 'Add supplier'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Procurement sections" className="module-tabs" role="tablist">{([['requests', 'Material requests'], ['purchases', 'Purchase requests'], ['orders', 'Purchase orders'], ['deliveries', 'Deliveries'], ['suppliers', 'Suppliers']] as const).map(([id, label]) => <button aria-selected={tab === id} className={tab === id ? 'active' : ''} key={id} onClick={() => { setTab(id); setShowForm(false); setEditingSupplier(null) }} role="tab" type="button">{label}</button>)}</div>
    {showForm && canCreate && <form className="panel api-form" key={editingSupplier?.id ?? `${tab}-new`} onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">PROCUREMENT WORKFLOW</span><h2>{tab === 'requests' ? 'Request site materials' : tab === 'purchases' ? 'Create purchase request' : tab === 'orders' ? 'Create purchase order' : tab === 'deliveries' ? 'Record delivery' : editingSupplier ? 'Edit supplier' : 'Add supplier'}</h2></div></div><div className="api-form-grid">
      {tab === 'requests' && <>
        <label>Project<select name="project" onChange={(event) => { setRequestProjectId(event.target.value); setRequestSiteId('') }} required value={requestProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
        <label>Site / work area<select name="site" onChange={(event) => setRequestSiteId(event.target.value)} value={requestSiteId}><option value="">Project-wide / unspecified</option>{sites.filter((s) => s.project === requestProjectId).map((s) => <option key={s.id} value={s.id}>{s.code} · {s.name}</option>)}</select></label>
        <label>Need by<input name="need_by" type="date" defaultValue={reportContext?.report_date ?? ''} /></label>
        <label>Priority<select name="priority" defaultValue="normal"><option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <label className="api-form-wide">Purpose<textarea name="purpose" required rows={2} /></label>
        {[0, 1, 2].map((index) => <div className="api-item-row" key={index}><label>Material<select name={`material_${index}`} defaultValue=""><option value="">Optional item {index + 1}</option>{materials.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name} ({item.unit_of_measure})</option>)}</select></label><label>Quantity<input min="0.001" name={`quantity_${index}`} step="0.001" type="number" /></label></div>)}
      </>}
      {tab === 'purchases' && <><label>Approved material request<select name="material_request" required defaultValue=""><option value="">Select approved request</option>{requests.filter((item) => item.status === 'approved' && !purchaseRequests.some((purchase) => purchase.material_request === item.id)).map((item) => <option key={item.id} value={item.id}>{projectName(item.project)} · {item.purpose.slice(0, 60)}</option>)}</select></label><label>Procurement notes<input name="notes" /></label></>}
      {tab === 'orders' && <><label>Approved purchase request<select name="purchase_request" onChange={(event) => setSelectedPurchaseRequestId(event.target.value)} required value={selectedPurchaseRequestId}><option value="">Select approved purchase request</option>{purchaseRequests.filter((item) => item.status === 'approved' && !orders.some((order) => order.purchase_request === item.id)).map((item) => <option key={item.id} value={item.id}>{projectName(requests.find((request) => request.id === item.material_request)?.project ?? '')} · {item.id.slice(0, 8)}</option>)}</select></label><label>Supplier<select name="supplier" required defaultValue=""><option value="">Select supplier</option>{suppliers.filter((supplier) => supplier.status === 'active').map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}</select></label><label>Order number<input name="order_number" required /></label><label>Order date<input name="order_date" required type="date" defaultValue={todayDate} /></label><label>Expected delivery<input name="expected_delivery_date" type="date" /></label>{(purchaseRequests.find((item) => item.id === selectedPurchaseRequestId)?.items ?? []).map((line) => <div className="api-item-row" key={line.id}><span>{line.material_name} ({line.unit_of_measure}) · requested {line.quantity}</span><label>Order quantity<input name={`quantity_${line.id}`} min="0.001" max={line.quantity} step="0.001" type="number" defaultValue={line.quantity} /></label><label>Unit price GHS<input name={`price_${line.id}`} min="0" step="0.01" type="number" defaultValue={line.estimated_unit_cost} /></label></div>)}<label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'deliveries' && <><label>Issued purchase order<select name="purchase_order" onChange={(event) => setSelectedOrderId(event.target.value)} required value={selectedOrderId}><option value="">Select issued purchase order</option>{orders.filter((item) => item.status === 'issued').map((item) => <option key={item.id} value={item.id}>{item.order_number}</option>)}</select></label><label>Delivery note<input name="delivery_note_number" /></label><label>Delivery date<input name="delivery_date" required type="date" defaultValue={todayDate} /></label>{(orders.find((item) => item.id === selectedOrderId)?.items ?? []).map((line) => <div className="api-item-row" key={line.id}><span>{line.material_name} · ordered {line.quantity}</span><label>Accepted<input name={`accepted_${line.id}`} min="0" max={line.quantity} step="0.001" type="number" defaultValue={line.quantity} /></label><label>Rejected<input name={`rejected_${line.id}`} min="0" max={line.quantity} step="0.001" type="number" defaultValue="0" /></label></div>)}<label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'suppliers' && <>
        <label>Supplier name<input defaultValue={editingSupplier?.name ?? ''} name="name" onChange={(e) => suggestCodeFromName(e.currentTarget.form, e.target.value, Boolean(editingSupplier))} required /></label>
        <label>Supplier code<input defaultValue={editingSupplier?.code ?? ''} name="code" onChange={(e) => markCodeManual(e.currentTarget)} /></label>
        <label>Contact person<input defaultValue={editingSupplier?.contact_person ?? ''} name="contact_person" /></label>
        <label>Email<input defaultValue={editingSupplier?.email ?? ''} name="email" type="email" /></label>
        <label>Phone<input defaultValue={editingSupplier?.phone ?? ''} name="phone" /></label>
        <label>Status<select defaultValue={editingSupplier?.status ?? 'active'} name="status"><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
        <label className="api-form-wide">Address<input defaultValue={editingSupplier?.address ?? ''} name="address" /></label>
        <label className="api-form-wide">Notes<textarea defaultValue={editingSupplier?.notes ?? ''} name="notes" rows={2} /></label>
      </>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => { setShowForm(false); setEditingSupplier(null) }} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE RECORDS</span><h2>{tab === 'requests' ? 'Material requests' : tab === 'purchases' ? 'Purchase requests' : tab === 'orders' ? 'Purchase orders' : tab === 'deliveries' ? 'Goods received' : 'Suppliers'}</h2></div><span className="record-count">{count} records</span></div>
      {loading ? <p className="api-loading">Loading procurement records…</p> : count ? (
        <ProcurementTable
          tab={tab}
          requests={requests}
          purchaseRequests={purchaseRequests}
          orders={orders}
          deliveries={deliveries}
          suppliers={suppliers}
          projects={projects}
          locations={locations}
          receivingId={receivingId}
          receivingLocation={receivingLocation}
          setReceivingId={setReceivingId}
          setReceivingLocation={setReceivingLocation}
          onTransition={transition}
          onConfirm={confirmDelivery}
          onView={setDetailItem}
          onEditSupplier={(supplier) => { setEditingSupplier(supplier); setShowForm(true); setNotice('') }}
          onDeleteSupplier={(supplier) => void deleteSupplier(supplier)}
          canRequest={canRequest}
          canReviewMaterials={canProcure}
          canSubmitPurchase={canSubmitPurchase}
          canReviewPurchase={canReviewPurchase}
          canProcure={canProcure}
          canReceive={canReceive}
          canManageSuppliers={canManageSuppliers}
        />
      ) : <EmptyState description="Requests and supplier records will appear here from the procurement APIs." icon="procurement" title="No procurement records" />}
    </section>

    <DetailModal
      open={Boolean(detailItem)}
      eyebrow={detailItem?.kind === 'request' ? 'MATERIAL REQUEST' : detailItem?.kind === 'purchase' ? 'PURCHASE REQUEST' : detailItem?.kind === 'order' ? 'PURCHASE ORDER' : detailItem?.kind === 'delivery' ? 'DELIVERY' : 'SUPPLIER'}
      title={(() => {
        if (!detailItem) return ''
        if (detailItem.kind === 'request') return detailItem.record.purpose
        if (detailItem.kind === 'purchase') return requests.find((r) => r.id === detailItem.record.material_request)?.purpose ?? 'Purchase request'
        if (detailItem.kind === 'order') return detailItem.record.order_number
        if (detailItem.kind === 'delivery') return detailItem.record.delivery_note_number || detailItem.record.id.slice(0, 8)
        return detailItem.record.name
      })()}
      subtitle={detailItem?.kind === 'supplier' && detailItem.record.code ? `Code: ${detailItem.record.code}` : undefined}
      fields={(() => {
        if (!detailItem) return [] as DetailField[]
        if (detailItem.kind === 'request') {
          const item = detailItem.record
          return [
            { label: 'Project', value: projectName(item.project) },
            { label: 'Site', value: siteName(item.site) },
            { label: 'Priority', value: item.priority },
            { label: 'Need by', value: item.need_by || 'Not set' },
            { label: 'Status', value: item.status.replaceAll('_', ' ') },
            { label: 'Items', value: item.items.map((l) => `${l.material_name} × ${l.quantity} ${l.unit_of_measure}`).join(', ') || 'None' },
          ]
        }
        if (detailItem.kind === 'purchase') {
          const item = detailItem.record
          return [
            { label: 'Status', value: item.status.replaceAll('_', ' ') },
            { label: 'Items', value: item.items.map((l) => `${l.material_name} × ${l.quantity} @ GHS ${l.estimated_unit_cost}`).join(', ') || 'None' },
            { label: 'Reviewer comment', value: item.reviewer_comment || 'None' },
          ]
        }
        if (detailItem.kind === 'order') {
          const item = detailItem.record
          return [
            { label: 'Supplier', value: suppliers.find((s) => s.id === item.supplier)?.name ?? 'Supplier' },
            { label: 'Order date', value: item.order_date },
            { label: 'Expected delivery', value: item.expected_delivery_date || 'Not set' },
            { label: 'Status', value: item.status },
            { label: 'Lines', value: item.items.map((l) => `${l.material_name} × ${l.quantity} (GHS ${l.line_total})`).join(', ') || 'None' },
          ]
        }
        if (detailItem.kind === 'delivery') {
          const item = detailItem.record
          return [
            { label: 'Order', value: orders.find((o) => o.id === item.purchase_order)?.order_number ?? 'Order' },
            { label: 'Delivery date', value: item.delivery_date },
            { label: 'Status', value: item.status },
            { label: 'Lines', value: item.items.map((l) => `${l.material_name}: accepted ${l.accepted_quantity}, rejected ${l.rejected_quantity}`).join(', ') || 'None' },
          ]
        }
        const item = detailItem.record
        return [
          { label: 'Contact person', value: item.contact_person || 'Not set' },
          { label: 'Email', value: item.email || 'Not set' },
          { label: 'Phone', value: item.phone || 'Not set' },
          { label: 'Address', value: item.address || 'Not set' },
          { label: 'Status', value: item.status },
        ]
      })()}
      description={(() => {
        if (!detailItem) return undefined
        if (detailItem.kind === 'request') return detailItem.record.reviewer_comment ? `Reviewer comment: ${detailItem.record.reviewer_comment}` : undefined
        if (detailItem.kind === 'purchase' || detailItem.kind === 'order' || detailItem.kind === 'delivery' || detailItem.kind === 'supplier') return detailItem.record.notes
        return undefined
      })()}
      actions={(() => {
        if (detailItem?.kind === 'request' && canProcure && detailItem.record.status === 'submitted') {
          return <>
            <button
              className="button-primary"
              onClick={() => { void transition('requests', detailItem.record.id, 'review', 'approved'); setDetailItem(null) }}
              type="button"
            >
              Approve
            </button>
            <button
              className="button-secondary danger-text"
              onClick={() => { void transition('requests', detailItem.record.id, 'review', 'returned'); setDetailItem(null) }}
              type="button"
            >
              Return
            </button>
          </>
        }
        if (detailItem?.kind === 'supplier' && canManageSuppliers) {
          return (
            <button
              className="button-primary"
              onClick={() => {
                setTab('suppliers')
                setEditingSupplier(detailItem.record)
                setShowForm(true)
                setDetailItem(null)
              }}
              type="button"
            >
              Edit supplier
            </button>
          )
        }
        return undefined
      })()}
      onClose={() => setDetailItem(null)}
    />
  </div>
}

type DetailState =
  | { kind: 'request'; record: MaterialRequest }
  | { kind: 'purchase'; record: PurchaseRequest }
  | { kind: 'order'; record: PurchaseOrder }
  | { kind: 'delivery'; record: Delivery }
  | { kind: 'supplier'; record: Supplier }

function ProcurementTable(props: {
  tab: Tab; requests: MaterialRequest[]; purchaseRequests: PurchaseRequest[]; orders: PurchaseOrder[]
  deliveries: Delivery[]; suppliers: Supplier[]; projects: Project[]; locations: Location[]
  receivingId: string; receivingLocation: string; setReceivingId: (id: string) => void; setReceivingLocation: (id: string) => void
  onTransition: (kind: 'requests' | 'purchases' | 'orders', id: string, action: string, decision?: string) => void
  onConfirm: (delivery: Delivery) => void; onView: (detail: DetailState) => void
  onEditSupplier: (supplier: Supplier) => void; onDeleteSupplier: (supplier: Supplier) => void
  canRequest: boolean; canReviewMaterials: boolean; canSubmitPurchase: boolean; canReviewPurchase: boolean
  canProcure: boolean; canReceive: boolean; canManageSuppliers: boolean
}) {
  const project = (id: string) => props.projects.find((item) => item.id === id)?.name ?? 'Project'
  return <div className="table-scroll"><table className="project-table expanded"><thead>{props.tab === 'requests' ? <tr><th>Project</th><th>Purpose / items</th><th>Need by</th><th>Priority</th><th>Status</th><th>Actions</th></tr> : props.tab === 'purchases' ? <tr><th>Source request</th><th>Items</th><th>Status</th><th>Review comment</th><th>Actions</th></tr> : props.tab === 'orders' ? <tr><th>Order</th><th>Supplier</th><th>Purchase request</th><th>Lines</th><th>Status</th><th>Actions</th></tr> : props.tab === 'deliveries' ? <tr><th>Delivery note</th><th>Order</th><th>Date</th><th>Lines</th><th>Status</th><th>Actions</th></tr> : <tr><th>Supplier</th><th>Contact</th><th>Email / Phone</th><th>Status</th><th>Actions</th></tr>}</thead><tbody>
    {props.tab === 'requests' && props.requests.map((item) => <tr key={item.id}><td>{project(item.project)}</td><td><button className="project-link" onClick={() => props.onView({ kind: 'request', record: item })} type="button">{item.purpose}</button><div className="project-meta">{item.items.map((line) => `${line.material_name} × ${line.quantity} ${line.unit_of_measure}`).join(' · ')}</div></td><td>{item.need_by || '—'}</td><td>{item.priority}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView({ kind: 'request', record: item })} type="button">View</button>{props.canRequest && ['draft', 'returned'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('requests', item.id, 'submit')} type="button">Submit</button>}{props.canReviewMaterials && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('requests', item.id, 'review', 'approved')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('requests', item.id, 'review', 'returned')} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'purchases' && props.purchaseRequests.map((item) => <tr key={item.id}><td><button className="project-link" onClick={() => props.onView({ kind: 'purchase', record: item })} type="button">{props.requests.find((request) => request.id === item.material_request)?.purpose ?? 'Material request'}</button></td><td>{item.items.map((line) => `${line.material_name} × ${line.quantity}`).join(' · ')}</td><td>{item.status}</td><td>{item.reviewer_comment || '—'}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView({ kind: 'purchase', record: item })} type="button">View</button>{props.canSubmitPurchase && ['draft', 'returned'].includes(item.status) && <button className="text-button" onClick={() => props.onTransition('purchases', item.id, 'submit')} type="button">Submit</button>}{props.canReviewPurchase && item.status === 'submitted' && <><button className="text-button" onClick={() => props.onTransition('purchases', item.id, 'review', 'approved')} type="button">Approve</button><button className="text-button danger-text" onClick={() => props.onTransition('purchases', item.id, 'review', 'returned')} type="button">Return</button></>}</div></td></tr>)}
    {props.tab === 'orders' && props.orders.map((item) => <tr key={item.id}><td><button className="project-link" onClick={() => props.onView({ kind: 'order', record: item })} type="button">{item.order_number}</button></td><td>{props.suppliers.find((supplier) => supplier.id === item.supplier)?.name ?? 'Supplier'}</td><td>{item.purchase_request.slice(0, 8)}</td><td>{item.items.map((line) => `${line.material_name} × ${line.quantity}`).join(' · ')}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView({ kind: 'order', record: item })} type="button">View</button>{props.canProcure && item.status === 'draft' && <button className="text-button" onClick={() => props.onTransition('orders', item.id, 'issue')} type="button">Issue order</button>}</div></td></tr>)}
    {props.tab === 'deliveries' && props.deliveries.map((item) => {
      const order = props.orders.find((entry) => entry.id === item.purchase_order)
      const purchase = props.purchaseRequests.find((entry) => entry.id === order?.purchase_request)
      const projectId = props.requests.find((entry) => entry.id === purchase?.material_request)?.project
      const validLocations = props.locations.filter((location) => !location.project || location.project === projectId)
      return <tr key={item.id}><td><button className="project-link" onClick={() => props.onView({ kind: 'delivery', record: item })} type="button">{item.delivery_note_number || item.id.slice(0, 8)}</button></td><td>{order?.order_number ?? 'Order'}</td><td>{item.delivery_date}</td><td>{item.items.map((line) => `${line.material_name}: accepted ${line.accepted_quantity}, rejected ${line.rejected_quantity}`).join(' · ')}</td><td>{item.status}</td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView({ kind: 'delivery', record: item })} type="button">View</button>{props.canReceive && item.status === 'draft' && (props.receivingId === item.id ? <><select aria-label="Receiving stock location" onChange={(event) => props.setReceivingLocation(event.target.value)} value={props.receivingLocation}><option value="">Select stock location</option>{validLocations.map((location) => <option key={location.id} value={location.id}>{location.code ? `${location.code} · ` : ''}{location.name}</option>)}</select><button className="text-button" onClick={() => props.onConfirm(item)} type="button">Confirm receipt</button></> : <button className="text-button" onClick={() => { props.setReceivingId(item.id); props.setReceivingLocation('') }} type="button">Receive goods</button>)}</div></td></tr>
    })}
    {props.tab === 'suppliers' && props.suppliers.map((item) => <tr key={item.id}><td><button className="project-link" onClick={() => props.onView({ kind: 'supplier', record: item })} type="button">{item.name}</button><span className="project-meta">{item.code || '—'}</span></td><td>{item.contact_person || '—'}</td><td>{[item.email, item.phone].filter(Boolean).join(' · ') || '—'}</td><td><span className={`status-badge ${item.status}`}>{item.status}</span></td><td><div className="row-actions"><button className="text-button" onClick={() => props.onView({ kind: 'supplier', record: item })} type="button">View</button>{props.canManageSuppliers && <button className="text-button" onClick={() => props.onEditSupplier(item)} type="button">Edit</button>}{props.canManageSuppliers && <button className="text-button danger-text" onClick={() => props.onDeleteSupplier(item)} type="button">Delete</button>}</div></td></tr>)}
  </tbody></table></div>
}
