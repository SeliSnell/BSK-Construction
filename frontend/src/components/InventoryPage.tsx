import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiDelete, apiList, apiRequest, ApiError, unwrapList } from '../api'
import { MATERIAL_CATEGORIES, MATERIAL_UNITS, slugifyCode } from '../formHelpers'
import { DetailModal, type DetailField } from './DetailModal'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type SiteOption = { id: string; project: string; code: string; name: string; status: string }
type SupplierOption = { id: string; code: string; name: string; status: string }
type Material = {
  id: string; supplier: string | null; supplier_name?: string | null
  code: string; name: string; category: string; description: string
  unit_of_measure: string; unit_cost: string; reorder_threshold: string; status: string
}
type Location = {
  id: string; project: string | null; site: string | null; site_name?: string | null; site_code?: string | null
  code: string; name: string; location_type: string; address: string; is_active: boolean
}
type Balance = {
  id: string; material: string; material_name: string; material_code: string
  unit_of_measure: string; location: string; location_name: string; quantity_on_hand: string; updated_at: string
}
type Movement = {
  id: string; movement_type: string; material: string; from_location: string | null; to_location: string | null
  quantity: string; reference: string; notes: string; created_by_name?: string | null; created_at: string
}
type PurchaseRequest = { id: string; material_request: string; status: string; items: { id: string; material: string; material_name: string; unit_of_measure: string; quantity: string }[] }
type ScopedPurchaseRequest = PurchaseRequest & { project: string }
type Allocation = {
  id: string; project: string; material: string; material_name: string; material_code: string
  unit_of_measure: string; source_location: string; source_location_name: string
  destination_location: string; destination_location_name: string; purchase_request_line: string | null
  allocated_quantity: string; remaining_quantity: string; notes: string; created_at: string
}
type Props = { organizationId: string; organizationName: string; projects: Project[]; canManage: boolean; canLinkPurchaseRequests: boolean; activeProjectId?: string }

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The inventory service could not be reached.'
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

