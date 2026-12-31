import { useState, type FormEvent } from 'react'
import { apiRequest, ApiError } from '../../api'

type ReportOption = { id: string; report_date: string; report_type: string; status: string }

type IssueReportFlowProps = {
  projectName: string
  reports: ReportOption[]
  defaultReportId?: string
  onComplete: (message: string) => void
  onCancel: () => void
}

const CATEGORIES = [
  { value: 'issue', label: 'Site issue / Obstruction' },
  { value: 'safety', label: 'Safety concern' },
  { value: 'quality', label: 'Quality problem' },
] as const

const SEVERITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
] as const

export function IssueReportFlow({
  projectName,
  reports,
  defaultReportId,
  onComplete,
  onCancel,
}: IssueReportFlowProps) {
  const [reportId, setReportId] = useState(defaultReportId ?? reports[0]?.id ?? '')
  const [category, setCategory] = useState<'issue' | 'safety' | 'quality'>('issue')
  const [severity, setSeverity] = useState<'low' | 'medium' | 'high' | 'critical'>('medium')
  const [title, setTitle] = useState('')
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!reportId) {
      setError('Create or select a site report first so the observation can be linked.')
      return
    }
    setSaving(true)
    setError('')
    try {
      await apiRequest('/api/site/observations/', {
        method: 'POST',
        body: JSON.stringify({
          report: reportId,
          category,
          severity,
          title: title.trim(),
          description: description.trim(),
          location: location.trim(),
          due_date: null,
        }),
      })
      onComplete(`Reported ${category} observation: ${title.trim()}.`)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not submit site issue.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="bsk-guided-form" onSubmit={handleSubmit}>
      <div className="bsk-guided-steps">
        <div>
          <span className="bsk-home-eyebrow">REPORT PROBLEM · {projectName}</span>
          <h2 style={{ margin: '4px 0 2px', fontSize: '18px' }}>Report a site issue</h2>
        </div>
        <button className="button-secondary" onClick={onCancel} type="button">Close</button>
      </div>

      {error && <div className="api-alert" role="alert">{error}</div>}

      <div className="form-field">
        <span className="field-label">What happened?</span>
        <div className="bsk-chip-group">
          {CATEGORIES.map((item) => (
            <button
              className={`bsk-choice-chip${category === item.value ? ' is-selected' : ''}`}
              key={item.value}
              onClick={() => setCategory(item.value)}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <div className="form-field">
        <span className="field-label">Urgency</span>
        <div className="bsk-chip-group">
          {SEVERITIES.map((item) => (
            <button
              className={`bsk-choice-chip${severity === item.value ? ' is-selected' : ''}`}
              key={item.value}
              onClick={() => setSeverity(item.value)}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {reports.length > 0 && (
        <div className="form-field">
          <label className="field-label" htmlFor="bsk-obs-report">Site report</label>
          <select
            className="form-control"
            id="bsk-obs-report"
            onChange={(e) => setReportId(e.target.value)}
            style={{ minHeight: '44px' }}
            value={reportId}
          >
            {reports.map((rep) => (
              <option key={rep.id} value={rep.id}>
                {rep.report_date} · {rep.report_type} ({rep.status})
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-obs-title">Short summary</label>
        <input
          className="form-control"
          id="bsk-obs-title"
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Cement delivery delayed / Mixer belt worn"
          required
          style={{ minHeight: '44px' }}
          type="text"
          value={title}
        />
      </div>

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-obs-loc">Site area / section (optional)</label>
        <input
          className="form-control"
          id="bsk-obs-loc"
          onChange={(e) => setLocation(e.target.value)}
          placeholder="e.g. Foundation section A"
          style={{ minHeight: '44px' }}
          type="text"
          value={location}
        />
      </div>

      <div className="form-field">
        <label className="field-label" htmlFor="bsk-obs-desc">Details</label>
        <textarea
          className="form-control"
          id="bsk-obs-desc"
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Describe what happened and any immediate impact…"
          required
          rows={3}
          value={description}
        />
      </div>

      <div className="bsk-guided-actions">
        <button className="button-secondary" onClick={onCancel} type="button">Cancel</button>
        <button className="button-primary" disabled={saving} type="submit">
          {saving ? 'Submitting…' : 'Submit issue'}
        </button>
      </div>
    </form>
  )
}
