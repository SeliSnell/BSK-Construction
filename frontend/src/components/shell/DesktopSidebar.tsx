import bskLogo from '../../assets/BSK-Logo.png'
import { Icon, type IconName } from '../Icon'

export type NavItem = { id: string; label: string; icon: IconName; permissions: string[] }
export type NavGroup = { label: string; items: NavItem[] }

type OrganizationOption = { id: string; name: string }

type DesktopSidebarProps = {
  organizationName: string
  organizations: OrganizationOption[]
  activeOrganizationId: string
  onChangeOrganization: (organizationId: string) => void
  navigationGroups: NavGroup[]
  activePage: string
  onNavigate: (page: string) => void
  displayName: string
  roleLabel: string
  onSignOut: () => void
}

export function DesktopSidebar({
  organizationName,
  organizations,
  activeOrganizationId,
  onChangeOrganization,
  navigationGroups,
  activePage,
  onNavigate,
  displayName,
  roleLabel,
  onSignOut,
}: DesktopSidebarProps) {
  const initial = displayName.slice(0, 1).toUpperCase()

  return (
    <aside className="bsk-sidebar">
      <div className="bsk-sidebar-brand">
        <img alt="BSK City" src={bskLogo} />
        <div>
          <strong>BSK CITY</strong>
          <span>CONSTRUCTION OPERATIONS</span>
        </div>
      </div>

      <label className="bsk-org-switcher">
        <span>ORGANIZATION</span>
        <strong>{organizationName}</strong>
        {organizations.length > 1 && (
          <select
            aria-label="Active organization"
            onChange={(event) => onChangeOrganization(event.target.value)}
            value={activeOrganizationId}
          >
            {organizations.map((organization) => (
              <option key={organization.id} value={organization.id}>
                {organization.name}
              </option>
            ))}
          </select>
        )}
      </label>

      <nav aria-label="Main navigation" className="bsk-nav">
        {navigationGroups.map((group) => (
          <div key={group.label}>
            <p className="bsk-nav-group-label">{group.label}</p>
            {group.items.map((item) => {
              const isActive = activePage === item.label
              return (
                <button
                  aria-current={isActive ? 'page' : undefined}
                  className={`bsk-nav-item${isActive ? ' is-active' : ''}`}
                  key={item.id}
                  onClick={() => onNavigate(item.label)}
                  type="button"
                >
                  <Icon name={item.icon} size={18} />
                  <span>{item.label}</span>
                </button>
              )
            })}
          </div>
        ))}
      </nav>

      <div className="bsk-sidebar-footer">
        <div className="account-card">
          <div className="account-avatar">{initial}</div>
          <div className="account-copy">
            <strong>{displayName}</strong>
            <span>{roleLabel}</span>
          </div>
          <button
            aria-label="Sign out"
            className="icon-button sign-out-button"
            onClick={onSignOut}
            title="Sign out"
            type="button"
          >
            <Icon name="close" size={16} />
          </button>
        </div>
      </div>
    </aside>
  )
}