export function InventoryPage({ organizationId, organizationName, projects, canManage, canLinkPurchaseRequests, activeProjectId }: Props) {
  const [materials, setMaterials] = useState<Material[]>([])
  const [suppliers, setSuppliers] = useState<SupplierOption[]>([])
  const [locations, setLocations] = useState<Location[]>([])
  const [sites, setSites] = useState<SiteOption[]>([])
  const [balances, setBalances] = useState<Balance[]>([])
  const [movements, setMovements] = useState<Movement[]>([])
  const [allocations, setAllocations] = useState<Allocation[]>([])
  const [purchaseRequests, setPurchaseRequests] = useState<ScopedPurchaseRequest[]>([])
  const [tab, setTab] = useState<'materials' | 'locations' | 'balances' | 'movements' | 'allocations'>('materials')
  const [editingMaterial, setEditingMaterial] = useState<Material | null>(null)
  const [editingLocation, setEditingLocation] = useState<Location | null>(null)
  const [locationProjectId, setLocationProjectId] = useState(activeProjectId ?? '')
  const [detailItem, setDetailItem] = useState<
    | { kind: 'material'; record: Material }
    | { kind: 'location'; record: Location }
    | { kind: 'balance'; record: Balance }
    | { kind: 'movement'; record: Movement }
    | { kind: 'allocation'; record: Allocation }
    | null
  >(null)
  const [allocationProjectId, setAllocationProjectId] = useState(activeProjectId ?? '')
  const [allocationMaterialId, setAllocationMaterialId] = useState('')
  const [allocationSourceId, setAllocationSourceId] = useState('')
  const [allocationDestinationId, setAllocationDestinationId] = useState('')
  const [allocationRequestLineId, setAllocationRequestLineId] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [movementType, setMovementType] = useState<'adjustment_in' | 'adjustment_out' | 'transfer'>('adjustment_in')
  const [formName, setFormName] = useState('')
  const [formCode, setFormCode] = useState('')
  const [codeTouched, setCodeTouched] = useState(false)
  const [categoryChoice, setCategoryChoice] = useState('')
  const [customCategory, setCustomCategory] = useState('')
  const [unitChoice, setUnitChoice] = useState('bag')
  const [customUnit, setCustomUnit] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const org = encodeURIComponent(organizationId)
      const [materialRows, locationRows, balanceRows, movementRows, allocationPages, purchaseRequestPages, supplierRows, siteRows] = await Promise.all([
        apiList<Material>(`/api/inventory/materials/?organization=${org}&page_size=100`, signal),
        apiList<Location>(`/api/inventory/stock-locations/?organization=${org}&page_size=100`, signal),
        apiList<Balance>(`/api/inventory/stock-balances/?organization=${org}&page_size=100`, signal),
        apiList<Movement>(`/api/inventory/stock-movements/?organization=${org}&page_size=100`, signal),
        Promise.all(projects.map((project) => apiList<Allocation>(`/api/inventory/material-allocations/?project=${encodeURIComponent(project.id)}&page_size=100`, signal))),
        Promise.all(projects.map((project) => canLinkPurchaseRequests
          ? apiList<PurchaseRequest>(`/api/procurement/purchase-requests/?project=${encodeURIComponent(project.id)}&page_size=100`, signal)
          : Promise.resolve([]))),
        organizationId
          ? apiList<SupplierOption>(`/api/procurement/suppliers/?organization=${org}&page_size=100`, signal).catch(() => [])
          : Promise.resolve([]),
        organizationId
          ? apiList<SiteOption>(`/api/projects/sites/?organization=${org}&status=active&page_size=100`, signal).catch(() => [])
          : Promise.resolve([]),
      ])
      const scopedPurchaseRequests = purchaseRequestPages.flatMap((page, index) => unwrapList(page).map((purchaseRequest) => ({
        ...purchaseRequest,
        project: projects[index].id,
      })))
      setMaterials(unwrapList(materialRows)); setLocations(unwrapList(locationRows)); setBalances(unwrapList(balanceRows)); setMovements(unwrapList(movementRows)); setAllocations(allocationPages.flatMap(unwrapList)); setPurchaseRequests(scopedPurchaseRequests)
      setSuppliers(unwrapList(supplierRows as SupplierOption[]))
      setSites(unwrapList(siteRows as SiteOption[]))
      setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId, projects, canLinkPurchaseRequests])

  // oxlint-disable-next-line react/set-state-in-effect -- The inventory tables are populated after API requests complete.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  function closeForm() {
    setShowForm(false)
    setEditingMaterial(null)
    setEditingLocation(null)
    setLocationProjectId('')
    setFormName('')
    setFormCode('')
    setCodeTouched(false)
    setCategoryChoice('')
    setCustomCategory('')
    setUnitChoice('bag')
    setCustomUnit('')
    setMovementType('adjustment_in')
  }

  function openNewForm() {
    closeForm()
    setShowForm(true)
  }

  function openEditMaterial(item: Material) {
    closeForm()
    setEditingMaterial(item)
    setFormName(item.name)
    setFormCode(item.code)
    setCodeTouched(true)
    const isPresetCategory = (MATERIAL_CATEGORIES as readonly string[]).includes(item.category)
    setCategoryChoice(item.category ? (isPresetCategory ? item.category : '__other__') : '')
    setCustomCategory(isPresetCategory ? '' : item.category)
    const isPresetUnit = MATERIAL_UNITS.some((u) => u.value === item.unit_of_measure)
    setUnitChoice(isPresetUnit ? item.unit_of_measure : '__other__')
    setCustomUnit(isPresetUnit ? '' : item.unit_of_measure)
    setShowForm(true)
  }

  function openEditLocation(item: Location) {
    closeForm()
    setEditingLocation(item)
    setFormName(item.name)
    setFormCode(item.code)
    setCodeTouched(true)
    setShowForm(true)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form.entries())
    let method: 'POST' | 'PATCH' = 'POST'
    let path = ''
    let payload: Record<string, unknown> = values

    if (tab === 'materials') {
      method = editingMaterial ? 'PATCH' : 'POST'
      path = `/api/inventory/materials/${editingMaterial ? `${editingMaterial.id}/` : ''}`
      const resolvedCategory = categoryChoice === '__other__' ? customCategory.trim() : categoryChoice
      const resolvedUnit = unitChoice === '__other__' ? customUnit.trim() : unitChoice
      payload = {
        ...values,
        name: formName.trim(),
        code: formCode.trim(),
        category: resolvedCategory,
        unit_of_measure: resolvedUnit,
        organization: organizationId,
        supplier: values.supplier || null,
        status: values.status || 'active',
      }
    } else if (tab === 'locations') {
      method = editingLocation ? 'PATCH' : 'POST'
      path = `/api/inventory/stock-locations/${editingLocation ? `${editingLocation.id}/` : ''}`
      payload = editingLocation
        ? {
          code: formCode.trim(),
          name: formName.trim(),
          location_type: values.location_type,
          address: values.address,
          is_active: values.is_active === 'true',
        }
        : {
          ...values,
          name: formName.trim(),
          code: formCode.trim(),
          organization: organizationId,
          project: values.project || null,
          site: values.site || null,
          is_active: values.is_active === 'true',
        }
    } else if (tab === 'allocations') {
      path = '/api/inventory/material-allocations/'
      payload = { ...values, purchase_request_line: values.purchase_request_line || null }
    } else {
      path = '/api/inventory/stock-movements/'
      payload = { ...values, from_location: values.from_location || null, to_location: values.to_location || null }
    }

    try {
      await apiRequest(path, { method, body: JSON.stringify(payload) })
      closeForm()
      setNotice(
        tab === 'materials'
          ? (editingMaterial ? 'Material updated.' : 'Material added.')
          : tab === 'locations'
            ? (editingLocation ? 'Stock location updated.' : 'Stock location added.')
            : tab === 'allocations'
              ? 'Material allocated to project.'
              : 'Stock movement recorded.',
      )
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  async function deleteRecord(endpoint: string, id: string, label: string) {
    if (!window.confirm(`Delete "${label}"? This cannot be undone.`)) return
    setSaving(true); setError(''); setNotice('')
    try {
      await apiDelete(`${endpoint}${id}/`)
      closeForm()
      setNotice('Record deleted.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  const rows = tab === 'materials' ? materials : tab === 'locations' ? locations : tab === 'balances' ? balances : tab === 'movements' ? movements : allocations
  const locationLabel = (id: string | null) => id ? locations.find((item) => item.id === id)?.name ?? 'Location' : '—'
  const materialLabel = (id: string) => materials.find((item) => item.id === id)?.name ?? 'Material'
  const projectLabel = (id: string | null) => id ? (projects.find((project) => project.id === id)?.name ?? 'Project') : 'Organization'
  const availableSources = locations.filter((location) =>
    location.is_active
    && (!location.project || location.project === allocationProjectId)
    && balances.some((balance) => balance.location === location.id && balance.material === allocationMaterialId && Number(balance.quantity_on_hand) > 0),
  )
  const projectDestinations = locations.filter((location) => location.is_active && location.project === allocationProjectId)
  const selectedSourceBalance = balances.find((balance) => balance.location === allocationSourceId && balance.material === allocationMaterialId)
  const availablePurchaseRequestLines = purchaseRequests
    .filter((purchaseRequest) => purchaseRequest.project === allocationProjectId && purchaseRequest.status === 'approved')
    .flatMap((purchaseRequest) => purchaseRequest.items
      .filter((line) => line.material === allocationMaterialId)
      .map((line) => ({ ...line, purchaseRequestId: purchaseRequest.id })))
  const purchaseRequestLineLabel = (lineId: string | null) => {
    if (!lineId) return '—'
    const request = purchaseRequests.find((purchaseRequest) => purchaseRequest.items.some((line) => line.id === lineId))
    const line = request?.items.find((item) => item.id === lineId)
    return request && line ? `${request.id.slice(0, 8)} · ${line.material_name}` : 'Linked purchase request line'
  }
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Inventory</h1><p>Manage material catalogues, stock locations, on-hand balances, allocations, and stock movements.</p></div>{canManage && tab !== 'balances' && <button className="button-primary" onClick={() => { if (showForm) { closeForm() } else { openNewForm() } }} type="button">{showForm ? 'Close form' : tab === 'materials' ? 'Add material' : tab === 'locations' ? 'Add location' : tab === 'allocations' ? 'Allocate material' : 'Record movement'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Inventory sections" className="module-tabs" role="tablist">{(['materials', 'locations', 'balances', 'movements', 'allocations'] as const).map((item) => <button aria-selected={tab === item} className={tab === item ? 'active' : ''} key={item} onClick={() => { setTab(item); closeForm() }} role="tab" type="button">{item[0].toUpperCase() + item.slice(1)}</button>)}</div>
    {showForm && canManage && <form className="panel api-form" key={editingMaterial?.id ?? editingLocation?.id ?? `${tab}-new`} onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">STOCK MANAGEMENT</span><h2>{tab === 'materials' ? (editingMaterial ? 'Edit material' : 'New material') : tab === 'locations' ? (editingLocation ? 'Edit stock location' : 'New stock location') : tab === 'allocations' ? 'Allocate material to a project' : 'Record stock movement'}</h2></div></div><div className="api-form-grid">
      {tab === 'materials' && <>
        <label>Material name<input name="name" onChange={(e) => { const next = e.target.value; setFormName(next); if (!codeTouched) setFormCode(slugifyCode(next, 60)) }} required value={formName} /></label>
        <label>Material code<input name="code" onChange={(e) => { setCodeTouched(true); setFormCode(e.target.value) }} placeholder="Auto-generated if left as suggested" value={formCode} /></label>
        <label>Category<select onChange={(e) => setCategoryChoice(e.target.value)} value={categoryChoice}><option value="">Select category</option>{MATERIAL_CATEGORIES.map((cat) => <option key={cat} value={cat}>{cat}</option>)}<option value="__other__">Other (specify)</option></select></label>
        {categoryChoice === '__other__' && <label>Custom category<input maxLength={100} onChange={(e) => setCustomCategory(e.target.value)} placeholder="Enter category" required value={customCategory} /></label>}
        <label>Unit of measure<select onChange={(e) => setUnitChoice(e.target.value)} required value={unitChoice}>{MATERIAL_UNITS.map((u) => <option key={u.value} value={u.value}>{u.label}</option>)}<option value="__other__">Other (specify)</option></select></label>
        {unitChoice === '__other__' && <label>Custom unit<input maxLength={50} onChange={(e) => setCustomUnit(e.target.value)} placeholder="e.g. drum, bundle" required value={customUnit} /></label>}
        <label>Unit cost (GHS)<input defaultValue={editingMaterial?.unit_cost ?? '0'} name="unit_cost" min="0" step="0.01" type="number" /></label>
        <label>Reorder threshold<input defaultValue={editingMaterial?.reorder_threshold ?? '0'} name="reorder_threshold" min="0" step="0.001" type="number" /></label>
        <label>Supplier (optional)<select defaultValue={editingMaterial?.supplier ?? ''} name="supplier"><option value="">No preferred supplier</option>{suppliers.filter((s) => s.status === 'active' || s.id === editingMaterial?.supplier).map((s) => <option key={s.id} value={s.id}>{s.code ? `${s.code} · ` : ''}{s.name}</option>)}</select></label>
        <label>Status<select defaultValue={editingMaterial?.status ?? 'active'} name="status"><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
        <label className="api-form-wide">Description<textarea defaultValue={editingMaterial?.description ?? ''} name="description" rows={2} /></label>
      </>}
      {tab === 'locations' && <>
        <label>Location name<input name="name" onChange={(e) => { const next = e.target.value; setFormName(next); if (!codeTouched) setFormCode(slugifyCode(next, 60)) }} required value={formName} /></label>
        <label>Location code<input name="code" onChange={(e) => { setCodeTouched(true); setFormCode(e.target.value) }} placeholder="Auto-generated if left as suggested" value={formCode} /></label>
        <label>Type<select defaultValue={editingLocation?.location_type ?? 'warehouse'} name="location_type"><option value="warehouse">Warehouse</option><option value="site">Project site</option><option value="other">Other</option></select></label>
        <label>Status<select defaultValue={editingLocation ? String(editingLocation.is_active) : 'true'} name="is_active"><option value="true">Active</option><option value="false">Inactive</option></select></label>
        {!editingLocation && <>
          <label>Project (for project site)<select name="project" onChange={(e) => setLocationProjectId(e.target.value)} value={locationProjectId}><option value="">Organization location</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>
          <label>Site (optional)<select disabled={!locationProjectId} name="site" defaultValue=""><option value="">All project sites / unspecified</option>{sites.filter((s) => s.project === locationProjectId).map((s) => <option key={s.id} value={s.id}>{s.code} · {s.name}</option>)}</select></label>
        </>}
        <label className="api-form-wide">Address<input defaultValue={editingLocation?.address ?? ''} name="address" /></label>
      </>}
      {tab === 'allocations' && <><label>Project<select name="project" required onChange={(event) => { setAllocationProjectId(event.target.value); setAllocationDestinationId(''); setAllocationRequestLineId('') }} value={allocationProjectId}><option value="">Select project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label><label>Material<select name="material" required onChange={(event) => { setAllocationMaterialId(event.target.value); setAllocationSourceId(''); setAllocationRequestLineId('') }} value={allocationMaterialId}><option value="">Select material</option>{materials.filter((material) => material.status === 'active').map((material) => <option key={material.id} value={material.id}>{material.code ? `${material.code} · ` : ''}{material.name} ({material.unit_of_measure})</option>)}</select></label><label>Source location<select name="source_location" required onChange={(event) => setAllocationSourceId(event.target.value)} value={allocationSourceId}><option value="">Select source with available stock</option>{availableSources.map((location) => { const balance = balances.find((item) => item.location === location.id && item.material === allocationMaterialId); return <option key={location.id} value={location.id}>{location.name} · {balance?.quantity_on_hand} available</option> })}</select></label><label>Project destination<select name="destination_location" required onChange={(event) => setAllocationDestinationId(event.target.value)} value={allocationDestinationId}><option value="">Select project stock location</option>{projectDestinations.map((location) => <option key={location.id} value={location.id}>{location.code ? `${location.code} · ` : ''}{location.name}</option>)}</select>{allocationProjectId && projectDestinations.length === 0 && <span className="project-meta">Add an active project-site location in the Locations tab first.</span>}</label><label>Quantity<input name="allocated_quantity" max={selectedSourceBalance?.quantity_on_hand} min="0.001" required step="0.001" type="number" />{selectedSourceBalance && <span className="project-meta">Available: {selectedSourceBalance.quantity_on_hand} {selectedSourceBalance.unit_of_measure}.</span>}</label><label>Approved purchase request line (optional)<select name="purchase_request_line" onChange={(event) => setAllocationRequestLineId(event.target.value)} value={allocationRequestLineId}><option value="">No request line link</option>{availablePurchaseRequestLines.map((line) => <option key={line.id} value={line.id}>{line.purchaseRequestId.slice(0, 8)} · {line.material_name} × {line.quantity}</option>)}</select></label><label className="api-form-wide">Notes<textarea name="notes" rows={2} /></label></>}
      {tab === 'movements' && <>
        <label>Movement type<select name="movement_type" onChange={(e) => setMovementType(e.target.value as 'adjustment_in' | 'adjustment_out' | 'transfer')} value={movementType}><option value="adjustment_in">Positive adjustment (initial / opening stock)</option><option value="adjustment_out">Negative adjustment</option><option value="transfer">Transfer between warehouses</option></select></label>
        <label>Material<select name="material" required defaultValue=""><option value="">Select material</option>{materials.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name}</option>)}</select></label>
        {movementType !== 'adjustment_in' && (
          <label key={`from-${movementType}`}>From location<select name="from_location" required defaultValue=""><option value="">{movementType === 'transfer' ? 'Select source warehouse' : 'Select source location'}</option>{locations.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name}</option>)}</select></label>
        )}
        {movementType !== 'adjustment_out' && (
          <label key={`to-${movementType}`}>To location<select name="to_location" required defaultValue=""><option value="">{movementType === 'transfer' ? 'Select destination warehouse' : 'Select destination location'}</option>{locations.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name}</option>)}</select></label>
        )}
        {movementType === 'transfer' && <p className="api-form-wide project-meta">Every active location is listed. A transfer needs two different locations. Stock issued to a project site for site use is recorded under Allocations.</p>}
        <label>Quantity<input name="quantity" min="0.001" required step="0.001" type="number" /></label>
        <label>Reference<input name="reference" placeholder="e.g. OPENING-STOCK-001" /></label>
        <label className="api-form-wide">Reason / notes<textarea name="notes" placeholder="Required for stock adjustments" rows={2} /></label>
      </>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={closeForm} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE STOCK DATA</span><h2>{tab[0].toUpperCase() + tab.slice(1)}</h2></div><span className="record-count">{rows.length} records</span></div>{loading ? <p className="api-loading">Loading inventory…</p> : rows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>
      {tab === 'materials' ? <tr><th>Material</th><th>Category</th><th>Supplier</th><th>Unit</th><th>Unit cost</th><th>Reorder at</th><th>Status</th><th>Actions</th></tr>
        : tab === 'locations' ? <tr><th>Location</th><th>Code</th><th>Type</th><th>Project / Site</th><th>Status</th><th>Actions</th></tr>
        : tab === 'balances' ? <tr><th>Material</th><th>Location</th><th>Quantity on hand</th><th>Unit</th><th>Updated</th><th>Actions</th></tr>
        : tab === 'allocations' ? <tr><th>Project</th><th>Material</th><th>Purchase request</th><th>Source</th><th>Destination</th><th>Allocated</th><th>Remaining</th><th>Created</th><th>Actions</th></tr>
        : <tr><th>Material</th><th>Movement</th><th>From</th><th>To</th><th>Quantity</th><th>Actor</th><th>Reference</th><th>Recorded</th><th>Actions</th></tr>}
    </thead><tbody>
      {tab === 'materials' && materials.map((item) => (
        <tr key={item.id}>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'material', record: item })} type="button">{item.code ? `${item.code} · ` : ''}{item.name}</button></td>
          <td>{item.category || '—'}</td>
          <td>{item.supplier_name || '—'}</td>
          <td>{item.unit_of_measure}</td>
          <td>GHS {Number(item.unit_cost).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td>
          <td>{item.reorder_threshold}</td>
          <td><span className={`status-badge ${item.status}`}>{item.status}</span></td>
          <td><div className="row-actions">
            <button className="text-button" onClick={() => setDetailItem({ kind: 'material', record: item })} type="button">View</button>
            {canManage && <button className="text-button" onClick={() => openEditMaterial(item)} type="button">Edit</button>}
            {canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('/api/inventory/materials/', item.id, item.name)} type="button">Delete</button>}
          </div></td>
        </tr>
      ))}
      {tab === 'locations' && locations.map((item) => (
        <tr key={item.id}>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'location', record: item })} type="button">{item.name}</button></td>
          <td>{item.code || '—'}</td>
          <td>{item.location_type}</td>
          <td>{projectLabel(item.project)}{item.site_name ? ` · ${item.site_name}` : ''}</td>
          <td><span className={`status-badge ${item.is_active ? 'active' : 'inactive'}`}>{item.is_active ? 'Active' : 'Inactive'}</span></td>
          <td><div className="row-actions">
            <button className="text-button" onClick={() => setDetailItem({ kind: 'location', record: item })} type="button">View</button>
            {canManage && <button className="text-button" onClick={() => openEditLocation(item)} type="button">Edit</button>}
            {canManage && <button className="text-button danger-text" onClick={() => void deleteRecord('/api/inventory/stock-locations/', item.id, item.name)} type="button">Delete</button>}
          </div></td>
        </tr>
      ))}
      {tab === 'balances' && balances.map((item) => (
        <tr key={item.id}>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'balance', record: item })} type="button">{item.material_code ? `${item.material_code} · ` : ''}{item.material_name}</button></td>
          <td>{item.location_name}</td>
          <td>{item.quantity_on_hand}</td>
          <td>{item.unit_of_measure}</td>
          <td>{new Date(item.updated_at).toLocaleString()}</td>
          <td><button className="text-button" onClick={() => setDetailItem({ kind: 'balance', record: item })} type="button">View</button></td>
        </tr>
      ))}
      {tab === 'allocations' && allocations.map((item) => (
        <tr key={item.id}>
          <td>{projects.find((project) => project.id === item.project)?.name ?? 'Project'}</td>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'allocation', record: item })} type="button">{item.material_code ? `${item.material_code} · ` : ''}{item.material_name}</button></td>
          <td>{purchaseRequestLineLabel(item.purchase_request_line)}</td>
          <td>{item.source_location_name}</td>
          <td>{item.destination_location_name}</td>
          <td>{item.allocated_quantity} {item.unit_of_measure}</td>
          <td>{item.remaining_quantity} {item.unit_of_measure}</td>
          <td>{new Date(item.created_at).toLocaleDateString()}</td>
          <td><button className="text-button" onClick={() => setDetailItem({ kind: 'allocation', record: item })} type="button">View</button></td>
        </tr>
      ))}
      {tab === 'movements' && movements.map((item) => (
        <tr key={item.id}>
          <td><button className="project-link" onClick={() => setDetailItem({ kind: 'movement', record: item })} type="button">{materialLabel(item.material)}</button></td>
          <td>{item.movement_type.replaceAll('_', ' ')}</td>
          <td>{locationLabel(item.from_location)}</td>
          <td>{locationLabel(item.to_location)}</td>
          <td>{item.quantity}</td>
          <td>{item.created_by_name || '—'}</td>
          <td>{item.reference || item.notes || '—'}</td>
          <td>{new Date(item.created_at).toLocaleString()}</td>
          <td><button className="text-button" onClick={() => setDetailItem({ kind: 'movement', record: item })} type="button">View</button></td>
        </tr>
      ))}
    </tbody></table></div> : <EmptyState description="Catalogue and stock records are loaded from the inventory API." icon="inventory" title="No inventory records" />}</section>

    <DetailModal
      open={Boolean(detailItem)}
      eyebrow={detailItem?.kind === 'material' ? 'MATERIAL' : detailItem?.kind === 'location' ? 'STOCK LOCATION' : detailItem?.kind === 'balance' ? 'STOCK BALANCE' : detailItem?.kind === 'movement' ? 'STOCK MOVEMENT' : 'MATERIAL ALLOCATION'}
      title={(() => {
        if (!detailItem) return ''
        if (detailItem.kind === 'material') return detailItem.record.name
        if (detailItem.kind === 'location') return detailItem.record.name
        if (detailItem.kind === 'balance') return `${detailItem.record.material_name} — ${detailItem.record.location_name}`
        if (detailItem.kind === 'movement') return `${materialLabel(detailItem.record.material)} (${detailItem.record.movement_type.replaceAll('_', ' ')})`
        return `${detailItem.record.material_name} — ${detailItem.record.destination_location_name}`
      })()}
      subtitle={(() => {
        if (!detailItem) return undefined
        if ((detailItem.kind === 'material' || detailItem.kind === 'location') && detailItem.record.code) return `Code: ${detailItem.record.code}`
        return undefined
      })()}
      fields={(() => {
        if (!detailItem) return [] as DetailField[]
        if (detailItem.kind === 'material') {
          const item = detailItem.record
          return [
            { label: 'Category', value: item.category || 'Not set' },
            { label: 'Supplier', value: item.supplier_name || 'None' },
            { label: 'Unit', value: item.unit_of_measure },
            { label: 'Unit cost', value: `GHS ${Number(item.unit_cost).toLocaleString('en-GH', { minimumFractionDigits: 2 })}` },
            { label: 'Reorder threshold', value: item.reorder_threshold },
            { label: 'Status', value: item.status },
          ]
        }
        if (detailItem.kind === 'location') {
          const item = detailItem.record
          return [
            { label: 'Type', value: item.location_type },
            { label: 'Project', value: projectLabel(item.project) },
            { label: 'Site', value: item.site_name ? `${item.site_code ? `${item.site_code} · ` : ''}${item.site_name}` : 'None' },
            { label: 'Address', value: item.address || 'Not set' },
            { label: 'Status', value: item.is_active ? 'Active' : 'Inactive' },
          ]
        }
        if (detailItem.kind === 'balance') {
          const item = detailItem.record
          return [
            { label: 'Location', value: item.location_name },
            { label: 'Quantity on hand', value: `${item.quantity_on_hand} ${item.unit_of_measure}` },
            { label: 'Updated', value: new Date(item.updated_at).toLocaleString() },
          ]
        }
        if (detailItem.kind === 'movement') {
          const item = detailItem.record
          return [
            { label: 'Type', value: item.movement_type.replaceAll('_', ' ') },
            { label: 'From', value: locationLabel(item.from_location) },
            { label: 'To', value: locationLabel(item.to_location) },
            { label: 'Quantity', value: item.quantity },
            { label: 'Actor', value: item.created_by_name || 'System' },
            { label: 'Reference', value: item.reference || '—' },
            { label: 'Recorded', value: new Date(item.created_at).toLocaleString() },
          ]
        }
        const item = detailItem.record
        return [
          { label: 'Project', value: projectLabel(item.project) },
          { label: 'Source', value: item.source_location_name },
          { label: 'Destination', value: item.destination_location_name },
          { label: 'Allocated', value: `${item.allocated_quantity} ${item.unit_of_measure}` },
          { label: 'Remaining', value: `${item.remaining_quantity} ${item.unit_of_measure}` },
          { label: 'Purchase request', value: purchaseRequestLineLabel(item.purchase_request_line) },
        ]
      })()}
      description={(() => {
        if (!detailItem) return undefined
        if (detailItem.kind === 'material') return detailItem.record.description
        if (detailItem.kind === 'movement' || detailItem.kind === 'allocation') return detailItem.record.notes
        return undefined
      })()}
      actions={detailItem && canManage && (detailItem.kind === 'material' || detailItem.kind === 'location') ? (
        <button
          className="button-primary"
          onClick={() => {
            if (detailItem.kind === 'material') { setTab('materials'); openEditMaterial(detailItem.record) }
            else { setTab('locations'); openEditLocation(detailItem.record) }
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
