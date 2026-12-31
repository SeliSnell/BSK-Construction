import { useState } from 'react'
import { Icon } from '../Icon'
import { ThemeToggle } from '../ThemeToggle'
import { ActionCard } from '../ui/ActionCard'
import { BottomSheet } from '../ui/BottomSheet'
import { EmptyState } from '../Feedback'
import { StatusBadge } from '../ui/StatusBadge'
import type { QuickAction } from './quickActions'

type OrganizationOption = { id: string; name: string }

type MobileBottomNavProps = {
  activePage: string
  onNavigate: (page: string) => void
  quickActions: QuickAction[]
  displayName: string
  roleLabel: string
  organizationName: string
  organizations: OrganizationOption[]
  activeOrganizationId: string
  onChangeOrganization: (organizationId: string) => void
  onSignOut: () => void
  onOpenMenu: () => void
}

export function MobileBottomNav({
  activePage,
  onNavigate,
  quickActions,
  displayName,
  roleLabel,
  organizationName,
  organizations,
  activeOrganizationId,
  onChangeOrganization,
  onSignOut,
  onOpenMenu,
}: MobileBottomNavProps) {
  const [actionsOpen, setActionsOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  const isHome = activePage === 'Overview' || activePage === 'Home'
  const isMyWork = activePage === 'My Work'
  const isActivity = activePage === 'Activity'

  return (
    <>
      <nav aria-label="Mobile navigation" className="bsk-mobile-bottom-nav">
        <button
          aria-current={isHome ? 'page' : undefined}
          className={`bsk-bottom-tab${isHome ? ' is-active' : ''}`}
          onClick={() => onNavigate('Overview')}
          type="button"
        >
          <Icon name="home" size={20} />
          <span>Home</span>
        </button>

        <button
          aria-current={isMyWork ? 'page' : undefined}
          className={`bsk-bottom-tab${isMyWork ? ' is-active' : ''}`}
          onClick={() => onNavigate('My Work')}
          type="button"
        >
          <Icon name="check" size={20} />
          <span>My Work</span>
        </button>

        <button
          aria-label="Quick field actions"
          className="bsk-bottom-tab bsk-bottom-tab--actions"
          onClick={() => setActionsOpen(true)}
          type="button"
        >
          <Icon name="plus" size={22} />
          <span>Actions</span>
        </button>

        <button
          aria-current={isActivity ? 'page' : undefined}
          className={`bsk-bottom-tab${isActivity ? ' is-active' : ''}`}
          onClick={() => onNavigate('Activity')}
          type="button"
        >
          <Icon name="activity" size={20} />
          <span>Activity</span>
        </button>

        <button
          className={`bsk-bottom-tab${profileOpen ? ' is-active' : ''}`}
          onClick={() => setProfileOpen(true)}
          type="button"
        >
          <Icon name="user" size={20} />
          <span>Profile</span>
        </button>
      </nav>

      <BottomSheet
        onClose={() => setActionsOpen(false)}
        open={actionsOpen}
        subtitle={`Actions available for ${roleLabel}`}
        title="Quick Actions"
      >
        {quickActions.length > 0 ? (
          quickActions.map((action) => (
            <ActionCard
              description={action.description}
              icon={action.icon}
              key={action.id}
              onClick={() => {
                setActionsOpen(false)
                onNavigate(action.targetPage)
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

      <BottomSheet
        onClose={() => setProfileOpen(false)}
        open={profileOpen}
        subtitle={organizationName}
        title={displayName}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 0' }}>
          <span style={{ fontSize: '13.5px', color: 'var(--text-secondary)' }}>Role</span>
          <StatusBadge label={roleLabel} tone="navy" />
        </div>

        {organizations.length > 1 && (
          <label className="form-field">
            <span className="field-label">Active organization</span>
            <select
              className="form-control"
              onChange={(event) => {
                onChangeOrganization(event.target.value)
                setProfileOpen(false)
              }}
              value={activeOrganizationId}
            >
              {organizations.map((org) => (
                <option key={org.id} value={org.id}>{org.name}</option>
              ))}
            </select>
          </label>
        )}

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 0' }}>
          <span style={{ fontSize: '13.5px', color: 'var(--text-secondary)' }}>Appearance</span>
          <ThemeToggle />
        </div>

        <button
          className="button-secondary"
          onClick={() => {
            setProfileOpen(false)
            onOpenMenu()
          }}
          style={{ width: '100%', minHeight: '44px' }}
          type="button"
        >
          <Icon name="menu" size={18} />
          Browse all modules
        </button>

        <button
          className="button-secondary"
          onClick={() => {
            setProfileOpen(false)
            onSignOut()
          }}
          style={{ width: '100%', minHeight: '44px' }}
          type="button"
        >
          Sign out
        </button>
      </BottomSheet>
    </>
  )
}
