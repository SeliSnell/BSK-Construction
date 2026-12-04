import { Icon } from './Icon'
import { EmptyState } from './Feedback'

type DemoProject = {
  code: string
  name: string
  category: string
  status: 'On track' | 'At risk' | 'In progress'
  progress: number
  target: string
}

const demoProjects: DemoProject[] = [
  {
    code: 'DEMO-001',
    name: 'Sample road rehabilitation',
    category: 'Infrastructure',
    status: 'On track',
    progress: 72,
    target: 'Q2 2027',
  },
  {
    code: 'DEMO-002',
    name: 'Sample site utilities',
    category: 'Utilities',
    status: 'At risk',
    progress: 46,
    target: 'Q3 2027',
  },
  {
    code: 'DEMO-003',
    name: 'Sample residential phase',
    category: 'Residential',
    status: 'In progress',
    progress: 28,
    target: 'Q4 2027',
  },
]

type ProjectTableProps = {
  searchTerm: string
  expanded?: boolean
}

export function DemoProjectTable({ searchTerm, expanded = false }: ProjectTableProps) {
  const normalizedSearch = searchTerm.trim().toLowerCase()
  const filteredProjects = demoProjects.filter((project) =>
    `${project.code} ${project.name} ${project.category}`
      .toLowerCase()
      .includes(normalizedSearch),
  )

  return (
    <div className="table-scroll">
      {filteredProjects.length > 0 ? (
        <table className={`project-table${expanded ? ' expanded' : ''}`}>
          <thead>
            <tr>
              <th scope="col">Project</th>
              <th scope="col">Status</th>
              <th scope="col">Progress</th>
              <th scope="col">Target</th>
            </tr>
          </thead>
          <tbody>
            {filteredProjects.map((project) => (
              <tr key={project.code}>
                <td>
                  <div className="project-name">{project.name}</div>
                  <div className="project-meta">{project.code} <span>/</span> {project.category}</div>
                </td>
                <td>
                  <span className={`status-badge ${project.status.toLowerCase().replaceAll(' ', '-')}`}>
                    <span />
                    {project.status}
                  </span>
                </td>
                <td>
                  <div className="table-progress">
                    <div className="progress-track"><span style={{ width: `${project.progress}%` }} /></div>
                    <span>{project.progress}%</span>
                  </div>
                </td>
                <td className="target-cell">{project.target}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <EmptyState
          description="Try a different search term."
          icon="search"
          title="No sample projects match"
        />
      )}
    </div>
  )
}

type OverviewDashboardProps = {
  searchTerm: string
  onNavigate: (page: string) => void
}

export function OverviewDashboard({ searchTerm, onNavigate }: OverviewDashboardProps) {
  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">PORTFOLIO OVERVIEW</span>
          <h1>Construction operations</h1>
          <p>Monitor project delivery, upcoming milestones, and team activity.</p>
        </div>
        <div className="heading-date">
          <Icon name="calendar" size={17} />
          <span>Today&apos;s snapshot</span>
        </div>
      </div>

      <div className="demo-banner" role="note">
        <span className="demo-banner-icon"><Icon name="alert" size={16} /></span>
        <p><strong>DEMO DATA</strong> Names, figures, and activity below are illustrative and are not BSK City records.</p>
      </div>

      <section aria-label="Portfolio summary" className="metric-grid">
        <MetricCard
          change="+2 this quarter"
          icon="projects"
          label="Active projects"
          tone="amber"
          value="08"
        />
        <MetricCard
          change="Across sample projects"
          icon="trend"
          label="Average progress"
          tone="green"
          value="68%"
        />
        <MetricCard
          change="Review recommended"
          icon="alert"
          label="Projects at risk"
          tone="red"
          value="02"
        />
        <MetricCard
          change="Next 30 days"
          icon="calendar"
          label="Upcoming milestones"
          tone="blue"
          value="05"
        />
      </section>

      <div className="dashboard-grid">
        <section className="panel projects-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">PORTFOLIO</span>
              <h2>Project overview</h2>
            </div>
            <button className="text-button" onClick={() => onNavigate('Projects')} type="button">
              View projects <Icon name="arrow-up-right" size={15} />
            </button>
          </div>
          <DemoProjectTable searchTerm={searchTerm} />
        </section>

        <section className="panel progress-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">DELIVERY</span>
              <h2>Progress snapshot</h2>
            </div>
            <span className="demo-mini-tag">SAMPLE</span>
          </div>
          <div className="progress-summary">
            <div className="progress-ring"><span>68<small>%</small></span></div>
            <div>
              <strong>Average completion</strong>
              <span>Across sample projects</span>
            </div>
          </div>
          <div className="progress-legend">
            <div><span className="legend-dot amber" /> Planning <strong>18%</strong></div>
            <div><span className="legend-dot blue" /> In progress <strong>54%</strong></div>
            <div><span className="legend-dot green" /> Near completion <strong>28%</strong></div>
          </div>
          <div aria-label="Illustrative weekly progress trend" className="mini-chart">
            {[35, 44, 38, 57, 48, 69, 61, 76, 63, 84, 72, 92].map((height, index) => (
              <span
                className={index === 11 ? 'highlight' : ''}
                key={`${height}-${index}`}
                style={{ height: `${height}%` }}
              />
            ))}
          </div>
          <div className="chart-caption"><span>4 weeks ago</span><span>Current preview</span></div>
        </section>

        <section className="panel milestones-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">SCHEDULE</span>
              <h2>Upcoming milestones</h2>
            </div>
            <button aria-label="Open planning and schedule" className="panel-icon-button" onClick={() => onNavigate('Planning & Schedule')} type="button">
              <Icon name="arrow-up-right" size={16} />
            </button>
          </div>
          <ul className="milestone-list">
            <Milestone day="08" month="DEC" title="Sample design review" project="DEMO-001 / Road rehabilitation" />
            <Milestone day="12" month="DEC" title="Sample utility inspection" project="DEMO-002 / Site utilities" />
            <Milestone day="16" month="DEC" title="Sample phase handover" project="DEMO-003 / Residential phase" />
          </ul>
        </section>

        <section className="panel activity-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">RECENT UPDATES</span>
              <h2>Activity</h2>
            </div>
            <span className="demo-mini-tag">SAMPLE</span>
          </div>
          <ul className="activity-list">
            <Activity icon="check" title="Sample progress report submitted" detail="DEMO-001 / 24 minutes ago" tone="green" />
            <Activity icon="alert" title="Sample schedule risk flagged" detail="DEMO-002 / 2 hours ago" tone="amber" />
            <Activity icon="documents" title="Sample drawing uploaded" detail="DEMO-003 / Yesterday" tone="blue" />
          </ul>
        </section>
      </div>
    </div>
  )
}

type MetricCardProps = {
  change: string
  icon: 'projects' | 'trend' | 'alert' | 'calendar'
  label: string
  tone: 'amber' | 'green' | 'red' | 'blue'
  value: string
}

function MetricCard({ change, icon, label, tone, value }: MetricCardProps) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`}><Icon name={icon} size={19} /></div>
      <span className="metric-label">{label}</span>
      <strong className="metric-value">{value}</strong>
      <span className={`metric-change ${tone}`}>{change}</span>
    </article>
  )
}

type MilestoneProps = {
  day: string
  month: string
  title: string
  project: string
}

function Milestone({ day, month, title, project }: MilestoneProps) {
  return (
    <li className="milestone-item">
      <div className="milestone-date"><strong>{day}</strong><span>{month}</span></div>
      <div className="milestone-copy"><strong>{title}</strong><span>{project}</span></div>
      <Icon className="milestone-arrow" name="chevron-right" size={16} />
    </li>
  )
}

type ActivityProps = {
  icon: 'check' | 'alert' | 'documents'
  title: string
  detail: string
  tone: 'green' | 'amber' | 'blue'
}

function Activity({ icon, title, detail, tone }: ActivityProps) {
  return (
    <li className="activity-item">
      <span className={`activity-icon ${tone}`}><Icon name={icon} size={16} /></span>
      <span className="activity-copy"><strong>{title}</strong><span>{detail}</span></span>
      <Icon className="activity-clock" name="clock" size={14} />
    </li>
  )
}

type ProjectsPageProps = {
  searchTerm: string
}

export function ProjectsPage({ searchTerm }: ProjectsPageProps) {
  return (
    <div className="projects-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">WORKSPACE</span>
          <h1>Projects</h1>
          <p>Browse the illustrative project records included in this interface preview.</p>
        </div>
        <span className="demo-mini-tag">DEMO RECORDS</span>
      </div>
      <section className="panel projects-directory">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">PROJECT REGISTER</span>
            <h2>Sample projects</h2>
          </div>
          <span className="record-count">{demoProjects.length} illustrative records</span>
        </div>
        <DemoProjectTable expanded searchTerm={searchTerm} />
      </section>
    </div>
  )
}
