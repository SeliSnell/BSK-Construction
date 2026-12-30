import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiList, apiRequest, logout, unwrapList, type CurrentUser } from './api'
import bskLogo from './assets/BSK-Logo.png'
import { LoginPage } from './components/LoginPage'
import { Icon, type IconName } from './components/Icon'
import { ProjectsWorkspacePage } from './components/ProjectsWorkspacePage'
import { SiteOperationsPage } from './components/SiteOperationsPage'
import { WorkforcePage } from './components/WorkforcePage'
import { ContractorsPage } from './components/ContractorsPage'
import { InventoryPage } from './components/InventoryPage'
import { ProcurementPage } from './components/ProcurementPage'
import { FinancePage } from './components/FinancePage'
import { PlanningPage } from './components/PlanningPage'
import { OverviewDashboard } from './components/OverviewDashboard'
import { GovernancePage } from './components/GovernancePage'
import { DocumentsPage } from './components/DocumentsPage'
import { ReportsPage } from './components/ReportsPage'
import { ApprovalsPage } from './components/ApprovalsPage'
import { InvestorWorkspace } from './components/InvestorWorkspace'
import { InvestorAnnouncementsPage } from './components/InvestorAnnouncementsPage'
import { ThemeToggle } from './components/ThemeToggle'

type NavigationItem = { id: string; label: string; icon: IconName; permissions: string[] }
type NavigationGroup = { label: string; items: NavigationItem[] }
type ProjectSummary = { id: string; name: string; code: string; development_phase: string; status: string; priority: string; approved_budget: string; planned_completion_date: string | null; updated_at: string }

const ACTIVE_ORGANIZATION_KEY = 'bsk-active-organization'
const ACTIVE_PROJECT_KEY = 'bsk-active-project'

function activeProjectStorageKey(organizationId: string) {
  return `${ACTIVE_PROJECT_KEY}:${organizationId}`
}

const navigationGroups: NavigationGroup[] = [
  { label: 'WORKSPACE', items: [
    { id: 'overview', label: 'Overview', icon: 'overview', permissions: ['projects-view', 'reports-view'] },
    { id: 'projects', label: 'Projects', icon: 'projects', permissions: ['projects-view'] },
  ] },
  { label: 'DELIVERY', items: [
    { id: 'planning', label: 'Planning & Schedule', icon: 'planning', permissions: ['planning-view', 'planning-manage'] },
    { id: 'site-operations', label: 'Site Operations', icon: 'site', permissions: ['site-reports-submit', 'site-reports-review', 'materials-consumption-view', 'materials-consumption-manage'] },
    { id: 'workforce', label: 'Workforce', icon: 'workforce', permissions: ['workforce-view'] },
    { id: 'contractors', label: 'Contractors', icon: 'contractors', permissions: ['contractors-view', 'contracts-view'] },
  ] },
  { label: 'RESOURCES', items: [
    { id: 'procurement', label: 'Procurement', icon: 'procurement', permissions: ['procurement-view', 'procurement-manage', 'materials-request', 'purchase-requests-submit', 'purchase-requests-approve', 'suppliers-manage', 'goods-receive'] },
    { id: 'inventory', label: 'Inventory', icon: 'inventory', permissions: ['inventory-view', 'inventory-manage'] },
    { id: 'finance', label: 'Finance', icon: 'finance', permissions: ['finance-view', 'finance-manage', 'payments-submit', 'payments-approve', 'budgets-approve', 'approvals-review', 'approvals-configure'] },
    { id: 'issues', label: 'Issues & Risks', icon: 'issues', permissions: ['issues-view', 'issues-manage', 'quality-view', 'quality-manage'] },
    { id: 'documents', label: 'Documents', icon: 'documents', permissions: ['documents-view', 'documents-manage', 'investor-relations-view', 'investor-relations-manage'] },
  ] },
  { label: 'MANAGEMENT', items: [
    { id: 'investor-content', label: 'Investor Content', icon: 'reports', permissions: ['investor-relations-view', 'investor-relations-manage', 'investor-updates-draft'] },
    { id: 'reports', label: 'Reports', icon: 'reports', permissions: ['reports-view'] },
    { id: 'approvals', label: 'Approvals', icon: 'approvals', permissions: ['approvals-review', 'approvals-configure', 'budgets-approve', 'payments-approve', 'purchase-requests-approve', 'procurement-manage'] },
    { id: 'administration', label: 'Administration', icon: 'administration', permissions: ['users-manage', 'roles-manage', 'organizations-manage'] },
  ] },
]

