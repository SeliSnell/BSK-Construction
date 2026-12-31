import { useCallback, useEffect, useState } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../../api'
import { EmptyState, LoadingState } from '../Feedback'
import { StatusBadge } from '../ui/StatusBadge'

type Deployment = {
  id: string
  project: string
  assignee_display: string
  role_title: string
  shift: string
  deployment_date: string
}

type Attendance = {
  id: string
  deployment: string
  attendance_date: string
  status: string
}

type WorkdayAttendanceFlowProps = {
  projectId: string
  projectName: string
  onComplete: (message: string) => void
  onCancel: () => void
}

function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function WorkdayAttendanceFlow({
  projectId,
  projectName,
  onComplete,
  onCancel,
}: WorkdayAttendanceFlowProps) {
  const [deployments, setDeployments] = useState<Deployment[]>([])
  const [attendance, setAttendance] = useState<Attendance[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')
  const today = todayStr()

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    try {
      const [depRes, attRes] = await Promise.all([
        apiList<Deployment>('/api/workforce/deployments/?page_size=100', signal),
        apiList<Attendance>('/api/workforce/attendance/?page_size=100', signal),
      ])
      setDeployments(unwrapList(depRes).filter((d) => !projectId || d.project === projectId))
      setAttendance(unwrapList(attRes).filter((a) => a.attendance_date === today))
      setError('')
    } catch {
      if (!signal?.aborted) setError('Could not load workforce deployments.')
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [projectId, today])

  useEffect(() => {
    const controller = new AbortController()
    void loadData(controller.signal)
    return () => controller.abort()
  }, [loadData])

  async function markAttendance(deployment: Deployment, status: 'present' | 'late' | 'absent') {
    setBusyId(deployment.id)
    setError('')
    try {
      await apiRequest('/api/workforce/attendance/', {
        method: 'POST',
        body: JSON.stringify({
          deployment: deployment.id,
          attendance_date: today,
          status,
          check_in: status === 'absent' ? null : '07:00',
          check_out: status === 'absent' ? null : '16:00',
          hours_worked: status === 'absent' ? '0' : '9',
          notes: '',
        }),
      })
      await loadData()
      onComplete(`Marked ${deployment.assignee_display} as ${status} for ${today}.`)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Could not record attendance.')
    } finally {
      setBusyId('')
    }
  }

  const checkedInCount = deployments.filter((dep) =>
    attendance.some((a) => a.deployment === dep.id && (a.status === 'present' || a.status === 'late')),
  ).length

  return (
    <section className="bsk-guided-form">
      <div className="bsk-guided-steps">
        <div>
          <span className="bsk-home-eyebrow">START WORKDAY · {projectName}</span>
          <h2 style={{ margin: '4px 0 2px', fontSize: '18px' }}>Crew check-in ({checkedInCount}/{deployments.length})</h2>
        </div>
        <button className="button-secondary" onClick={onCancel} type="button">Close</button>
      </div>

      {error && <div className="api-alert" role="alert">{error}</div>}

      {loading ? (
        <LoadingState label="Loading today's crew" />
      ) : deployments.length === 0 ? (
        <EmptyState
          icon="workforce"
          title="No active crew deployments"
          description="Deploy workers to this project in Workforce before recording daily check-ins."
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {deployments.map((dep) => {
            const todayRecord = attendance.find((a) => a.deployment === dep.id)
            return (
              <article className="bsk-work-card" key={dep.id}>
                <div className="bsk-work-card-top">
                  <div>
                    <h3 className="bsk-work-card-title">{dep.assignee_display}</h3>
                    <p className="bsk-work-card-sub">{dep.role_title || 'Site crew'} · {dep.shift} shift</p>
                  </div>
                  <StatusBadge
                    label={todayRecord ? todayRecord.status : 'Not checked in'}
                    tone={
                      todayRecord?.status === 'present'
                        ? 'success'
                        : todayRecord?.status === 'late'
                          ? 'warning'
                          : todayRecord?.status === 'absent'
                            ? 'danger'
                            : 'neutral'
                    }
                  />
                </div>
                {!todayRecord && (
                  <div className="bsk-chip-group">
                    <button
                      className="bsk-choice-chip is-selected"
                      disabled={busyId === dep.id}
                      onClick={() => { void markAttendance(dep, 'present') }}
                      type="button"
                    >
                      Present
                    </button>
                    <button
                      className="bsk-choice-chip"
                      disabled={busyId === dep.id}
                      onClick={() => { void markAttendance(dep, 'late') }}
                      type="button"
                    >
                      Late
                    </button>
                    <button
                      className="bsk-choice-chip"
                      disabled={busyId === dep.id}
                      onClick={() => { void markAttendance(dep, 'absent') }}
                      type="button"
                    >
                      Absent
                    </button>
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
