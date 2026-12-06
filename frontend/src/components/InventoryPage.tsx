import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState } from './Feedback'

type Project = { id: string; code: string; name: string }
type Material = { id: string; code: string; name: string; category: string; unit_of_measure: string; unit_cost: string; reorder_threshold: string; status: string }
type Location = { id: string; project: string | null; code: string; name: string; location_type: string; is_active: boolean }
type Balance = { id: string; material: string; material_name: string; material_code: string; unit_of_measure: string; location: string; location_name: string; quantity_on_hand: string; updated_at: string }
type Movement = { id: string; movement_type: string; material: string; from_location: string | null; to_location: string | null; quantity: string; reference: string; notes: string; created_at: string }
type Props = { organizationId: string; organizationName: string; projects: Project[]; canManage: boolean }

function errorMessage(error: unknown) {
  if (!(error instanceof ApiError)) return 'The inventory service could not be reached.'
  if (error.details && typeof error.details === 'object') return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message
  return typeof error.details === 'string' ? error.details : error.message
}

export function InventoryPage({ organizationId, organizationName, projects, canManage }: Props) {
  const [materials, setMaterials] = useState<Material[]>([])
  const [locations, setLocations] = useState<Location[]>([])
  const [balances, setBalances] = useState<Balance[]>([])
  const [movements, setMovements] = useState<Movement[]>([])
  const [tab, setTab] = useState<'materials' | 'locations' | 'balances' | 'movements'>('materials')
  const [showForm, setShowForm] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    try {
      const org = encodeURIComponent(organizationId)
      const [materialRows, locationRows, balanceRows, movementRows] = await Promise.all([
        apiList<Material>(`/api/inventory/materials/?organization=${org}&page_size=100`, signal),
        apiList<Location>(`/api/inventory/stock-locations/?organization=${org}&page_size=100`, signal),
        apiList<Balance>(`/api/inventory/stock-balances/?organization=${org}&page_size=100`, signal),
        apiList<Movement>(`/api/inventory/stock-movements/?organization=${org}&page_size=100`, signal),
      ])
      setMaterials(unwrapList(materialRows)); setLocations(unwrapList(locationRows)); setBalances(unwrapList(balanceRows)); setMovements(unwrapList(movementRows)); setError('')
    } catch (cause) { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorMessage(cause)) }
    finally { if (!signal?.aborted) setLoading(false) }
  }, [organizationId])

  // oxlint-disable-next-line react/set-state-in-effect -- The inventory tables are populated after API requests complete.
  useEffect(() => { const controller = new AbortController(); void reload(controller.signal); return () => controller.abort() }, [reload])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form.entries())
    const payload = tab === 'materials' ? { ...values, organization: organizationId }
      : tab === 'locations' ? { ...values, organization: organizationId, project: values.project || null }
        : { ...values, from_location: values.from_location || null, to_location: values.to_location || null }
    const path = tab === 'materials' ? '/api/inventory/materials/' : tab === 'locations' ? '/api/inventory/stock-locations/' : '/api/inventory/stock-movements/'
    try {
      await apiRequest(path, { method: 'POST', body: JSON.stringify(payload) })
      setShowForm(false); setNotice(tab === 'materials' ? 'Material added.' : tab === 'locations' ? 'Stock location added.' : 'Stock movement recorded.')
      await reload()
    } catch (cause) { setError(errorMessage(cause)) }
    finally { setSaving(false) }
  }

  const rows = tab === 'materials' ? materials : tab === 'locations' ? locations : tab === 'balances' ? balances : movements
  const locationLabel = (id: string | null) => id ? locations.find((item) => item.id === id)?.name ?? 'Location' : '—'
  const materialLabel = (id: string) => materials.find((item) => item.id === id)?.name ?? 'Material'
  return <div className="workspace-module">
    <div className="page-heading"><div><span className="eyebrow">{organizationName}</span><h1>Inventory</h1><p>Manage material catalogues, stock locations, on-hand balances, and stock movements.</p></div>{canManage && tab !== 'balances' && <button className="button-primary" onClick={() => setShowForm((visible) => !visible)} type="button">{showForm ? 'Close form' : tab === 'materials' ? 'Add material' : tab === 'locations' ? 'Add location' : 'Record movement'}</button>}</div>
    {error && <div className="api-alert" role="alert">{error}<button onClick={() => void reload()} type="button">Retry</button></div>}{notice && <div className="api-notice" role="status">{notice}</div>}
    <div aria-label="Inventory sections" className="module-tabs" role="tablist">{(['materials', 'locations', 'balances', 'movements'] as const).map((item) => <button aria-selected={tab === item} className={tab === item ? 'active' : ''} key={item} onClick={() => { setTab(item); setShowForm(false) }} role="tab" type="button">{item[0].toUpperCase() + item.slice(1)}</button>)}</div>
    {showForm && canManage && <form className="panel api-form" onSubmit={submit}><div className="panel-heading"><div><span className="eyebrow">STOCK MANAGEMENT</span><h2>{tab === 'materials' ? 'New material' : tab === 'locations' ? 'New stock location' : 'Record stock movement'}</h2></div></div><div className="api-form-grid">
      {tab === 'materials' && <><label>Material name<input name="name" required /></label><label>Material code<input name="code" /></label><label>Category<input name="category" /></label><label>Unit of measure<input name="unit_of_measure" required placeholder="e.g. bag, m3, each" /></label><label>Unit cost (GHS)<input name="unit_cost" min="0" step="0.01" type="number" defaultValue="0" /></label><label>Reorder threshold<input name="reorder_threshold" min="0" step="0.001" type="number" defaultValue="0" /></label><label className="api-form-wide">Description<textarea name="description" rows={2} /></label></>}
      {tab === 'locations' && <><label>Location name<input name="name" required /></label><label>Location code<input name="code" /></label><label>Type<select name="location_type" defaultValue="warehouse"><option value="warehouse">Warehouse</option><option value="site">Project site</option><option value="other">Other</option></select></label><label>Project (for project site)<select name="project" defaultValue=""><option value="">Organization location</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label><label className="api-form-wide">Address<input name="address" /></label></>}
      {tab === 'movements' && <><label>Movement type<select name="movement_type" defaultValue="adjustment_in"><option value="adjustment_in">Positive adjustment</option><option value="adjustment_out">Negative adjustment</option><option value="transfer">Transfer between warehouses</option></select></label><label>Material<select name="material" required defaultValue=""><option value="">Select material</option>{materials.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ''}{item.name}</option>)}</select></label><label>From location<select name="from_location" defaultValue=""><option value="">No source</option>{locations.filter((item) => !item.project && item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>To location<select name="to_location" defaultValue=""><option value="">No destination</option>{locations.filter((item) => !item.project && item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Quantity<input name="quantity" min="0.001" required step="0.001" type="number" /></label><label>Reference<input name="reference" /></label><label className="api-form-wide">Reason / notes<textarea name="notes" rows={2} /></label></>}
    </div><div className="api-form-actions"><button className="button-secondary" onClick={() => setShowForm(false)} type="button">Cancel</button><button className="button-primary" disabled={saving} type="submit">{saving ? 'Saving…' : 'Save record'}</button></div></form>}
    <section className="panel projects-directory"><div className="panel-heading"><div><span className="eyebrow">LIVE STOCK DATA</span><h2>{tab[0].toUpperCase() + tab.slice(1)}</h2></div><span className="record-count">{rows.length} records</span></div>{loading ? <p className="api-loading">Loading inventory…</p> : rows.length ? <div className="table-scroll"><table className="project-table expanded"><thead>{tab === 'materials' ? <tr><th>Material</th><th>Category</th><th>Unit</th><th>Unit cost</th><th>Reorder at</th><th>Status</th></tr> : tab === 'locations' ? <tr><th>Location</th><th>Code</th><th>Type</th><th>Project</th><th>Status</th></tr> : tab === 'balances' ? <tr><th>Material</th><th>Location</th><th>Quantity on hand</th><th>Unit</th><th>Updated</th></tr> : <tr><th>Material</th><th>Movement</th><th>From</th><th>To</th><th>Quantity</th><th>Reference</th><th>Recorded</th></tr>}</thead><tbody>
      {tab === 'materials' && materials.map((item) => <tr key={item.id}><td>{item.code ? `${item.code} · ` : ''}{item.name}</td><td>{item.category || '—'}</td><td>{item.unit_of_measure}</td><td>GHS {Number(item.unit_cost).toLocaleString('en-GH', { minimumFractionDigits: 2 })}</td><td>{item.reorder_threshold}</td><td>{item.status}</td></tr>)}
      {tab === 'locations' && locations.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.code || '—'}</td><td>{item.location_type}</td><td>{projects.find((project) => project.id === item.project)?.name ?? (item.project ? 'Project' : 'Organization')}</td><td>{item.is_active ? 'Active' : 'Inactive'}</td></tr>)}
      {tab === 'balances' && balances.map((item) => <tr key={item.id}><td>{item.material_code ? `${item.material_code} · ` : ''}{item.material_name}</td><td>{item.location_name}</td><td>{item.quantity_on_hand}</td><td>{item.unit_of_measure}</td><td>{new Date(item.updated_at).toLocaleString()}</td></tr>)}
      {tab === 'movements' && movements.map((item) => <tr key={item.id}><td>{materialLabel(item.material)}</td><td>{item.movement_type.replaceAll('_', ' ')}</td><td>{locationLabel(item.from_location)}</td><td>{locationLabel(item.to_location)}</td><td>{item.quantity}</td><td>{item.reference || item.notes || '—'}</td><td>{new Date(item.created_at).toLocaleDateString()}</td></tr>)}
    </tbody></table></div> : <EmptyState description="Catalogue and stock records are loaded from the inventory API." icon="inventory" title="No inventory records" />}</section>
  </div>
}