function organizationsFor(user: CurrentUser) {
  const seen = new Map<string, string>()
  if (user.is_superuser) {
    user.platform_organizations.forEach((organization) => seen.set(organization.id, organization.name))
  }
  user.role_assignments.forEach((assignment) => seen.set(assignment.organization.id, assignment.organization.name))
  return [...seen].map(([id, name]) => ({ id, name }))
}

function permissionsFor(user: CurrentUser, organizationId: string) {
  if (user.is_superuser) {
    return new Set([
      ...user.platform_permissions,
      ...user.role_assignments.flatMap((assignment) => assignment.permissions),
    ])
  }
  return new Set(user.role_assignments
    .filter((assignment) => !organizationId || assignment.organization.id === organizationId)
    .flatMap((assignment) => assignment.permissions))
}

function App() {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [activePage, setActivePage] = useState('Overview')
  const [searchTerm, setSearchTerm] = useState('')
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [activeOrganizationId, setActiveOrganizationId] = useState(() => sessionStorage.getItem(ACTIVE_ORGANIZATION_KEY) ?? '')
  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [projectScopeId, setProjectScopeId] = useState('')
  const [activeProjectId, setActiveProjectId] = useState('')
  const [workspaceError, setWorkspaceError] = useState('')
  const [investorMode, setInvestorMode] = useState(false)
  const [investorModeLoading, setInvestorModeLoading] = useState(true)

  const loadUser = useCallback(async () => {
    try {
      const currentUser = await apiRequest<CurrentUser>('/api/auth/me/')
      setProjectScopeId('')
      setProjects([])
      const externalUser = !currentUser.is_superuser && currentUser.role_assignments.length === 0
      setInvestorMode(false)
      setInvestorModeLoading(externalUser)
      setUser(currentUser)
      setActiveOrganizationId((current) => {
        const availableOrganizations = organizationsFor(currentUser)
        const currentStillAvailable = availableOrganizations.some((organization) => organization.id === current)
        const nextOrganizationId = currentStillAvailable ? current : (availableOrganizations[0]?.id ?? '')
        if (nextOrganizationId) sessionStorage.setItem(ACTIVE_ORGANIZATION_KEY, nextOrganizationId)
        else sessionStorage.removeItem(ACTIVE_ORGANIZATION_KEY)
        return nextOrganizationId
      })
    } catch {
      setUser(null)
      sessionStorage.removeItem(ACTIVE_ORGANIZATION_KEY)
    } finally { setAuthLoading(false) }
  }, [])

  // oxlint-disable-next-line react/set-state-in-effect -- This callback awaits /me before updating the session.
  useEffect(() => { void loadUser() }, [loadUser])

  useEffect(() => {
    function handleSessionExpired() {
      const organizationId = activeOrganizationId
      setUser(null)
      setProjects([])
      setProjectScopeId('')
      setActiveOrganizationId('')
      setActivePage('Overview')
      sessionStorage.removeItem(ACTIVE_ORGANIZATION_KEY)
      sessionStorage.removeItem(activeProjectStorageKey(organizationId))
    }
    window.addEventListener('bsk-session-expired', handleSessionExpired)
    return () => window.removeEventListener('bsk-session-expired', handleSessionExpired)
  }, [activeOrganizationId])

  /* oxlint-disable react/set-state-in-effect -- Investor detection follows authentication and role resolution. */
  useEffect(() => {
    if (!user) {
      setInvestorMode(false)
      setInvestorModeLoading(false)
      return
    }
    if (user.is_superuser || user.role_assignments.length > 0) {
      setInvestorMode(false)
      setInvestorModeLoading(false)
      return
    }

    setInvestorModeLoading(true)
    apiRequest<{ relationships: unknown[] }>('/api/investor-relations/access/')
      .then((result) => setInvestorMode(result.relationships.length > 0))
      .catch(() => setInvestorMode(false))
      .finally(() => setInvestorModeLoading(false))
  }, [user])
  /* oxlint-enable react/set-state-in-effect */

  const organizations = useMemo(() => user ? organizationsFor(user) : [], [user])
  const permissions = useMemo(() => user ? permissionsFor(user, activeOrganizationId) : new Set<string>(), [user, activeOrganizationId])
  const visibleNavigation = navigationGroups.map((group) => ({
    ...group,
    items: group.items.filter((item) => item.permissions.some((permission) => permissions.has(permission))),
  })).filter((group) => group.items.length > 0)
  const organizationName = organizations.find((item) => item.id === activeOrganizationId)?.name
    ?? (user?.is_superuser ? 'No active organization' : 'All assigned projects')
  const allowedItems = visibleNavigation.flatMap((group) => group.items)
  const activeItem = allowedItems.find((item) => item.label === activePage)
  const page = activePage === 'Overview' || activeItem ? activePage : 'Overview'

  // oxlint-disable-next-line react/set-state-in-effect -- The API request resolves before any project state is updated.
  useEffect(() => {
    if (!user || !permissions.has('projects-view')) return
    const controller = new AbortController()
    const query = activeOrganizationId ? `?organization=${encodeURIComponent(activeOrganizationId)}&page_size=100` : '?page_size=100'
    apiList<ProjectSummary>(`/api/projects/${query}`, controller.signal)
      .then((result) => { setWorkspaceError(''); setProjects(unwrapList(result)); setProjectScopeId(activeOrganizationId) })
      .catch((cause: unknown) => {
        if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
          setWorkspaceError(cause instanceof Error ? cause.message : 'Could not load projects.')
          setProjectScopeId(activeOrganizationId)
          setProjects([])
        }
      })
    return () => controller.abort()
  }, [user, activeOrganizationId, permissions])

  const scopedProjects = useMemo(() => projectScopeId === activeOrganizationId && permissions.has('projects-view') ? projects : [], [projectScopeId, activeOrganizationId, permissions, projects])
  const projectOptions = useMemo(() => scopedProjects.map(({ id, name, code, development_phase, approved_budget }) => ({ id, name, code, development_phase, approved_budget })), [scopedProjects])
  const projectsLoading = Boolean(user && permissions.has('projects-view') && projectScopeId !== activeOrganizationId)

  useEffect(() => {
    if (!scopedProjects.length) {
      setActiveProjectId('')
      sessionStorage.removeItem(activeProjectStorageKey(activeOrganizationId))
      return
    }
    if (scopedProjects.some((project) => project.id === activeProjectId)) return
    const projectKey = activeProjectStorageKey(activeOrganizationId)
    const savedProjectId = sessionStorage.getItem(projectKey)
    const savedIsAvailable = scopedProjects.some((project) => project.id === savedProjectId)
    if (savedIsAvailable && savedProjectId) {
      setActiveProjectId(savedProjectId)
      return
    }
    const priorityRank: Record<string, number> = { critical: 0, high: 1, medium: 2, low: 3 }
    const fallback = [...scopedProjects].sort((a, b) =>
      (priorityRank[a.priority?.toLowerCase()] ?? 99) - (priorityRank[b.priority?.toLowerCase()] ?? 99)
      || a.name.localeCompare(b.name),
    )[0]
    setActiveProjectId(fallback.id)
    sessionStorage.setItem(projectKey, fallback.id)
  }, [scopedProjects, activeProjectId, activeOrganizationId])

  async function signOut() {
    try { await logout() } catch { /* Clear the local session if its refresh token has expired. */ }
    const organizationId = activeOrganizationId
    setUser(null); setProjects([]); setProjectScopeId(''); setActiveOrganizationId(''); setActivePage('Overview')
    setInvestorMode(false); setInvestorModeLoading(false)
    sessionStorage.removeItem(ACTIVE_ORGANIZATION_KEY)
    sessionStorage.removeItem(activeProjectStorageKey(organizationId))
  }

  if (authLoading) return <main className="auth-loading">Connecting to BSK City…</main>
  if (!user) return <LoginPage onAuthenticated={() => { setAuthLoading(true); void loadUser() }} />
  const hasInternalAccess = user.is_superuser || user.role_assignments.length > 0
  if (!hasInternalAccess) {
    if (investorModeLoading) {
      return (
        <main className="investor-loading">
          <img alt="BSK City" className="brand-mark login-mark" src={bskLogo} />
          <p>Preparing your investor workspace…</p>
        </main>
      )
    }
    if (investorMode) {
      return <InvestorWorkspace user={user} onSignOut={() => { void signOut() }} />
    }
    return (
      <main className="login-screen">
        <ThemeToggle className="login-theme-toggle" />
        <section className="login-card">
          <img alt="BSK City" className="brand-mark login-mark" src={bskLogo} />
          <span className="eyebrow">BSK CITY · INVESTOR ACCESS</span>
          <h1>No active access yet</h1>
          <p>
            Your account (<strong>{user.username}</strong>) is signed in, but no active
            investor relationship is currently assigned to it.
          </p>
          <p>
            BSK City management will link your relationship and approved content categories
            before project updates, milestones, or documents appear here.
          </p>
          <button className="button-secondary login-submit" onClick={() => { void signOut() }} type="button">
            Sign out
          </button>
          <span className="login-footnote">
            If you believe your access should be active, contact BSK City Investor Relations.
          </span>
        </section>
      </main>
    )
  }

  function navigateTo(page: string) {
    setActivePage(page); setIsSidebarOpen(false)
  }

  function changeOrganization(organizationId: string) {
    sessionStorage.removeItem(activeProjectStorageKey(activeOrganizationId))
    setActiveOrganizationId(organizationId)
    sessionStorage.setItem(ACTIVE_ORGANIZATION_KEY, organizationId)
    setProjectScopeId('')
    setProjects([])
    setActiveProjectId('')
  }

  function changeActiveProject(projectId: string) {
    setActiveProjectId(projectId)
    sessionStorage.setItem(activeProjectStorageKey(activeOrganizationId), projectId)
  }

  const activeRoles = [...new Set(user.role_assignments
    .filter((assignment) => assignment.organization.id === activeOrganizationId)
    .map((assignment) => assignment.role.name))]
  const activeRole = activeRoles.join(' · ') || (user.is_superuser ? 'Super Administrator' : 'User')
  const canManageProjects = permissions.has('projects-manage')
  const canViewOrganizationHierarchy = user.is_superuser || user.role_assignments.some((assignment) =>
    assignment.organization.id === activeOrganizationId
    && assignment.project_id === null
    && assignment.permissions.includes('projects-view')
  )
  const canPlan = permissions.has('planning-view') || permissions.has('planning-manage')
  const canViewSiteReports = permissions.has('site-reports-submit') || permissions.has('site-reports-review')

  return (
    <div className={`app-shell${isSidebarOpen ? ' sidebar-open' : ''}`}>
      <button aria-label="Close navigation" aria-hidden={!isSidebarOpen} className="sidebar-scrim" disabled={!isSidebarOpen} onClick={() => setIsSidebarOpen(false)} tabIndex={isSidebarOpen ? 0 : -1} type="button" />
      <aside className="sidebar">
        <div className="brand"><img alt="BSK City" className="brand-mark" src={bskLogo} /><div><strong>BSK CITY</strong><span>CONSTRUCTION OPERATIONS</span></div></div>
        <label className="workspace-switcher"><span className="workspace-avatar">B</span><span className="workspace-copy"><span>ORGANIZATION</span><strong>{organizationName}</strong></span>
          {organizations.length > 1 && <select aria-label="Active organization" onChange={(event) => changeOrganization(event.target.value)} value={activeOrganizationId}>{organizations.map((organization) => <option key={organization.id} value={organization.id}>{organization.name}</option>)}</select>}
        </label>
        <nav aria-label="Main navigation" className="main-navigation">
          {visibleNavigation.map((group) => <div className="navigation-group" key={group.label}><p className="navigation-label">{group.label}</p>{group.items.map((item) => <button aria-current={page === item.label ? 'page' : undefined} className={`navigation-item${page === item.label ? ' active' : ''}`} key={item.id} onClick={() => navigateTo(item.label)} type="button"><Icon name={item.icon} size={18} /><span>{item.label}</span></button>)}</div>)}
        </nav>
        <div className="sidebar-bottom"><div className="account-card"><div className="account-avatar">{(user.first_name || user.username).slice(0, 1).toUpperCase()}</div><div className="account-copy"><strong>{user.first_name ? `${user.first_name} ${user.last_name}`.trim() : user.username}</strong><span>{activeRole}</span></div><button aria-label="Sign out" className="icon-button sign-out-button" onClick={() => void signOut()} title="Sign out" type="button"><Icon name="close" size={16} /></button></div></div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <button aria-expanded={isSidebarOpen} aria-label={isSidebarOpen ? 'Close navigation menu' : 'Open navigation menu'} className="mobile-menu-button icon-button" onClick={() => setIsSidebarOpen((open) => !open)} type="button"><Icon name={isSidebarOpen ? 'close' : 'menu'} size={20} /></button>
          <div className="breadcrumbs"><span>{organizationName}</span><Icon name="chevron-right" size={14} /><strong>{page}</strong></div>
          <div className="global-search"><Icon name="search" size={17} /><input aria-label="Search projects" className="search-input" onChange={(event) => setSearchTerm(event.target.value)} placeholder="Search projects" type="search" value={searchTerm} /></div>
          {scopedProjects.length > 0 && <label className="active-project-switcher"><span>Active project</span><select aria-label="Active project" value={activeProjectId} onChange={(event) => changeActiveProject(event.target.value)}>{scopedProjects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select></label>}
          <div className="topbar-right"><span className="connected-pill"><span /> LIVE WORKSPACE</span><div className="topbar-divider" /><span className="today-date">{user.username}</span><ThemeToggle /></div>
        </header>
        <main className="page-content">
          {organizationName === 'BSK City Demo Workspace' && <div className="demo-banner" role="note">
            <div className="demo-banner-icon"><Icon name="alert" size={16} /></div>
            <p><strong>Synthetic demo workspace</strong><span>All projects, users, and operational records shown here are fictional visualization data, not verified BSK City operating records.</span></p>
          </div>}
          {page === 'Overview' ? <OverviewDashboard projects={scopedProjects} loading={projectsLoading} error={workspaceError} searchTerm={searchTerm} canPlan={canPlan} canViewSiteReports={canViewSiteReports} canViewFinance={['finance-view', 'finance-manage', 'budgets-approve', 'payments-approve'].some((p) => permissions.has(p))} canViewIssues={permissions.has('issues-view') || permissions.has('issues-manage')} organizationId={activeOrganizationId} onNavigate={navigateTo} /> : null}
          {page === 'Projects' ? <ProjectsWorkspacePage key={activeOrganizationId} organizationId={activeOrganizationId} organizationName={organizationName} canManage={canManageProjects} canPlan={canPlan} canViewOrganizationHierarchy={canViewOrganizationHierarchy} canViewIssues={permissions.has('issues-view') || permissions.has('issues-manage')} searchTerm={searchTerm} /> : null}
          {page === 'Planning & Schedule' ? <PlanningPage key={`${activeOrganizationId}-${activeProjectId}`} projects={projectOptions} canManage={permissions.has('planning-manage')} activeProjectId={activeProjectId} /> : null}
          {page === 'Site Operations' ? <SiteOperationsPage key={`${activeOrganizationId}-${activeProjectId}`} projects={projectOptions} canSubmit={permissions.has('site-reports-submit')} canReview={permissions.has('site-reports-review')} canViewConsumption={permissions.has('materials-consumption-view') || permissions.has('materials-consumption-manage')} canManageConsumption={permissions.has('materials-consumption-manage')} canViewObservations={permissions.has('issues-view') || permissions.has('issues-manage') || permissions.has('quality-view') || permissions.has('quality-manage')} canManageObservations={permissions.has('issues-manage') || permissions.has('quality-manage')} canManageWorkforce={permissions.has('workforce-manage')} canRequestMaterials={permissions.has('materials-request')} canViewEquipment={permissions.has('equipment-view') || permissions.has('equipment-manage')} canManageEquipment={permissions.has('equipment-manage')} activeProjectId={activeProjectId} onNavigate={navigateTo} /> : null}
          {page === 'Workforce' ? <WorkforcePage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} organizationName={organizationName} projects={projectOptions} canManage={permissions.has('workforce-manage')} activeProjectId={activeProjectId} /> : null}
          {page === 'Contractors' ? <ContractorsPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} projects={projectOptions} userId={user.id} canManage={permissions.has('contractors-manage')} canSubmit={permissions.has('contractor-progress-submit')} activeProjectId={activeProjectId} /> : null}
          {page === 'Inventory' ? <InventoryPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} organizationName={organizationName} projects={projectOptions} canManage={permissions.has('inventory-manage')} canLinkPurchaseRequests={['procurement-view', 'procurement-manage', 'purchase-requests-submit', 'purchase-requests-approve'].some((permission) => permissions.has(permission))} activeProjectId={activeProjectId} /> : null}
          {page === 'Procurement' ? <ProcurementPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} organizationName={organizationName} projects={projectOptions} permissions={permissions} activeProjectId={activeProjectId} /> : null}
          {page === 'Finance' ? <FinancePage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} organizationName={organizationName} projects={projectOptions} permissions={permissions} activeProjectId={activeProjectId} /> : null}
          {page === 'Issues & Risks' ? <GovernancePage key={`${activeOrganizationId}-${activeProjectId}`} projects={projectOptions} permissions={permissions} activeProjectId={activeProjectId} /> : null}
          {page === 'Documents' ? <DocumentsPage key={`${activeOrganizationId}-${activeProjectId}`} projects={projectOptions} organizationId={activeOrganizationId} canViewDocuments={permissions.has('documents-view') || permissions.has('documents-manage')} canManageDocuments={permissions.has('documents-manage')} canManageDisclosures={permissions.has('investor-relations-view') || permissions.has('investor-relations-manage')} canRequestDisclosures={(permissions.has('documents-manage') || permissions.has('investor-relations-manage')) && (permissions.has('investor-relations-view') || permissions.has('investor-relations-manage'))} activeProjectId={activeProjectId} /> : null}
          {page === 'Reports' ? <ReportsPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} permissions={permissions} activeProjectId={activeProjectId} /> : null}
          {page === 'Approvals' ? <ApprovalsPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} projects={projectOptions} permissions={permissions} activeProjectId={activeProjectId} /> : null}
          {page === 'Investor Content' ? <InvestorAnnouncementsPage key={`${activeOrganizationId}-${activeProjectId}`} organizationId={activeOrganizationId} organizationName={organizationName} projects={projectOptions} canManage={permissions.has('investor-relations-manage')} canDraft={permissions.has('investor-updates-draft')} activeProjectId={activeProjectId} /> : null}
          {!['Overview', 'Projects', 'Planning & Schedule', 'Site Operations', 'Workforce', 'Contractors', 'Inventory', 'Procurement', 'Finance', 'Issues & Risks', 'Documents', 'Reports', 'Approvals', 'Investor Content'].includes(page) && <section className="module-placeholder"><div className="placeholder-icon"><Icon name="layers" size={24} /></div><span className="eyebrow">WORKFLOW INTEGRATION PENDING</span><h1>{page}</h1><p>This module’s backend is available, but its operational screens are not connected yet.</p><button className="button-secondary" onClick={() => navigateTo('Overview')} type="button"><Icon name="overview" size={16} />Return to overview</button></section>}
          <footer className="page-footer"><span>BSK City Construction Operations</span><span>Signed in · {organizationName}</span></footer>
        </main>
      </div>
    </div>
  )
}

export default App
