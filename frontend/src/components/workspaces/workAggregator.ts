import { apiList, unwrapList } from '../../api'
import type { IconName } from '../Icon'
import type { StatusTone } from '../ui/StatusBadge'

export type WorkBucket = 'attention' | 'todo' | 'in_progress' | 'completed'

export type WorkItem = {
  id: string
  bucket: WorkBucket
  title: string
  subtitle: string
  module: string
  targetPage: string
  statusLabel: string
  statusTone: StatusTone
  updatedAt: string
}

export type ActivityEntry = {
  id: string
  category: 'reports' | 'approvals' | 'procurement' | 'issues' | 'tasks'
  icon: IconName
  title: string
  description: string
  timestamp: string
  sortTime: number
  badgeLabel: string
  badgeTone: StatusTone
  targetPage: string
}

export type AggregatedWorkspaceData = {
  workItems: WorkItem[]
  activities: ActivityEntry[]
}

type TaskRecord = {
  id: string
  code?: string
  name: string
  status: string
  progress_percent: number
  planned_end_date?: string | null
  updated_at?: string
}

type SiteReportRecord = {
  id: string
  project: string
  report_type: string
  report_date: string
  status: string
  updated_at: string
}

type MaterialRequestRecord = {
  id: string
  project: string
  purpose: string
  priority: string
  status: string
  submitted_at?: string | null
  created_at?: string
}

type PurchaseRequestRecord = {
  id: string
  material_request: string
  status: string
  notes: string
  submitted_at?: string | null
  created_at?: string
}

type ApprovalRequestRecord = {
  id: string
  organization: string
  subject_type?: string
  title?: string
  status: string
  current_level?: number
  created_at: string
  updated_at?: string
}

type IssueRecord = {
  id: string
  project: string
  title: string
  severity: string
  status: string
  updated_at: string
}

type InspectionRecord = {
  id: string
  project: string
  title?: string
  inspection_type?: string
  status: string
  scheduled_date?: string | null
  updated_at: string
}

