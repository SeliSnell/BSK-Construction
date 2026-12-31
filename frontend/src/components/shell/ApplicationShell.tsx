import { useState, type ReactNode } from 'react'
import { Icon } from '../Icon'
import { ActionCard } from '../ui/ActionCard'
import { BottomSheet } from '../ui/BottomSheet'
import { EmptyState } from '../Feedback'
import { DesktopSidebar, type NavGroup } from './DesktopSidebar'
import { MobileBottomNav } from './MobileBottomNav'
import { NotificationPanel } from './NotificationPanel'
import { ProjectSelector, type ShellProjectOption } from './ProjectSelector'
import { UserMenu } from './UserMenu'
import type { QuickAction } from './quickActions'

type OrganizationOption = { id: string; name: string }

type ApplicationShellProps = {
  organizationName: string
  organizations: OrganizationOption[]
  activeOrganizationId: string
  onChangeOrganization: (organizationId: string) => void
  projects: ShellProjectOption[]
  activeProjectId: string
  onChangeProject: (projectId: string) => void
  navigationGroups: NavGroup[]
  activePage: string
  onNavigate: (page: string) => void
  searchTerm: string
  onSearchChange: (value: string) => void
  displayName: string
  username: string
  roleLabel: string
  quickActions: QuickAction[]
  onSignOut: () => void
  children: ReactNode
}

export function ApplicationShell({
  organizationName,
  organizations,
  activeOrganizationId,
  onChangeOrganization,
  projects,
  activeProjectId,
  onChangeProject,
  navigationGroups,
  activePage,
  onNavigate,
  searchTerm,
  onSearchChange,
  displayName,
  username,
  roleLabel,
  quickActions,
  onSignOut,
  children,
}: ApplicationShellProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [quickSheetOpen, setQuickSheetOpen] = useState(false)
  const activeProject = projects.find((project) => project.id === activeProjectId)

  function handleNavigate(page: string) {
    onNavigate(page)
    setSidebarOpen(false)
  }

  return (
    <div className={`bsk-shell${sidebarOpen ? ' sidebar-open' : ''}`}>
      <button
        aria-hidden={!sidebarOpen}
        aria-label="Close navigation"
        className="sidebar-scrim"
        disabled={!sidebarOpen}
        onClick={() => setSidebarOpen(false)}
        tabIndex={sidebarOpen ? 0 : -1}
        type="button"
      />

      <DesktopSidebar
        activeOrganizationId={activeOrganizationId}
        activePage={activePage}
        displayName={displayName}
        navigationGroups={navigationGroups}
        onChangeOrganization={onChangeOrganization}
        onNavigate={handleNavigate}
        onSignOut={onSignOut}
        organizationName={organizationName}
        organizations={organizations}
        roleLabel={roleLabel}
      />

      <div className="bsk-main">
        <header className="bsk-topbar">
          <button
            aria-expanded={sidebarOpen}
            aria-label={sidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="bsk-mobile-menu-btn bsk-icon-btn"
            onClick={() => setSidebarOpen((open) => !open)}
            type="button"
          >
            <Icon name={sidebarOpen ? 'close' : 'menu'} size={20} />
          </button>

          <div className="bsk-topbar-breadcrumbs">
            <span>{organizationName}</span>
            <Icon name="chevron-right" size={14} />
            <strong>{activePage}</strong>
          </div>

          <div className="bsk-topbar-spacer" />

          <div className="bsk-topbar-search">
            <Icon name="search" size={16} />
            <input
              aria-label="Search projects"
              onChange={(event) => onSearchChange(event.target.value)}
              placeholder="Search projects"
              type="search"
              value={searchTerm}
            />
          </div>

          <ProjectSelector
            activeProjectId={activeProjectId}
            onSelectProject={onChangeProject}
            projects={projects}
            variant="desktop"
          />

          {quickActions.length > 0 && (
            <button
              className="bsk-quick-btn"
              onClick={() => setQuickSheetOpen(true)}
              type="button"
            >
              <Icon name="plus" size={16} />
              <span>Quick action</span>
            </button>
          )}

          <NotificationPanel
            activeProjectName={activeProject?.name}
            onNavigate={handleNavigate}
          />

          <UserMenu
            displayName={displayName}
            onSignOut={onSignOut}
            organizationName={organizationName}
            roleLabel={roleLabel}
            username={username}
          />
        </header>

        <div className="bsk-mobile-header">
          <ProjectSelector
            activeProjectId={activeProjectId}
            onSelectProject={onChangeProject}
            projects={projects}
            variant="mobile"
          />
        </div>

        <main className="page-content">
          {children}
          <footer className="page-footer">
            <span>BSK City Construction Operations</span>
            <span>Signed in · {organizationName}</span>
          </footer>
        </main>
      </div>

      <MobileBottomNav
        activeOrganizationId={activeOrganizationId}
        activePage={activePage}
        displayName={displayName}
        onChangeOrganization={onChangeOrganization}
        onNavigate={handleNavigate}
        onOpenMenu={() => setSidebarOpen(true)}
        onSignOut={onSignOut}
        organizationName={organizationName}
        organizations={organizations}
        quickActions={quickActions}
        roleLabel={roleLabel}
      />

      <BottomSheet
        onClose={() => setQuickSheetOpen(false)}
        open={quickSheetOpen}
        subtitle={`Available actions for ${roleLabel}`}
        title="Quick Actions"
      >
        {quickActions.length > 0 ? (
          quickActions.map((action) => (
            <ActionCard
              description={action.description}
              icon={action.icon}
              key={action.id}
              onClick={() => {
                setQuickSheetOpen(false)
                handleNavigate(action.targetPage)
              }}
              primary={action.primary}
              title={action.label}
            />
          ))
        ) : (
          <EmptyState
            icon="layers"
            title="No quick actions assigned"
            description="Your current role has read-only access in this workspace."
          />
        )}
      </BottomSheet>
    </div>
  )
}
