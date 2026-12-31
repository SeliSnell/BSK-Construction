import { useEffect, useMemo, useState } from 'react'
import { apiRequest } from '../../api'
import { EmptyState, LoadingState } from '../Feedback'
import { getQuickActionsForPermissions } from '../shell/quickActions'
import { ActionCard } from '../ui/ActionCard'
import { ProgressIndicator } from '../ui/ProgressIndicator'
import { StatusBadge } from '../ui/StatusBadge'
import { WorkItemCard } from '../ui/WorkItemCard'
import { loadAggregatedWorkspaceData, type WorkItem } from './workAggregator'

type ProjectSummary = {
  id: string
  code: string
  name: string
  status: string
  priority: string
  approved_budget: string
  planned_completion_date: string | null
  updated_at: string
}

type ExecutiveSummary = {
  projects: { total: number; active: number; delayed: number; at_risk: number; completed: number }
  tasks: { total: number; completed: number; overdue: number; overall_progress_percent: number | null } | null
  pending_site_reports: number | null
  finance: { approved_budget: string; total_expenditure: string; pending_approvals: number; utilization_percent: number | null } | null
  issues: { open_issues: number; critical_issues: number } | null
  procurement: { pending_purchase_requests: number; active_purchase_orders: number } | null
}

type RolePersona = 'supervisor' | 'project_manager' | 'procurement' | 'finance' | 'executive' | 'contractor'

type RoleHomePageProps = {
  displayName: string
  roleCodes: string[]
  roleLabel: string
  organizationId: string
  projects: ProjectSummary[]
  activeProjectId: string
  projectsLoading: boolean
  projectsError: string
  searchTerm: string
  permissions: Set<string>
  onNavigate: (page: string) => void
}

function resolvePersona(roleCodes: string[], permissions: Set<string>): RolePersona {
  if (roleCodes.includes('site-engineer-supervisor')) return 'supervisor'
  if (roleCodes.includes('procurement-officer')) return 'procurement'
  if (roleCodes.includes('finance-officer')) return 'finance'
  if (roleCodes.includes('contractor-subcontractor')) return 'contractor'
  if (roleCodes.includes('project-manager')) return 'project_manager'
  if (roleCodes.includes('executive-management') || roleCodes.includes('super-administrator')) return 'executive'
  if (permissions.has('site-reports-submit')) return 'supervisor'
  if (permissions.has('goods-receive') || permissions.has('inventory-manage')) return 'procurement'
  if (permissions.has('finance-manage')) return 'finance'
  if (permissions.has('contractor-progress-submit')) return 'contractor'
  if (permissions.has('planning-manage')) return 'project_manager'
  return 'executive'
}

function greetingPrefix() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

function personaSubtitle(persona: RolePersona, projectName: string) {
  switch (persona) {
    case 'supervisor':
      return `Field operations assistant for ${projectName}. Check today's priorities and log site progress.`
    case 'project_manager':
      return `Execution & quality control across ${projectName}. Review submissions, schedules, and approvals.`
    case 'procurement':
      return `Supply & inventory desk. Track material requests, deliveries, and stock levels.`
    case 'finance':
      return `Cost control & payment desk. Monitor project budgets, expenses, and payment requests.`
    case 'contractor':
      return `Assigned work & progress claims for ${projectName}.`
    case 'executive':
      return `Construction operations command centre. Monitor portfolio health, delays, and decisions.`
  }
}

