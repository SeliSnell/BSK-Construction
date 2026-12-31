import type { IconName } from '../Icon'

export type QuickAction = {
  id: string
  label: string
  description: string
  icon: IconName
  targetPage: string
  primary?: boolean
}

const ALL_QUICK_ACTIONS: Array<QuickAction & { requiredAny: string[] }> = [
  {
    id: 'submit-daily-report',
    label: 'Submit daily site report',
    description: 'Record today’s progress, crew, and site observations',
    icon: 'site',
    targetPage: 'Site Operations',
    primary: true,
    requiredAny: ['site-reports-submit'],
  },
  {
    id: 'record-material-usage',
    label: 'Record material usage',
    description: 'Log materials consumed on site against allocations',
    icon: 'inventory',
    targetPage: 'Site Operations',
    requiredAny: ['materials-consumption-manage'],
  },
  {
    id: 'record-attendance',
    label: 'Record workforce attendance',
    description: 'Check in site workers and confirm today’s crew',
    icon: 'workforce',
    targetPage: 'Workforce',
    requiredAny: ['workforce-manage'],
  },
  {
    id: 'report-site-issue',
    label: 'Report site issue or safety risk',
    description: 'Flag a site problem, quality defect, or obstruction',
    icon: 'issues',
    targetPage: 'Issues & Risks',
    requiredAny: ['issues-manage', 'quality-manage'],
  },
  {
    id: 'review-approvals',
    label: 'Review pending approvals',
    description: 'Decide on material, purchase, or payment requests',
    icon: 'approvals',
    targetPage: 'Approvals',
    primary: true,
    requiredAny: ['approvals-review', 'budgets-approve', 'payments-approve', 'purchase-requests-approve', 'procurement-manage'],
  },
  {
    id: 'review-site-reports',
    label: 'Review submitted site reports',
    description: 'Inspect field progress and verify daily submissions',
    icon: 'check',
    targetPage: 'Site Operations',
    requiredAny: ['site-reports-review'],
  },
  {
    id: 'manage-schedule',
    label: 'Update project schedule',
    description: 'Assign tasks, work packages, and milestones',
    icon: 'planning',
    targetPage: 'Planning & Schedule',
    requiredAny: ['planning-manage'],
  },
  {
    id: 'request-materials',
    label: 'Request project materials',
    description: 'Submit a material or purchase request for site supply',
    icon: 'procurement',
    targetPage: 'Procurement',
    requiredAny: ['materials-request', 'purchase-requests-submit'],
  },
  {
    id: 'receive-delivery',
    label: 'Receive delivery & stock',
    description: 'Log incoming goods and update inventory balances',
    icon: 'inventory',
    targetPage: 'Procurement',
    requiredAny: ['goods-receive', 'inventory-manage'],
  },
  {
    id: 'submit-payment',
    label: 'Submit payment request',
    description: 'Prepare a payment or expense record for review',
    icon: 'finance',
    targetPage: 'Finance',
    requiredAny: ['payments-submit', 'finance-manage'],
  },
  {
    id: 'submit-contractor-claim',
    label: 'Submit progress claim',
    description: 'Report completed contractor work for verification',
    icon: 'contractors',
    targetPage: 'Contractors',
    primary: true,
    requiredAny: ['contractor-progress-submit', 'tasks-progress-submit'],
  },
]

export function getQuickActionsForPermissions(permissions: Set<string>): QuickAction[] {
  return ALL_QUICK_ACTIONS
    .filter((action) => action.requiredAny.some((permission) => permissions.has(permission)))
    .map(({ requiredAny: _ignored, ...action }) => action)
}
