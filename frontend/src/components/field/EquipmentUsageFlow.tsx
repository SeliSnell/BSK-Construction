import { useState, type FormEvent } from 'react'
import { apiRequest, ApiError } from '../../api'

type EquipmentUsageFlowProps = {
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

export function EquipmentUsageFlow({
  projectId,
  projectName,
  reportId = null,
  onComplete,
  onCancel,
}: EquipmentUsageFlowProps) {
  const [equipmentName, setEquipmentName] = useState('')
  const [equipmentId, setEquipmentId] = useState('')
  const [hoursUsed, setHoursUsed] = useState('4')
  const [needsMaintenance, setNeedsMaintenance] = useState(false)
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!equipmentName.trim()) return
    setSaving(true)
    setError('')
    try {
      const combinedNotes = needsMaintenance
        ? `[Maintenance required] ${notes}`.trim()
        : notes.trim()
      await apiRequest('/api/site/equipment-usage/', {
        method: 'POST',
        body: JSON.stringify({
          project: projectId,
          report: reportId,
          equipment_name: equipmentName.trim(),
          equipment_identifier: equipmentId.trim(),
          usage_date: todayStr(),
          hours_used: hoursUsed,
          notes: combinedNotes,
        }),
      })
      onComplete(`Equipment usage recorded for ${equipmentName.trim()}.`)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not record equipment usage.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="bsk-guided-form" onSubmit={handleSubmit}>
      <div className="bsk-guided-steps">
        <div>
          <span className="bsk-home-eyebrow">FIELD EQUIPMENT · {projectName}</span>
          <h2 style={{ margin: '4px 0 2px', fontSize: '18px' }}>Record equipment usage</h2>
        </div>
        <button className="button-secondary" onClick={onCancel} type="button">Close</button>
      </div>

      {error && <div className="api-alert" role="alert">{error}</div>}

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-eq-name">Equipment name</label>
        <input
          className="form-control"
          id="bsk-eq-name"
          onChange={(e) => setEquipmentName(e.target.value)}
          placeholder="e.g. Concrete Mixer, Excavator"
          required
          style={{ minHeight: '44px' }}
          type="text"
          value={equipmentName}
        />
      </div>

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-eq-id">Equipment ID / Plate (optional)</label>
        <input
          className="form-control"
          id="bsk-eq-id"
          onChange={(e) => setEquipmentId(e.target.value)}
          placeholder="e.g. EQ-04"
          style={{ minHeight: '44px' }}
          type="text"
          value={equipmentId}
        />
      </div>

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-eq-hours">Hours used</label>
        <input
          className="form-control"
          id="bsk-eq-hours"
          min="0.5"
          onChange={(e) => setHoursUsed(e.target.value)}
          required
          step="0.5"
          style={{ minHeight: '44px' }}
          type="number"
          value={hoursUsed}
        />
      </div>

      <div className="form-field">
        <span className="field-label">Condition / Maintenance</span>
        <div className="bsk-chip-group">
          <button
            className={`bsk-choice-chip${!needsMaintenance ? ' is-selected' : ''}`}
            onClick={() => setNeedsMaintenance(false)}
            type="button"
          >
            Operating normally
          </button>
          <button
            className={`bsk-choice-chip${needsMaintenance ? ' is-selected' : ''}`}
            onClick={() => setNeedsMaintenance(true)}
            type="button"
          >
            Needs maintenance
          </button>
        </div>
      </div>

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-eq-notes">Operator / notes (optional)</label>
        <input
          className="form-control"
          id="bsk-eq-notes"
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Operator name or issue details"
          style={{ minHeight: '44px' }}
          type="text"
          value={notes}
        />
      </div>

      <div className="bsk-guided-actions">
        <button className="button-secondary" onClick={onCancel} type="button">Cancel</button>
        <button className="button-primary" disabled={saving} type="submit">
          {saving ? 'Saving…' : 'Save equipment usage'}
        </button>
      </div>
    </form>
  )
}
