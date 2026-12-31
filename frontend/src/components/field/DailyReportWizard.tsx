import { useEffect, useState } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../../api'
import { GuidedForm, type GuidedStep } from '../ui/GuidedForm'
import { StatusBadge } from '../ui/StatusBadge'

type SiteOption = { id: string; name: string; code: string }
type TaskOption = { id: string; code?: string; name: string }

type DailyReportWizardProps = {
  projectId: string
  projectName: string
  onComplete: (message: string) => void
  onCancel: () => void
}

const STEPS: GuidedStep[] = [
  { id: 'site', label: 'Site & Weather' },
  { id: 'work', label: 'Work Done' },
  { id: 'evidence', label: 'Photos & Notes' },
  { id: 'review', label: 'Review & Submit' },
]

function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function DailyReportWizard({
  projectId,
  projectName,
  onComplete,
  onCancel,
}: DailyReportWizardProps) {
  const [stepIndex, setStepIndex] = useState(0)
  const [sites, setSites] = useState<SiteOption[]>([])
  const [tasks, setTasks] = useState<TaskOption[]>([])
  const [siteId, setSiteId] = useState('')
  const [reportDate, setReportDate] = useState(todayStr)
  const [weather, setWeather] = useState('Clear / Sunny')
  const [selectedTaskId, setSelectedTaskId] = useState('')
  const [workSummary, setWorkSummary] = useState('')
  const [workInProgress, setWorkInProgress] = useState('')
  const [challenges, setChallenges] = useState('')
  const [photoFile, setPhotoFile] = useState<File | null>(null)
  const [photoCaption, setPhotoCaption] = useState('')
  const [submitNow, setSubmitNow] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!projectId) return
    const controller = new AbortController()
    Promise.all([
      apiList<SiteOption>(`/api/projects/sites/?project=${encodeURIComponent(projectId)}&page_size=50`, controller.signal).catch(() => []),
      apiList<TaskOption>(`/api/projects/tasks/?project=${encodeURIComponent(projectId)}&page_size=50`, controller.signal).catch(() => []),
    ]).then(([siteRes, taskRes]) => {
      const siteList = unwrapList(siteRes)
      setSites(siteList)
      if (siteList.length > 0) setSiteId((cur) => cur || siteList[0].id)
      setTasks(unwrapList(taskRes))
    })
    return () => controller.abort()
  }, [projectId])

  function handleNext() {
    if (stepIndex === 1 && !workSummary.trim()) {
      setError('Please summarize the work completed today before continuing.')
      return
    }
    setError('')
    setStepIndex((idx) => Math.min(STEPS.length - 1, idx + 1))
  }

  async function handleSubmit() {
    if (!workSummary.trim()) {
      setError('Work summary is required.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const created = await apiRequest<{ id: string }>('/api/site/reports/', {
        method: 'POST',
        body: JSON.stringify({
          project: projectId,
          site: siteId || null,
          report_type: 'daily',
          report_date: reportDate,
          weather: weather.trim(),
          work_summary: workSummary.trim(),
          work_in_progress: workInProgress.trim(),
          challenges: challenges.trim(),
        }),
      })

      if (selectedTaskId) {
        await apiRequest('/api/site/activities/', {
          method: 'POST',
          body: JSON.stringify({
            report: created.id,
            task: selectedTaskId,
            description: workSummary.trim(),
            work_completed: workSummary.trim(),
            work_in_progress: workInProgress.trim(),
            sequence: 1,
          }),
        }).catch(() => { /* Activity link is optional if task constraints apply */ })
      }

      if (photoFile) {
        const body = new FormData()
        body.set('report', created.id)
        body.set('kind', 'photo')
        body.set('file', photoFile)
        body.set('description', photoCaption.trim() || `Site photo ${reportDate}`)
        await apiRequest('/api/site/attachments/', { method: 'POST', body }).catch(() => { /* Keep report saved even if attachment fails */ })
      }

      if (submitNow) {
        await apiRequest(`/api/site/reports/${created.id}/submit/`, {
          method: 'POST',
          body: JSON.stringify({}),
        })
        onComplete(`Daily site report for ${reportDate} submitted for review.`)
      } else {
        onComplete(`Daily site report for ${reportDate} saved as draft.`)
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not save daily site report.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <GuidedForm
      busy={busy}
      currentStepIndex={stepIndex}
      error={error}
      onBack={() => { setError(''); setStepIndex((idx) => Math.max(0, idx - 1)) }}
      onCancel={onCancel}
      onNext={handleNext}
      onStepChange={(idx) => { setError(''); setStepIndex(idx) }}
      onSubmit={() => { void handleSubmit() }}
      steps={STEPS}
      submitLabel={submitNow ? 'Submit daily report' : 'Save draft'}
      subtitle={projectName}
      title="Daily site report"
    >
      {stepIndex === 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {sites.length > 0 && (
            <div className="form-field">
              <label className="field-label" htmlFor="bsk-wiz-site">Site location</label>
              <select
                className="form-control"
                id="bsk-wiz-site"
                onChange={(e) => setSiteId(e.target.value)}
                style={{ minHeight: '44px' }}
                value={siteId}
              >
                {sites.map((site) => (
                  <option key={site.id} value={site.id}>{site.code} · {site.name}</option>
                ))}
              </select>
            </div>
          )}

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-wiz-date">Report date</label>
            <input
              className="form-control"
              id="bsk-wiz-date"
              onChange={(e) => setReportDate(e.target.value)}
              style={{ minHeight: '44px' }}
              type="date"
              value={reportDate}
            />
          </div>

          <div className="form-field">
            <span className="field-label">Weather conditions</span>
            <div className="bsk-chip-group">
              {['Clear / Sunny', 'Cloudy', 'Light Rain', 'Heavy Rain'].map((option) => (
                <button
                  className={`bsk-choice-chip${weather === option ? ' is-selected' : ''}`}
                  key={option}
                  onClick={() => setWeather(option)}
                  type="button"
                >
                  {option}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {stepIndex === 1 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {tasks.length > 0 && (
            <div className="form-field">
              <label className="field-label" htmlFor="bsk-wiz-task">Primary scheduled activity (optional)</label>
              <select
                className="form-control"
                id="bsk-wiz-task"
                onChange={(e) => setSelectedTaskId(e.target.value)}
                style={{ minHeight: '44px' }}
                value={selectedTaskId}
              >
                <option value="">General site work</option>
                {tasks.map((task) => (
                  <option key={task.id} value={task.id}>{task.code ? `${task.code} · ` : ''}{task.name}</option>
                ))}
              </select>
            </div>
          )}

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-wiz-summary">What work was completed today?</label>
            <textarea
              className="form-control"
              id="bsk-wiz-summary"
              onChange={(e) => setWorkSummary(e.target.value)}
              placeholder="e.g. Completed foundation trenching on Section A and poured blinding concrete."
              required
              rows={3}
              value={workSummary}
            />
          </div>

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-wiz-wip">Work still in progress (optional)</label>
            <textarea
              className="form-control"
              id="bsk-wiz-wip"
              onChange={(e) => setWorkInProgress(e.target.value)}
              placeholder="e.g. Steel reinforcement fixing for column bases"
              rows={2}
              value={workInProgress}
            />
          </div>
        </div>
      )}

      {stepIndex === 2 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div className="form-field">
            <label className="field-label" htmlFor="bsk-wiz-photo">Add site photo (optional)</label>
            <input
              accept="image/*"
              capture="environment"
              className="form-control"
              id="bsk-wiz-photo"
              onChange={(e) => setPhotoFile(e.target.files?.[0] ?? null)}
              style={{ minHeight: '44px', padding: '8px' }}
              type="file"
            />
          </div>

          {photoFile && (
            <div className="form-field">
              <label className="field-label" htmlFor="bsk-wiz-caption">Photo caption</label>
              <input
                className="form-control"
                id="bsk-wiz-caption"
                onChange={(e) => setPhotoCaption(e.target.value)}
                placeholder="Describe what the photo shows"
                style={{ minHeight: '44px' }}
                type="text"
                value={photoCaption}
              />
            </div>
          )}

          <div className="form-field">
            <label className="field-label" htmlFor="bsk-wiz-challenges">Challenges or delays (optional)</label>
            <textarea
              className="form-control"
              id="bsk-wiz-challenges"
              onChange={(e) => setChallenges(e.target.value)}
              placeholder="Describe anything management or engineering should know…"
              rows={3}
              value={challenges}
            />
          </div>
        </div>
      )}

      {stepIndex === 3 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div className="bsk-work-card">
            <div className="bsk-work-card-top">
              <h3 className="bsk-work-card-title">{projectName} · {reportDate}</h3>
              <StatusBadge label={weather} tone="info" />
            </div>
            <p className="bsk-work-card-sub"><strong>Completed:</strong> {workSummary || '—'}</p>
            {workInProgress && <p className="bsk-work-card-sub"><strong>In progress:</strong> {workInProgress}</p>}
            {challenges && <p className="bsk-work-card-sub"><strong>Challenges:</strong> {challenges}</p>}
            {photoFile && <p className="bsk-work-card-sub"><strong>Photo attached:</strong> {photoFile.name}</p>}
          </div>

          <div className="bsk-chip-group">
            <button
              className={`bsk-choice-chip${submitNow ? ' is-selected' : ''}`}
              onClick={() => setSubmitNow(true)}
              type="button"
            >
              Submit for review now
            </button>
            <button
              className={`bsk-choice-chip${!submitNow ? ' is-selected' : ''}`}
              onClick={() => setSubmitNow(false)}
              type="button"
            >
              Save as draft
            </button>
          </div>
        </div>
      )}
    </GuidedForm>
  )
}