function formatGhs(value: string) {
  const num = Number.parseFloat(value)
  if (Number.isNaN(num)) return 'GH₵ —'
  return `GH₵ ${num.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function RoleHomePage({
  displayName,
  roleCodes,
  roleLabel,
  organizationId,
  projects,
  activeProjectId,
  projectsLoading,
  projectsError,
  searchTerm,
  permissions,
  onNavigate,
}: RoleHomePageProps) {
  const [workItems, setWorkItems] = useState<WorkItem[]>([])
  const [workLoading, setWorkLoading] = useState(true)
  const [summary, setSummary] = useState<ExecutiveSummary | null>(null)

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? projects[0]
  const activeProjectName = activeProject ? `${activeProject.code} · ${activeProject.name}` : 'All assigned projects'
  const persona = useMemo(() => resolvePersona(roleCodes, permissions), [roleCodes, permissions])
  const quickActions = useMemo(() => getQuickActionsForPermissions(permissions).slice(0, 6), [permissions])

  useEffect(() => {
    const controller = new AbortController()
    setWorkLoading(true)
    loadAggregatedWorkspaceData({
      organizationId,
      activeProjectId: activeProject?.id ?? '',
      projectName: activeProject?.name ?? 'Project',
      permissions,
      signal: controller.signal,
    })
      .then((result) => setWorkItems(result.workItems))
      .catch(() => { /* Individual endpoint errors are handled gracefully inside aggregator. */ })
      .finally(() => {
        if (!controller.signal.aborted) setWorkLoading(false)
      })
    return () => controller.abort()
  }, [organizationId, activeProject?.id, activeProject?.name, permissions])

  useEffect(() => {
    if (!permissions.has('reports-view') || !organizationId) {
      setSummary(null)
      return
    }
    const controller = new AbortController()
    apiRequest<ExecutiveSummary>(
      `/api/reports/executive-summary/?organization=${encodeURIComponent(organizationId)}`,
      { signal: controller.signal },
    )
      .then((data) => setSummary(data))
      .catch(() => {
        if (!controller.signal.aborted) setSummary(null)
      })
    return () => controller.abort()
  }, [organizationId, permissions])

  const attentionItems = useMemo(() => workItems.filter((item) => item.bucket === 'attention'), [workItems])
  const todoCount = useMemo(() => workItems.filter((item) => item.bucket === 'todo').length, [workItems])
  const inProgressCount = useMemo(() => workItems.filter((item) => item.bucket === 'in_progress').length, [workItems])

  const filteredProjects = useMemo(() => {
    const q = searchTerm.trim().toLowerCase()
    if (!q) return projects
    return projects.filter((p) => p.name.toLowerCase().includes(q) || p.code.toLowerCase().includes(q))
  }, [projects, searchTerm])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <section className="bsk-home-hero">
        <div className="bsk-home-hero-copy">
          <span className="bsk-home-eyebrow">
            {greetingPrefix()}, {displayName} · {roleLabel}
          </span>
          <h1>Construction operations</h1>
          <p>{personaSubtitle(persona, activeProjectName)}</p>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center' }}>
          <StatusBadge label={activeProjectName} tone="navy" />
          <button className="button-secondary" onClick={() => onNavigate('My Work')} type="button">
            Open My Work ({attentionItems.length + todoCount + inProgressCount})
          </button>
        </div>
      </section>

      <section aria-label="Operational summary" className="bsk-home-kpis">
        <div className="bsk-kpi-tile">
          <span>Needs attention</span>
          <strong>{workLoading ? '—' : attentionItems.length}</strong>
          <small>Urgent reviews, returns &amp; blockers</small>
        </div>
        <div className="bsk-kpi-tile">
          <span>Active work</span>
          <strong>{workLoading ? '—' : todoCount + inProgressCount}</strong>
          <small>{inProgressCount} in progress · {todoCount} to do</small>
        </div>
        {summary?.tasks ? (
          <div className="bsk-kpi-tile">
            <span>Schedule progress</span>
            <strong>{summary.tasks.overall_progress_percent ?? 0}%</strong>
            <small>{summary.tasks.total} tasks across {summary.projects.total} projects</small>
          </div>
        ) : (
          <div className="bsk-kpi-tile">
            <span>Assigned projects</span>
            <strong>{projectsLoading ? '—' : projects.length}</strong>
            <small>{activeProject ? `Active: ${activeProject.code}` : 'No active project'}</small>
          </div>
        )}
        {persona === 'finance' && summary?.finance ? (
          <div className="bsk-kpi-tile">
            <span>Total expenditure</span>
            <strong>{formatGhs(summary.finance.total_expenditure)}</strong>
            <small>of {formatGhs(summary.finance.approved_budget)} budget</small>
          </div>
        ) : (
          <div className="bsk-kpi-tile">
            <span>Open issues</span>
            <strong>{summary?.issues ? summary.issues.open_issues : workItems.filter((w) => w.module === 'Issues & Risks' && w.bucket !== 'completed').length}</strong>
            <small>{summary?.issues ? `${summary.issues.critical_issues} critical` : 'Across active scope'}</small>
          </div>
        )}
      </section>

      <div className="bsk-home-grid">
        <section className="bsk-section-card">
          <div className="bsk-section-head">
            <h2>Needs your attention</h2>
            <button className="text-button" onClick={() => onNavigate('My Work')} type="button">
              View all
            </button>
          </div>
          {workLoading ? (
            <LoadingState label="Loading priority items" />
          ) : attentionItems.length > 0 ? (
            attentionItems.slice(0, 4).map((item) => (
              <WorkItemCard
                actionLabel="Handle"
                key={item.id}
                metaLeft={`${item.module} · ${item.updatedAt}`}
                onAction={() => onNavigate(item.targetPage)}
                statusLabel={item.statusLabel}
                statusTone={item.statusTone}
                subtitle={item.subtitle}
                title={item.title}
              />
            ))
          ) : (
            <EmptyState
              icon="check"
              title="All caught up"
              description="Nothing urgent requires your immediate action right now."
            />
          )}
        </section>

        <section className="bsk-section-card">
          <div className="bsk-section-head">
            <h2>Quick actions</h2>
            <StatusBadge label={roleLabel} tone="neutral" />
          </div>
          {quickActions.length > 0 ? (
            <div className="bsk-action-grid">
              {quickActions.map((action) => (
                <ActionCard
                  description={action.description}
                  icon={action.icon}
                  key={action.id}
                  onClick={() => onNavigate(action.targetPage)}
                  primary={action.primary}
                  title={action.label}
                />
              ))}
            </div>
          ) : (
            <EmptyState
              icon="layers"
              title="Read-only workspace"
              description="Select a project below to inspect its current status and documents."
            />
          )}
        </section>
      </div>

      <section className="bsk-section-card">
        <div className="bsk-section-head">
          <h2>Active projects</h2>
          {permissions.has('projects-view') && (
            <button className="text-button" onClick={() => onNavigate('Projects')} type="button">
              Open Projects Workspace
            </button>
          )}
        </div>
        {projectsError ? (
          <p className="field-error" role="alert">{projectsError}</p>
        ) : projectsLoading ? (
          <LoadingState label="Loading projects" />
        ) : filteredProjects.length > 0 ? (
          <div className="bsk-action-grid">
            {filteredProjects.slice(0, 6).map((project) => (
              <div className="bsk-work-card" key={project.id}>
                <div className="bsk-work-card-top">
                  <div>
                    <h3 className="bsk-work-card-title">{project.code} · {project.name}</h3>
                    <p className="bsk-work-card-sub">Priority: {project.priority}</p>
                  </div>
                  <StatusBadge
                    label={project.status.replaceAll('_', ' ')}
                    tone={project.status === 'active' ? 'success' : project.status === 'delayed' ? 'danger' : 'info'}
                  />
                </div>
                {summary?.tasks && summary.tasks.overall_progress_percent !== null && project.id === activeProject?.id && (
                  <ProgressIndicator
                    label="Portfolio task progress"
                    percent={summary.tasks.overall_progress_percent}
                    variant="info"
                  />
                )}
                <div className="bsk-work-card-meta">
                  <span>{project.planned_completion_date ? `Target: ${project.planned_completion_date}` : 'No target date'}</span>
                  <button
                    className="button-secondary"
                    onClick={() => onNavigate(persona === 'supervisor' ? 'Site Operations' : 'Projects')}
                    style={{ minHeight: '34px', padding: '0 10px', fontSize: '12px' }}
                    type="button"
                  >
                    Open
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="projects"
            title="No matching projects"
            description="No projects match the current filter or assignment."
          />
        )}
      </section>
    </div>
  )
}
