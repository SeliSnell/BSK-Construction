import { useEffect, useMemo, useState } from 'react'
import { apiList, apiRequest, unwrapList } from '../api'
import { EmptyState } from './Feedback'
import { Icon } from './Icon'

type Project = {
  id: string
  code: string
  name: string
  status: string
  priority: string
  planned_completion_date: string | null
  updated_at: string
}
type Schedule = {
  tasks: { id: string; progress_percent: number; status: string }[]
  milestones: { id: string; name: string; target_date: string; achieved_date: string | null; status: string }[]
}
type SiteReport = { id: string; project: string; report_type: string; report_date: string; status: string; updated_at: string }
type DashboardProps = {
  projects: Project[]
  loading: boolean
  error: string
  searchTerm: string
  canPlan: boolean
  canViewSiteReports: boolean
  onNavigate: (page: string) => void
}

function localDay(value: Date) {
  return new Date(value.getFullYear(), value.getMonth(), value.getDate())
}

function formatDate(value: string | null | undefined) {
  if (!value) return 'Not set'
  const date = new Date(`${value.slice(0, 10)}T00:00:00`)
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

function reportLabel(report: SiteReport) {
  if (report.status === 'submitted') return `${report.report_type.replaceAll('_', ' ')} report submitted`
  if (report.status === 'approved') return `${report.report_type.replaceAll('_', ' ')} report approved`
  if (report.status === 'returned') return `${report.report_type.replaceAll('_', ' ')} report returned`
  return `${report.report_type.replaceAll('_', ' ')} report draft updated`
}

export function OverviewDashboard({ projects, loading, error, searchTerm, canPlan, canViewSiteReports, onNavigate }: DashboardProps) {
  const [scheduleResult, setScheduleResult] = useState<{ scope: string; data: Record<string, Schedule> }>({ scope: '', data: {} })
  const [reportResult, setReportResult] = useState<{ scope: string; data: SiteReport[] }>({ scope: '', data: [] })
  const [currentDate] = useState(() => new Date())
  const projectIds = projects.map((project) => project.id).join(',')
  const scheduleLoaded = !canPlan || !projects.length || scheduleResult.scope === projectIds
  const schedules = canPlan && scheduleResult.scope === projectIds ? scheduleResult.data : {}
  const reports = canViewSiteReports && reportResult.scope === projectIds ? reportResult.data : []

  useEffect(() => {
    const controller = new AbortController()
    if (canPlan && projects.length) {
      Promise.allSettled(projects.map(async (project) => [project.id, await apiRequest<Schedule>(`/api/projects/${project.id}/schedule/`, { signal: controller.signal })] as const))
        .then((results) => {
          if (controller.signal.aborted) return
          const data: Record<string, Schedule> = {}
          results.forEach((result) => { if (result.status === 'fulfilled') data[result.value[0]] = result.value[1] })
          setScheduleResult({ scope: projectIds, data })
        })
    }
    if (canViewSiteReports && projects.length) {
      apiList<SiteReport>('/api/site/reports/?page_size=100', controller.signal)
        .then((result) => {
          const allowed = new Set(projectIds.split(',').filter(Boolean))
          setReportResult({ scope: projectIds, data: unwrapList(result).filter((report) => allowed.has(report.project)) })
        })
        .catch((cause: unknown) => { if (!(cause instanceof DOMException && cause.name === 'AbortError')) setReportResult({ scope: projectIds, data: [] }) })
    }
    return () => controller.abort()
  }, [projectIds, canPlan, canViewSiteReports, projects])

  const filteredProjects = useMemo(() => {
    const query = searchTerm.trim().toLowerCase()
    return query ? projects.filter((project) => `${project.name} ${project.code} ${project.status}`.toLowerCase().includes(query)) : projects
  }, [projects, searchTerm])
  const allTasks = Object.values(schedules).flatMap((schedule) => schedule.tasks)
  const averageProgress = allTasks.length ? Math.round(allTasks.reduce((sum, task) => sum + task.progress_percent, 0) / allTasks.length) : null
  const activeProjects = projects.filter((project) => ['in_progress', 'at_risk'].includes(project.status)).length
  const atRisk = projects.filter((project) => project.status === 'at_risk').length
  const today = localDay(currentDate)
  const endDate = new Date(today); endDate.setDate(endDate.getDate() + 30)
  const upcomingMilestones = Object.entries(schedules).flatMap(([projectId, schedule]) => schedule.milestones
    .filter((milestone) => !milestone.achieved_date && !['achieved', 'cancelled'].includes(milestone.status))
    .filter((milestone) => { const date = new Date(`${milestone.target_date}T00:00:00`); return date >= today && date <= endDate })
    .map((milestone) => ({ ...milestone, project: projects.find((item) => item.id === projectId) })))
    .sort((a, b) => a.target_date.localeCompare(b.target_date))
  const upcomingCount = upcomingMilestones.length
  const statusGroups = [
    { label: 'Planning', status: ['planning'], tone: 'amber' },
    { label: 'In progress', status: ['in_progress', 'at_risk'], tone: 'blue' },
    { label: 'Completed', status: ['completed'], tone: 'green' },
  ].map((group) => ({ ...group, count: projects.filter((project) => group.status.includes(project.status)).length }))
  const updates = canViewSiteReports
    ? reports.slice().sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 3).map((report) => ({
      id: report.id,
      title: reportLabel(report),
      detail: `${projects.find((item) => item.id === report.project)?.code ?? 'Project'} / ${formatDate(report.report_date)}`,
      tone: report.status === 'approved' ? 'green' as const : report.status === 'returned' ? 'amber' as const : 'blue' as const,
      icon: report.status === 'approved' ? 'check' as const : report.status === 'returned' ? 'alert' as const : 'site' as const,
    }))
    : projects.slice().sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 3).map((project) => ({
      id: project.id,
      title: 'Project record updated',
      detail: `${project.code} / ${formatDate(project.updated_at)}`,
      tone: project.status === 'at_risk' ? 'amber' as const : 'blue' as const,
      icon: project.status === 'at_risk' ? 'alert' as const : 'projects' as const,
    }))
  const chartProjects = projects.map((project) => ({ project, progress: Object.values(schedules[project.id]?.tasks ?? []).length ? Math.round(schedules[project.id].tasks.reduce((sum, task) => sum + task.progress_percent, 0) / schedules[project.id].tasks.length) : 0 })).slice(0, 12)
  const averageLabel = canPlan ? scheduleLoaded ? averageProgress === null ? '—' : `${averageProgress}%` : '…' : '—'
  const milestoneLabel = canPlan ? scheduleLoaded ? String(upcomingCount).padStart(2, '0') : '…' : '—'
  const todayLabel = currentDate.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })

  return <div className="dashboard-page">
    <div className="page-heading"><div><span className="eyebrow">PORTFOLIO OVERVIEW</span><h1>Construction operations</h1><p>Monitor project delivery, upcoming milestones, and site activity.</p></div><div className="heading-date"><Icon name="calendar" size={17} /><span>{todayLabel}</span></div></div>
    {error && <div className="api-alert" role="alert">{error}</div>}
    <section aria-label="Portfolio summary" className="metric-grid">
      <MetricCard change={`${projects.length} projects in your scope`} icon="projects" label="Active projects" tone="amber" value={loading ? '…' : String(activeProjects).padStart(2, '0')} />
      <MetricCard change={canPlan ? `${allTasks.length} planned tasks` : 'Planning access required'} icon="trend" label="Average progress" tone="green" value={averageLabel} />
      <MetricCard change={atRisk ? 'Review recommended' : 'No current risk flags'} icon="alert" label="Projects at risk" tone="red" value={loading ? '…' : String(atRisk).padStart(2, '0')} />
      <MetricCard change="Next 30 days" icon="calendar" label="Upcoming milestones" tone="blue" value={milestoneLabel} />
    </section>
    <div className="dashboard-grid">
      <section className="panel projects-panel"><div className="panel-heading"><div><span className="eyebrow">PORTFOLIO</span><h2>Project overview</h2></div><button className="text-button" onClick={() => onNavigate('Projects')} type="button">View projects <Icon name="arrow-up-right" size={15} /></button></div>
        {loading ? <p className="api-loading">Loading project records…</p> : filteredProjects.length ? <div className="table-scroll"><table className="project-table"><thead><tr><th scope="col">Project</th><th scope="col">Status</th><th scope="col">Progress</th><th scope="col">Target</th></tr></thead><tbody>{filteredProjects.slice(0, 6).map((project) => {
          const tasks = schedules[project.id]?.tasks ?? []
          const progress = tasks.length ? Math.round(tasks.reduce((sum, task) => sum + task.progress_percent, 0) / tasks.length) : null
          return <tr key={project.id}><td><div className="project-name">{project.name}</div><div className="project-meta">{project.code} <span>/</span> {project.priority}</div></td><td><span className={`status-badge ${project.status.replaceAll('_', '-')}`}><span />{project.status.replaceAll('_', ' ')}</span></td><td><div className="table-progress"><div className="progress-track"><span style={{ width: `${progress ?? 0}%` }} /></div><span>{canPlan ? scheduleLoaded ? progress === null ? '—' : `${progress}%` : '…' : '—'}</span></div></td><td className="target-cell">{formatDate(project.planned_completion_date)}</td></tr>
        })}</tbody></table></div> : <EmptyState description="No project records match this search in your organization." icon="projects" title="No projects found" />}
      </section>
      <section className="panel progress-panel"><div className="panel-heading"><div><span className="eyebrow">DELIVERY</span><h2>Progress snapshot</h2></div><span className="demo-mini-tag">LIVE DATA</span></div>
        <div className="progress-summary"><div className="progress-ring" style={{ background: `conic-gradient(var(--accent) 0 ${averageProgress ?? 0}%, #2c3740 ${averageProgress ?? 0}% 100%)` }}><span>{averageProgress ?? '—'}<small>{averageProgress === null ? '' : '%'}</small></span></div><div><strong>{canPlan ? 'Average task completion' : 'Planning access required'}</strong><span>{canPlan ? `${allTasks.length} tasks across ${Object.keys(schedules).length} projects` : 'Your role does not include planning data'}</span></div></div>
        <div className="progress-legend">{statusGroups.map((group) => <div key={group.label}><span className={`legend-dot ${group.tone}`} />{group.label}<strong>{projects.length ? `${Math.round(group.count / projects.length * 100)}%` : '0%'}</strong></div>)}</div>
        <div aria-label="Live task progress by project" className="mini-chart">{chartProjects.length ? chartProjects.map(({ project, progress }) => <span key={project.id} title={`${project.name}: ${canPlan && scheduleLoaded ? `${progress}%` : 'No planning data'}`} style={{ height: `${canPlan && scheduleLoaded ? Math.max(progress, 4) : 8}%` }} />) : <span className="chart-empty" />}</div><div className="chart-caption"><span>Projects in scope</span><span>Task completion</span></div>
      </section>
      <section className="panel milestones-panel"><div className="panel-heading"><div><span className="eyebrow">SCHEDULE</span><h2>Upcoming milestones</h2></div><button aria-label="Open planning and schedule" className="panel-icon-button" onClick={() => onNavigate('Planning & Schedule')} type="button"><Icon name="arrow-up-right" size={16} /></button></div>
        {canPlan && upcomingMilestones.length ? <ul className="milestone-list">{upcomingMilestones.slice(0, 3).map((milestone) => { const date = new Date(`${milestone.target_date}T00:00:00`); return <Milestone key={milestone.id} day={String(date.getDate()).padStart(2, '0')} month={date.toLocaleDateString(undefined, { month: 'short' }).toUpperCase()} title={milestone.name} project={`${milestone.project?.code ?? 'Project'} / ${milestone.project?.name ?? ''}`} /> })}</ul> : <p className="api-empty">{canPlan ? scheduleLoaded ? 'No upcoming milestones in the next 30 days.' : 'Loading schedule…' : 'Planning access is required to view milestones.'}</p>}
      </section>
      <section className="panel activity-panel"><div className="panel-heading"><div><span className="eyebrow">RECENT UPDATES</span><h2>{canViewSiteReports ? 'Site activity' : 'Project activity'}</h2></div><span className="demo-mini-tag">LIVE DATA</span></div>
        {updates.length ? <ul className="activity-list">{updates.map((update) => <Activity key={update.id} icon={update.icon} title={update.title} detail={update.detail} tone={update.tone} />)}</ul> : <p className="api-empty">No recent updates in your project scope.</p>}
      </section>
    </div>
  </div>
}

function MetricCard({ change, icon, label, tone, value }: { change: string; icon: 'projects' | 'trend' | 'alert' | 'calendar'; label: string; tone: 'amber' | 'green' | 'red' | 'blue'; value: string }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}><Icon name={icon} size={19} /></div><span className="metric-label">{label}</span><strong className="metric-value">{value}</strong><span className={`metric-change ${tone}`}>{change}</span></article>
}

function Milestone({ day, month, title, project }: { day: string; month: string; title: string; project: string }) {
  return <li className="milestone-item"><div className="milestone-date"><strong>{day}</strong><span>{month}</span></div><div className="milestone-copy"><strong>{title}</strong><span>{project}</span></div><Icon className="milestone-arrow" name="chevron-right" size={16} /></li>
}

function Activity({ icon, title, detail, tone }: { icon: 'check' | 'alert' | 'site' | 'projects'; title: string; detail: string; tone: 'green' | 'amber' | 'blue' }) {
  return <li className="activity-item"><span className={`activity-icon ${tone}`}><Icon name={icon} size={16} /></span><span className="activity-copy"><strong>{title}</strong><span>{detail}</span></span><Icon className="activity-clock" name="clock" size={14} /></li>
}