function formatShortDate(value?: string | null) {
  if (!value) return 'Recent'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value.slice(0, 10)
  return parsed.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

function timestampMs(value?: string | null) {
  if (!value) return 0
  const ms = new Date(value).getTime()
  return Number.isNaN(ms) ? 0 : ms
}

export async function loadAggregatedWorkspaceData({
  organizationId,
  activeProjectId,
  projectName,
  permissions,
  signal,
}: {
  organizationId: string
  activeProjectId: string
  projectName: string
  permissions: Set<string>
  signal?: AbortSignal
}): Promise<AggregatedWorkspaceData> {
  const canPlan = permissions.has('planning-view') || permissions.has('planning-manage') || permissions.has('tasks-progress-submit')
  const canSiteReports = permissions.has('site-reports-submit') || permissions.has('site-reports-review')
  const canMaterials = permissions.has('materials-request') || permissions.has('procurement-view') || permissions.has('procurement-manage')
  const canPurchases = permissions.has('purchase-requests-submit') || permissions.has('purchase-requests-approve') || permissions.has('procurement-manage')
  const canApprovals = ['approvals-review', 'budgets-approve', 'payments-approve', 'finance-view', 'finance-manage'].some((p) => permissions.has(p))
  const canIssues = permissions.has('issues-view') || permissions.has('issues-manage')
  const canQuality = permissions.has('quality-view') || permissions.has('quality-manage')

  const projectQuery = activeProjectId ? `project=${encodeURIComponent(activeProjectId)}&` : ''

  const [tasksRes, reportsRes, materialRes, purchaseRes, approvalsRes, issuesRes, inspectionsRes] = await Promise.all([
    canPlan && activeProjectId ? apiList<TaskRecord>(`/api/projects/tasks/?${projectQuery}page_size=50`, signal).catch(() => []) : Promise.resolve([]),
    canSiteReports ? apiList<SiteReportRecord>(`/api/site/reports/?${projectQuery}page_size=30`, signal).catch(() => []) : Promise.resolve([]),
    canMaterials ? apiList<MaterialRequestRecord>(`/api/procurement/material-requests/?page_size=30`, signal).catch(() => []) : Promise.resolve([]),
    canPurchases ? apiList<PurchaseRequestRecord>(`/api/procurement/purchase-requests/?page_size=30`, signal).catch(() => []) : Promise.resolve([]),
    canApprovals ? apiList<ApprovalRequestRecord>(`/api/finance/approval-requests/?page_size=30`, signal).catch(() => []) : Promise.resolve([]),
    canIssues && activeProjectId ? apiList<IssueRecord>(`/api/issues/issues/?${projectQuery}page_size=30`, signal).catch(() => []) : Promise.resolve([]),
    canQuality && activeProjectId ? apiList<InspectionRecord>(`/api/quality/inspections/?${projectQuery}page_size=30`, signal).catch(() => []) : Promise.resolve([]),
  ])

  const tasks = unwrapList(tasksRes)
  const reports = unwrapList(reportsRes)
  const materialRequests = unwrapList(materialRes).filter((r) => !activeProjectId || r.project === activeProjectId)
  const purchaseRequests = unwrapList(purchaseRes)
  const approvals = unwrapList(approvalsRes).filter((a) => !organizationId || a.organization === organizationId)
  const issues = unwrapList(issuesRes)
  const inspections = unwrapList(inspectionsRes)

  const workItems: WorkItem[] = []
  const activities: ActivityEntry[] = []

  // Tasks
  for (const task of tasks) {
    const status = task.status.toLowerCase()
    const bucket: WorkBucket =
      status === 'completed' ? 'completed'
        : status === 'delayed' || status === 'blocked' ? 'attention'
          : status === 'in_progress' ? 'in_progress'
            : 'todo'
    workItems.push({
      id: `task-${task.id}`,
      bucket,
      title: task.code ? `${task.code} · ${task.name}` : task.name,
      subtitle: `${projectName} · ${task.progress_percent}% reported`,
      module: 'Planning & Schedule',
      targetPage: 'Planning & Schedule',
      statusLabel: task.status.replaceAll('_', ' '),
      statusTone: bucket === 'completed' ? 'success' : bucket === 'attention' ? 'danger' : bucket === 'in_progress' ? 'info' : 'neutral',
      updatedAt: formatShortDate(task.updated_at ?? task.planned_end_date),
    })
  }

  // Site reports
  const canReviewReports = permissions.has('site-reports-review')
  for (const report of reports) {
    const status = report.status.toLowerCase()
    const needsAttention = status === 'returned' || (canReviewReports && status === 'submitted')
    const bucket: WorkBucket =
      needsAttention ? 'attention'
        : status === 'approved' ? 'completed'
          : status === 'draft' ? 'in_progress'
            : 'todo'
    const label = `${report.report_type.replaceAll('_', ' ')} site report`
    workItems.push({
      id: `report-${report.id}`,
      bucket,
      title: label,
      subtitle: `${projectName} · Report date ${formatShortDate(report.report_date)}`,
      module: 'Site Operations',
      targetPage: 'Site Operations',
      statusLabel: status === 'approved' ? 'Verified' : status,
      statusTone: status === 'approved' ? 'success' : needsAttention ? 'warning' : 'info',
      updatedAt: formatShortDate(report.updated_at),
    })
    activities.push({
      id: `act-report-${report.id}`,
      category: 'reports',
      icon: 'site',
      title: `${label} (${status})`,
      description: `${projectName} · ${formatShortDate(report.report_date)}`,
      timestamp: formatShortDate(report.updated_at),
      sortTime: timestampMs(report.updated_at),
      badgeLabel: status === 'approved' ? 'Verified' : status === 'submitted' ? 'Reported' : status,
      badgeTone: status === 'approved' ? 'success' : status === 'returned' ? 'danger' : 'info',
      targetPage: 'Site Operations',
    })
  }

  // Material requests
  for (const req of materialRequests) {
    const status = req.status.toLowerCase()
    const canApproveMat = permissions.has('procurement-manage')
    const bucket: WorkBucket =
      canApproveMat && status === 'submitted' ? 'attention'
        : status === 'approved' || status === 'fulfilled' ? 'completed'
          : status === 'draft' ? 'in_progress'
            : 'todo'
    workItems.push({
      id: `mat-${req.id}`,
      bucket,
      title: req.purpose || 'Material request',
      subtitle: `Priority: ${req.priority} · ${projectName}`,
      module: 'Procurement',
      targetPage: canApproveMat && status === 'submitted' ? 'Approvals' : 'Procurement',
      statusLabel: status,
      statusTone: bucket === 'completed' ? 'success' : bucket === 'attention' ? 'warning' : 'info',
      updatedAt: formatShortDate(req.submitted_at ?? req.created_at),
    })
    activities.push({
      id: `act-mat-${req.id}`,
      category: 'procurement',
      icon: 'procurement',
      title: `Material request: ${req.purpose || 'Site supply'}`,
      description: `Status: ${status} · Priority: ${req.priority}`,
      timestamp: formatShortDate(req.submitted_at ?? req.created_at),
      sortTime: timestampMs(req.submitted_at ?? req.created_at),
      badgeLabel: status,
      badgeTone: status === 'approved' ? 'success' : status === 'submitted' ? 'warning' : 'neutral',
      targetPage: 'Procurement',
    })
  }

  // Purchase requests
  for (const pr of purchaseRequests) {
    const status = pr.status.toLowerCase()
    const canApprovePr = permissions.has('purchase-requests-approve')
    if (canApprovePr && status === 'submitted') {
      workItems.push({
        id: `pr-${pr.id}`,
        bucket: 'attention',
        title: 'Purchase request awaiting decision',
        subtitle: pr.notes || 'Submitted for procurement approval',
        module: 'Approvals',
        targetPage: 'Approvals',
        statusLabel: 'Awaiting approval',
        statusTone: 'warning',
        updatedAt: formatShortDate(pr.submitted_at ?? pr.created_at),
      })
    }
  }

  // Finance approvals
  for (const appr of approvals) {
    const status = appr.status.toLowerCase()
    const isPending = status === 'pending' || status === 'in_review'
    workItems.push({
      id: `appr-${appr.id}`,
      bucket: isPending ? 'attention' : status === 'approved' ? 'completed' : 'todo',
      title: appr.title || `${(appr.subject_type ?? 'Financial').replaceAll('_', ' ')} approval`,
      subtitle: appr.current_level ? `Level ${appr.current_level} review` : 'Approval workflow',
      module: 'Approvals',
      targetPage: 'Approvals',
      statusLabel: status.replaceAll('_', ' '),
      statusTone: isPending ? 'warning' : status === 'approved' ? 'success' : 'danger',
      updatedAt: formatShortDate(appr.updated_at ?? appr.created_at),
    })
    activities.push({
      id: `act-appr-${appr.id}`,
      category: 'approvals',
      icon: 'approvals',
      title: appr.title || 'Approval workflow update',
      description: `Status: ${status.replaceAll('_', ' ')}`,
      timestamp: formatShortDate(appr.updated_at ?? appr.created_at),
      sortTime: timestampMs(appr.updated_at ?? appr.created_at),
      badgeLabel: status === 'approved' ? 'Approved' : status.replaceAll('_', ' '),
      badgeTone: status === 'approved' ? 'success' : isPending ? 'warning' : 'danger',
      targetPage: 'Approvals',
    })
  }

  // Issues
  for (const issue of issues) {
    const status = issue.status.toLowerCase()
    const isCritical = issue.severity === 'critical' || issue.severity === 'high'
    workItems.push({
      id: `issue-${issue.id}`,
      bucket: status === 'resolved' || status === 'closed' ? 'completed' : isCritical ? 'attention' : 'in_progress',
      title: issue.title,
      subtitle: `${projectName} · Severity: ${issue.severity}`,
      module: 'Issues & Risks',
      targetPage: 'Issues & Risks',
      statusLabel: status.replaceAll('_', ' '),
      statusTone: status === 'resolved' || status === 'closed' ? 'success' : isCritical ? 'danger' : 'warning',
      updatedAt: formatShortDate(issue.updated_at),
    })
    activities.push({
      id: `act-issue-${issue.id}`,
      category: 'issues',
      icon: 'issues',
      title: `Issue: ${issue.title}`,
      description: `${issue.severity} severity · ${status.replaceAll('_', ' ')}`,
      timestamp: formatShortDate(issue.updated_at),
      sortTime: timestampMs(issue.updated_at),
      badgeLabel: issue.severity,
      badgeTone: isCritical ? 'danger' : 'warning',
      targetPage: 'Issues & Risks',
    })
  }

  // Quality inspections
  for (const insp of inspections) {
    const status = insp.status.toLowerCase()
    workItems.push({
      id: `insp-${insp.id}`,
      bucket: status === 'passed' || status === 'completed' ? 'completed' : status === 'failed' ? 'attention' : 'todo',
      title: insp.title || `${(insp.inspection_type ?? 'Quality').replaceAll('_', ' ')} inspection`,
      subtitle: `${projectName}${insp.scheduled_date ? ` · Scheduled ${formatShortDate(insp.scheduled_date)}` : ''}`,
      module: 'Issues & Risks',
      targetPage: 'Issues & Risks',
      statusLabel: status.replaceAll('_', ' '),
      statusTone: status === 'passed' || status === 'completed' ? 'success' : status === 'failed' ? 'danger' : 'info',
      updatedAt: formatShortDate(insp.updated_at),
    })
  }

  activities.sort((a, b) => b.sortTime - a.sortTime)

  return { workItems, activities }
}
