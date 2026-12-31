import { useEffect, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../../api'
import { EmptyState, LoadingState } from '../Feedback'
import { StatusBadge } from '../ui/StatusBadge'

type Allocation = {
  id: string
  project: string
  material_name: string
  material_code: string
  unit_of_measure: string
  destination_location_name: string
  remaining_quantity: string
}

type MaterialUsageFlowProps = {
  projectId: string
  projectName: string
  reportId?: string | null
  onComplete: (message: string) => void
  onCancel: () => void
}

function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function MaterialUsageFlow({
  projectId,
  projectName,
  reportId = null,
  onComplete,
  onCancel,
}: MaterialUsageFlowProps) {
  const [allocations, setAllocations] = useState<Allocation[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedId, setSelectedId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!projectId) return
    const controller = new AbortController()
    setLoading(true)
    apiList<Allocation>(`/api/inventory/material-allocations/?project=${encodeURIComponent(projectId)}&page_size=100`, controller.signal)
      .then((res) => {
        const list = unwrapList(res)
        setAllocations(list)
        if (list.length > 0) setSelectedId((cur) => cur || list[0].id)
      })
      .catch(() => setError('Could not load site material allocations.'))
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [projectId])

  const selected = allocations.find((a) => a.id === selectedId)
  const remainingNum = selected ? Number.parseFloat(selected.remaining_quantity) : 0
  const qtyNum = Number.parseFloat(quantity)
  const exceedsStock = Boolean(selected && !Number.isNaN(qtyNum) && qtyNum > remainingNum)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!selectedId || !quantity) return
    setSaving(true)
    setError('')
    try {
      await apiRequest('/api/site/material-consumption/', {
        method: 'POST',
        body: JSON.stringify({
          project: projectId,
          allocation: selectedId,
          consumption_date: todayStr(),
          quantity,
          report: reportId,
          notes,
        }),
      })
      onComplete(`Recorded ${quantity} ${selected?.unit_of_measure ?? ''} of ${selected?.material_name ?? 'material'}.`)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not record material usage.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="bsk-guided-form" onSubmit={handleSubmit}>
      <div className="bsk-guided-steps">
        <div>
          <span className="bsk-home-eyebrow">FIELD MATERIALS · {projectName}</span>
          <h2 style={{ margin: '4px 0 2px', fontSize: '18px' }}>Record material usage</h2>
        </div>
        <button className="button-secondary" onClick={onCancel} type="button">Close</button>
      </div>

      {error && <div className="api-alert" role="alert">{error}</div>}

      {loading ? (
        <LoadingState label="Loading available materials" />
      ) : allocations.length === 0 ? (
        <EmptyState
          icon="inventory"
          title="No material allocations on this project"
          description="Request or allocate materials in Inventory before recording site consumption."
        />
      ) : (
        <>
          <div className="form-field">
            <span className="field-label">1. Select material</span>
            <div className="bsk-chip-group">
              {allocations.map((alloc) => (
                <button
                  className={`bsk-choice-chip${alloc.id === selectedId ? ' is-selected' : ''}`}
                  key={alloc.id}
                  onClick={() => setSelectedId(alloc.id)}
                  type="button"
                >
                  {alloc.material_name} ({alloc.remaining_quantity} {alloc.unit_of_measure})
                </button>
              ))}
            </div>
          </div>

          {selected && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <StatusBadge label={`Location: ${selected.destination_location_name || 'Site store'}`} tone="navy" />
              <StatusBadge label={`Available: ${selected.remaining_quantity} ${selected.unit_of_measure}`} tone="info" />
            </div>
          )}

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-mat-qty">
              2. Quantity used {selected ? `(${selected.unit_of_measure})` : ''}
            </label>
            <input
              className="form-control"
              id="bsk-mat-qty"
              min="0.01"
              onChange={(e) => setQuantity(e.target.value)}
              placeholder="e.g. 15"
              required
              step="any"
              style={{ minHeight: '44px' }}
              type="number"
              value={quantity}
            />
            {exceedsStock && (
              <span className="field-error" role="alert">
                Quantity exceeds remaining allocated stock ({selected?.remaining_quantity} {selected?.unit_of_measure}).
              </span>
            )}
          </div>

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-mat-notes">3. Activity / section note (optional)</label>
            <input
              className="form-control"
              id="bsk-mat-notes"
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Foundation section A concrete pour"
              style={{ minHeight: '44px' }}
              type="text"
              value={notes}
            />
          </div>

          <div className="bsk-guided-actions">
            <button className="button-secondary" onClick={onCancel} type="button">Cancel</button>
            <button className="button-primary" disabled={saving || exceedsStock} type="submit">
              {saving ? 'Saving…' : 'Save material usage'}
            </button>
          </div>
        </>
      )}
    </form>
  )
}
