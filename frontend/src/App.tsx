import { useState } from 'react'
import { FormField } from './components/FormField'
import { Icon, type IconName } from './components/Icon'
import { OverviewDashboard, ProjectsPage } from './components/OverviewDashboard'

type NavigationItem = {
  id: string
  label: string
  icon: IconName
  permissions: string[]
}

type NavigationGroup = {
  label: string
  items: NavigationItem[]
}

const navigationGroups: NavigationGroup[] = [
  {
    label: 'WORKSPACE',
    items: [
      { id: 'overview', label: 'Overview', icon: 'overview', permissions: ['reports-view'] },
      { id: 'projects', label: 'Projects', icon: 'projects', permissions: ['projects-view'] },
    ],
  },
  {
    label: 'DELIVERY',
    items: [
      { id: 'planning', label: 'Planning & Schedule', icon: 'planning', permissions: ['planning-view'] },
      {
        id: 'site-operations',
        label: 'Site Operations',
        icon: 'site',
        permissions: ['site-reports-submit', 'site-reports-review'],
      },
      { id: 'workforce', label: 'Workforce', icon: 'workforce', permissions: ['workforce-view'] },
      { id: 'contractors', label: 'Contractors', icon: 'contractors', permissions: ['contractors-view'] },
    ],
  },
  {
    label: 'RESOURCES',
    items: [
      { id: 'procurement', label: 'Procurement', icon: 'procurement', permissions: ['procurement-view'] },
      { id: 'inventory', label: 'Inventory', icon: 'inventory', permissions: ['inventory-view'] },
      { id: 'finance', label: 'Finance', icon: 'finance', permissions: ['finance-view'] },
      { id: 'issues', label: 'Issues & Risks', icon: 'issues', permissions: ['issues-view'] },
      { id: 'documents', label: 'Documents', icon: 'documents', permissions: ['documents-view'] },
    ],
  },
  {
    label: 'MANAGEMENT',
    items: [
      { id: 'reports', label: 'Reports', icon: 'reports', permissions: ['reports-view'] },
      { id: 'approvals', label: 'Approvals', icon: 'approvals', permissions: ['approvals-review', 'approvals-configure'] },
      {
        id: 'administration',
        label: 'Administration',
        icon: 'administration',
        permissions: ['users-manage', 'roles-manage', 'organizations-manage'],
      },
    ],
  },
]

// Preview grants are local display data only; live permissions must come from the API.
const previewPermissionCodes = new Set(
  navigationGroups.flatMap((group) => group.items.flatMap((item) => item.permissions)),
)
const todayLabel = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
}).format(new Date())

function App() {
  const [activePage, setActivePage] = useState('Overview')
  const [searchTerm, setSearchTerm] = useState('')
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)

  const visibleNavigation = navigationGroups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) =>
        item.permissions.some((permission) => previewPermissionCodes.has(permission)),
      ),
    }))
    .filter((group) => group.items.length > 0)

  function navigateTo(page: string) {
    setActivePage(page)
    setIsSidebarOpen(false)
  }

  return (
    <div className={`app-shell${isSidebarOpen ? ' sidebar-open' : ''}`}>
      <button
        aria-label="Close navigation"
        aria-hidden={!isSidebarOpen}
        className="sidebar-scrim"
        disabled={!isSidebarOpen}
        onClick={() => setIsSidebarOpen(false)}
        tabIndex={isSidebarOpen ? 0 : -1}
        type="button"
      />
      <aside className="sidebar">
        <div className="brand">
          <div aria-hidden="true" className="brand-mark">
            <span />
            <span />
            <span />
          </div>
          <div>
            <strong>BSK CITY</strong>
            <span>CONSTRUCTION OPERATIONS</span>
          </div>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">B</div>
          <div className="workspace-copy">
            <span>WORKSPACE</span>
            <strong>BSK City <em>DEMO</em></strong>
          </div>
          <Icon className="workspace-chevron" name="chevron-down" size={15} />
        </div>

        <nav aria-label="Main navigation" className="main-navigation">
          {visibleNavigation.map((group) => (
            <div className="navigation-group" key={group.label}>
              <p className="navigation-label">{group.label}</p>
              {group.items.map((item) => (
                <button
                  aria-current={activePage === item.label ? 'page' : undefined}
                  className={`navigation-item${activePage === item.label ? ' active' : ''}`}
                  key={item.id}
                  onClick={() => navigateTo(item.label)}
                  type="button"
                >
                  <Icon name={item.icon} size={18} />
                  <span>{item.label}</span>
                  {item.id === 'issues' && <span className="navigation-count">2</span>}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-preview-note">
            <span className="preview-dot" />
            <div>
              <strong>Preview workspace</strong>
              <span>Sample data only</span>
            </div>
          </div>
          <div className="account-card">
            <div className="account-avatar">DU</div>
            <div className="account-copy">
              <strong>Demo User</strong>
              <span>Navigation preview</span>
            </div>
          </div>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <button
            aria-expanded={isSidebarOpen}
            aria-label={isSidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="mobile-menu-button icon-button"
            onClick={() => setIsSidebarOpen((open) => !open)}
            type="button"
          >
            <Icon name={isSidebarOpen ? 'close' : 'menu'} size={20} />
          </button>
          <div className="breadcrumbs">
            <span>Workspace</span>
            <Icon name="chevron-right" size={14} />
            <strong>{activePage}</strong>
          </div>
          <div className="global-search">
            <Icon name="search" size={17} />
            <FormField
              aria-label="Search sample projects"
              className="search-input"
              label="Search sample projects"
              labelHidden
              onChange={(event) => setSearchTerm(event.target.value)}
              placeholder="Search sample projects"
              type="search"
              value={searchTerm}
            />
          </div>
          <div className="topbar-right">
            <span className="demo-pill"><span /> DEMO MODE</span>
            <div className="topbar-divider" />
            <span className="today-date">{todayLabel}</span>
          </div>
        </header>

        <main className="page-content">
          {activePage === 'Overview' ? (
            <OverviewDashboard
              onNavigate={navigateTo}
              searchTerm={searchTerm}
            />
          ) : activePage === 'Projects' ? (
            <ProjectsPage searchTerm={searchTerm} />
          ) : (
            <section className="module-placeholder">
              <div className="placeholder-icon"><Icon name="layers" size={24} /></div>
              <span className="eyebrow">WORKSPACE MODULE</span>
              <h1>{activePage}</h1>
              <p>
                This area will connect to its project workflow in a later phase.
                No operational records are loaded in this preview.
              </p>
              <button className="button-secondary" onClick={() => navigateTo('Overview')} type="button">
                <Icon name="overview" size={16} />
                Return to overview
              </button>
            </section>
          )}
          <footer className="page-footer">
            <span>BSK City Construction Operations</span>
            <span>Interface preview · No live records</span>
          </footer>
        </main>
      </div>
    </div>
  )
}

export default App
