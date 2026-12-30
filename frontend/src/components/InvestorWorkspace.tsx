import { useEffect, useMemo, useState } from 'react'
import { apiDownload, apiList, apiRequest, unwrapList, type CurrentUser } from '../api'
import bskLogo from '../assets/BSK-Logo.png'
import { Icon } from './Icon'
import { DetailModal, type DetailField } from './DetailModal'
import { ThemeToggle } from './ThemeToggle'

type Relationship = {
  id: string
  name: string
  relationship_type: string
  scope: string
  status: string
  effective_from: string
  effective_until: string | null
  development: string | null
  project: string | null
  property_reference: string
}

type Grant = {
  id: string
  content_category: string
  status: string
  effective_from: string
  effective_until: string | null
}

type InvestorAccess = { relationships: Relationship[]; grants: Grant[] }
type Development = { id: string; name: string; code: string; description: string; location: string }
type Project = {
  id: string
  name: string
  code: string
  description: string
  location: string
  status: string
  development: { id: string; name: string }
}
type Milestone = {
  id: string
  name: string
  target_date: string
  achieved_date: string | null
  status: string
}
type VerifiedProgress = {
  work_package_id: string
  work_package: string
  unit: string
  planned_quantity: string
  reviewed_quantity: string
  reviewed_progress_percent: number
}
type ProjectDetail = Project & {
  milestone_access: boolean
  milestones: Milestone[]
  verified_progress: VerifiedProgress[]
}
type PublishedUpdate = {
  id: string
  title: string
  body: string
  content_type: 'update' | 'announcement'
  development: string | null
  project: string | null
  revision_number: number
  published_at: string
}
type PublishedAnnouncement = PublishedUpdate
type InvestorNotification = {
  id: string
  update: string | null
  document_disclosure: string | null
  relationship: string
  notification_type: 'published' | 'corrected' | 'withdrawn' | 'document_published' | 'document_withdrawn'
  title: string
  message: string
  read_at: string | null
  created_at: string
}
type DocumentRecord = {
  id: string
  project: string
  title: string
  description: string
  latest_version: number
  updated_at: string
}
type DocumentVersion = {
  id: string
  version_number: number
  file_name: string
  file_size: number
  created_at: string
}

function relationshipLabel(type: string) {
  return ({
    development_level: 'Development investment',
    project_financier: 'Project financing',
    property_interest: 'Property / plot interest',
    development_partner: 'Development partnership',
  } as Record<string, string>)[type] ?? 'Investment relationship'
}

function formatDate(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function InvestorWorkspace({ user, onSignOut }: { user: CurrentUser; onSignOut: () => void }) {
  const [access, setAccess] = useState<InvestorAccess | null>(null)
  const [developments, setDevelopments] = useState<Development[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [updates, setUpdates] = useState<PublishedUpdate[]>([])
  const [announcements, setAnnouncements] = useState<PublishedAnnouncement[]>([])
  const [notifications, setNotifications] = useState<InvestorNotification[]>([])
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const [activeSection, setActiveSection] = useState('portfolio')
  const [selectedUpdate, setSelectedUpdate] = useState<PublishedUpdate | null>(null)
  const [selectedRelationship, setSelectedRelationship] = useState<Relationship | null>(null)
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null)
  const [versionsByDocument, setVersionsByDocument] = useState<Record<string, DocumentVersion[]>>({})
  const [expandedDocument, setExpandedDocument] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // oxlint-disable-next-line react/set-state-in-effect -- Initial investor workspace data is loaded after authentication.
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setLoading(true)
      setError('')
      try {
        const accessResult = await apiRequest<InvestorAccess>('/api/investor-relations/access/', { signal: controller.signal })
        setAccess(accessResult)

        const [developmentResult, projectResult, updateResult, announcementResult, notificationResult] = await Promise.all([
          apiList<Development>('/api/investor-relations/developments/?page_size=100', controller.signal)
            .then((result) => unwrapList(result))
            .catch(() => []),
          apiList<Project>('/api/investor-relations/projects/?page_size=100', controller.signal)
            .then((result) => unwrapList(result)),
          apiList<PublishedUpdate>('/api/investor-relations/updates/', controller.signal)
            .then((result) => unwrapList(result)),
          apiList<PublishedAnnouncement>('/api/investor-relations/announcements/', controller.signal)
            .then((result) => unwrapList(result)),
          apiList<InvestorNotification>('/api/investor-relations/notifications/', controller.signal)
            .then((result) => unwrapList(result)),
        ])
        setDevelopments(developmentResult)
        setProjects(projectResult)
        setUpdates(updateResult)
        setAnnouncements(announcementResult)
        setNotifications(notificationResult)
        if (projectResult.length) setSelectedProjectId(projectResult[0].id)

        const documentsGranted = accessResult.grants.some((grant) =>
          grant.content_category === 'documents' && grant.status === 'active'
        )
        if (documentsGranted) {
          try {
            const documentResult = await apiList<DocumentRecord>(
              '/api/documents/?page_size=100',
              controller.signal,
            )
            setDocuments(unwrapList(documentResult))
          } catch {
            setDocuments([])
          }
        }
      } catch (cause) {
        if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
          setError(cause instanceof Error ? cause.message : 'The investor workspace could not be loaded.')
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void load()
    return () => controller.abort()
  }, [])

  /* oxlint-disable react/set-state-in-effect -- Selection changes synchronize project detail with the external API. */
  useEffect(() => {
    if (!selectedProjectId) {
      setProjectDetail(null)
      return
    }
    const controller = new AbortController()
    apiRequest<ProjectDetail>(
      `/api/investor-relations/projects/${selectedProjectId}/`,
      { signal: controller.signal },
    ).then(setProjectDetail).catch((cause) => {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
        setError(cause instanceof Error ? cause.message : 'Project details could not be loaded.')
        setProjectDetail(null)
      }
    })
    return () => controller.abort()
  }, [selectedProjectId])
  /* oxlint-enable react/set-state-in-effect */

  const visibleDocuments = useMemo(
    () => documents.filter((document) => !selectedProjectId || document.project === selectedProjectId),
    [documents, selectedProjectId],
  )

  async function loadVersions(document: DocumentRecord) {
    if (expandedDocument === document.id) {
      setExpandedDocument('')
      return
    }
    setExpandedDocument(document.id)
    if (versionsByDocument[document.id]) return
    try {
      const result = await apiList<DocumentVersion>(
        `/api/documents/${document.id}/versions/?page_size=100`,
      )
      setVersionsByDocument((current) => ({
        ...current,
        [document.id]: unwrapList(result),
      }))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Document versions could not be loaded.')
    }
  }

  async function downloadDocument(document: DocumentRecord, version: DocumentVersion) {
    try {
      const blob = await apiDownload(
        `/api/documents/${document.id}/versions/${version.id}/download/`,
      )
      const url = URL.createObjectURL(blob)
      const anchor = window.document.createElement('a')
      anchor.href = url
      anchor.download = version.file_name
      anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Document download failed.')
    }
  }

  async function downloadMilestones() {
    if (!selectedProjectId) return
    try {
      const blob = await apiDownload(
        `/api/investor-relations/projects/${selectedProjectId}/milestones/export/`,
      )
      const url = URL.createObjectURL(blob)
      const anchor = window.document.createElement('a')
      const project = projects.find((item) => item.id === selectedProjectId)
      anchor.href = url
      anchor.download = `${project?.code ?? 'project'}-milestones.csv`
      anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Milestone export is not authorized.')
    }
  }

  async function markNotificationRead(notification: InvestorNotification) {
    if (notification.read_at) return
    try {
      const updated = await apiRequest<InvestorNotification>(
        `/api/investor-relations/notifications/${notification.id}/read/`,
        { method: 'POST', body: JSON.stringify({}) },
      )
      setNotifications((current) => current.map((item) =>
        item.id === notification.id ? updated : item
      ))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The notification could not be marked as read.')
    }
  }

  function navigateInvestorSection(section: string, elementId: string) {
    setActiveSection(section)
    document.getElementById(elementId)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const hasUpdateGrant = access?.grants.some((grant) =>
    grant.content_category === 'approved_updates' && grant.status === 'active'
  ) ?? false
  const hasAnnouncementGrant = access?.grants.some((grant) =>
    grant.content_category === 'announcements' && grant.status === 'active'
  ) ?? false
  const hasDocumentGrant = access?.grants.some((grant) =>
    grant.content_category === 'documents' && grant.status === 'active'
  ) ?? false

  if (loading) {
    return (
      <main className="investor-loading">
        <img alt="BSK City" className="brand-mark login-mark" src={bskLogo} />
        <p>Preparing your investor workspace…</p>
      </main>
    )
  }

  const displayName = user.first_name
    ? `${user.first_name} ${user.last_name}`.trim()
    : user.username
  return (
    <div className="investor-shell">
      <aside className="investor-sidebar">
        <div className="brand investor-brand">
          <img alt="BSK City" className="brand-mark" src={bskLogo} />
          <div><strong>BSK CITY</strong><span>INVESTOR RELATIONS</span></div>
        </div>
        <nav className="investor-navigation" aria-label="Investor workspace">
          <p className="navigation-label">YOUR WORKSPACE</p>
          <button className={`navigation-item${activeSection === 'portfolio' ? ' active' : ''}`} onClick={() => navigateInvestorSection('portfolio', 'investor-portfolio')} type="button">
            <Icon name="overview" size={18} /><span>Portfolio overview</span>
          </button>
          {hasUpdateGrant && (
            <button className={`navigation-item${activeSection === 'updates' ? ' active' : ''}`} type="button" onClick={() => navigateInvestorSection('updates', 'investor-updates')}>
              <Icon name="reports" size={18} /><span>Updates</span>
              {notifications.some((notification) => !notification.read_at) && <span className="investor-notice-dot" />}
            </button>
          )}
          {hasAnnouncementGrant && (
            <button className={`navigation-item${activeSection === 'announcements' ? ' active' : ''}`} type="button" onClick={() => navigateInvestorSection('announcements', 'investor-announcements')}>
              <Icon name="reports" size={18} /><span>Announcements</span>
            </button>
          )}
          {projects.length > 0 && (
            <button className={`navigation-item${activeSection === 'projects' ? ' active' : ''}`} type="button" onClick={() => navigateInvestorSection('projects', 'investor-projects')}>
              <Icon name="projects" size={18} /><span>Projects</span>
            </button>
          )}
          {hasDocumentGrant && (
            <button className={`navigation-item${activeSection === 'documents' ? ' active' : ''}`} type="button" onClick={() => navigateInvestorSection('documents', 'investor-documents')}>
              <Icon name="documents" size={18} /><span>Documents</span>
            </button>
          )}
        </nav>
        <div className="sidebar-bottom">
          <div className="account-card">
            <div className="account-avatar">{displayName.slice(0, 1).toUpperCase()}</div>
            <div className="account-copy"><strong>{displayName}</strong><span>Authorized investor</span></div>
            <button aria-label="Sign out" className="icon-button sign-out-button" onClick={onSignOut} type="button">
              <Icon name="close" size={16} />
            </button>
          </div>
        </div>
      </aside>

      <main className="investor-main">
        <header className="investor-topbar">
          <div><span>BSK City</span><Icon name="chevron-right" size={13} /><strong>Investor portfolio</strong></div>
          <div className="investor-topbar-actions">
            <span className="investor-secure"><span /> Authorized view</span>
            <ThemeToggle />
          </div>
        </header>

        <div className="investor-content" id="investor-portfolio">
          {error && <div className="api-alert" role="alert">{error}</div>}

          <section className="investor-hero">
            <div>
              <span className="eyebrow">PORTFOLIO OVERVIEW</span>
              <h1>Welcome back, {user.first_name || user.username}</h1>
              <p>Follow the developments and approved project updates within your authorized relationships.</p>
            </div>
            <div className="investor-hero-mark" aria-hidden="true">
              <span className="tower tower-one" />
              <span className="tower tower-two" />
              <span className="tower tower-three" />
            </div>
          </section>

          <section className="investor-kpis" aria-label="Relationship summary">
            <article>
              <span>Relationship{access?.relationships.length === 1 ? '' : 's'}</span>
              <strong>{String(access?.relationships.length ?? 0).padStart(2, '0')}</strong>
              <small>Active authorization</small>
            </article>
            <article>
              <span>Developments</span>
              <strong>{String(developments.length).padStart(2, '0')}</strong>
              <small>Within your scope</small>
            </article>
            <article>
              <span>Projects</span>
              <strong>{String(projects.length).padStart(2, '0')}</strong>
              <small>Approved project access</small>
            </article>
          </section>

          <section className="investor-section investor-updates-section" id="investor-updates" aria-label="Investor updates and notices">
              <div className="investor-section-heading">
                <div><span className="eyebrow">MANAGEMENT-APPROVED</span><h2>Development updates</h2></div>
                {notifications.some((notification) => !notification.read_at) && (
                  <span className="investor-record-count">New notices</span>
                )}
              </div>
              {notifications.length > 0 && (
                <div className="investor-notification-list" aria-label="Notices">
                  {notifications.map((notification) => (
                    <article
                      className={`investor-notification${notification.read_at ? '' : ' unread'}`}
                      key={notification.id}
                    >
                      <div>
                        <strong>{notification.title}</strong>
                        <p>{notification.message}</p>
                        <small>{formatTimestamp(notification.created_at)}</small>
                      </div>
                      {!notification.read_at && (
                        <button
                          className="text-button"
                          onClick={() => void markNotificationRead(notification)}
                          type="button"
                        >
                          Mark read
                        </button>
                      )}
                    </article>
                  ))}
                </div>
              )}
              {updates.length > 0 ? (
                <div className="investor-update-list">
                  {updates.map((update) => (
                    <article className="investor-update-card" key={update.id}>
                      <div className="investor-update-meta">
                        <span><Icon name="reports" size={14} /> Approved update · Revision {update.revision_number}</span>
                        <time dateTime={update.published_at}>{formatTimestamp(update.published_at)}</time>
                      </div>
                      <h3>{update.title}</h3>
                      <p>{update.body}</p>
                      <button className="text-button" onClick={() => setSelectedUpdate(update)} type="button">Open update</button>
                    </article>
                  ))}
                </div>
              ) : notifications.length === 0 ? (
                <p className="api-empty">No approved updates have been shared with your relationships yet.</p>
              ) : null}
          </section>

          <section className="investor-section investor-announcements-section" id="investor-announcements">
            <div className="investor-section-heading">
              <div><span className="eyebrow">MANAGEMENT-APPROVED</span><h2>Important announcements</h2></div>
              <span className="investor-record-count">{announcements.length} shared</span>
            </div>
            {announcements.length ? (
              <div className="investor-update-list">
                {announcements.map((announcement) => (
                  <article className="investor-update-card investor-announcement-card" key={announcement.id}>
                    <div className="investor-update-meta">
                      <span><Icon name="reports" size={14} /> Official announcement</span>
                      <time dateTime={announcement.published_at}>{formatTimestamp(announcement.published_at)}</time>
                    </div>
                    <h3>{announcement.title}</h3>
                    <p>{announcement.body}</p>
                    <button className="text-button" onClick={() => setSelectedUpdate(announcement)} type="button">Open announcement</button>
                  </article>
                ))}
              </div>
            ) : (
              <p className="api-empty">No announcements have been approved for your relationships.</p>
            )}
          </section>

          <section className="investor-section" id="investor-relationships">
            <div className="investor-section-heading">
              <div><span className="eyebrow">YOUR RELATIONSHIPS</span><h2>Portfolio interests</h2></div>
              <span className="investor-live"><span /> Active</span>
            </div>
            {access?.relationships.length ? (
              <div className="relationship-grid">
                {access.relationships.map((relationship) => (
                  <article className="relationship-card" key={relationship.id}>
                    <button
                      aria-label={`View ${relationship.name} details`}
                      className="relationship-card-button"
                      onClick={() => setSelectedRelationship(relationship)}
                      type="button"
                    >
                    <div className="relationship-card-top">
                      <span className="relationship-icon"><Icon name="trend" size={18} /></span>
                      <span className="relationship-status">Active</span>
                    </div>
                    <h3>{relationship.name}</h3>
                    <p>{relationshipLabel(relationship.relationship_type)}</p>
                    <div className="relationship-meta">
                      <span><Icon name="calendar" size={14} /> From {formatDate(relationship.effective_from)}</span>
                      <span>{relationship.scope === 'project' ? 'Project scope' : relationship.scope === 'development' ? 'Development scope' : 'Property / plot scope'}</span>
                    </div>
                    </button>
                  </article>
                ))}
              </div>
            ) : (
              <div className="investor-empty"><Icon name="layers" size={22} /><h3>No active relationships</h3><p>Your administrator can authorize a development, project, or property interest.</p></div>
            )}
          </section>

          {projects.length > 0 && (
            <section className="investor-section" id="investor-projects">
              <div className="investor-section-heading">
                <div><span className="eyebrow">AUTHORIZED PROJECTS</span><h2>Project portfolio</h2></div>
                {projectDetail?.id === selectedProjectId && projectDetail.milestone_access && (
                  <button className="button-secondary" type="button" onClick={() => void downloadMilestones()}>
                    <Icon name="reports" size={16} /> Export milestones
                  </button>
                )}
              </div>
              <div className="investor-project-layout">
                <div className="investor-project-list" role="list">
                  {projects.map((project) => (
                    <button
                      className={`investor-project-item${selectedProjectId === project.id ? ' active' : ''}`}
                      key={project.id}
                      onClick={() => setSelectedProjectId(project.id)}
                      type="button"
                    >
                      <span className="project-symbol"><Icon name="projects" size={18} /></span>
                      <span><strong>{project.name}</strong><small>{project.code} · {project.status.replaceAll('_', ' ')}</small></span>
                      <Icon name="chevron-right" size={16} />
                    </button>
                  ))}
                </div>

                {projectDetail && (
                  <article className="investor-project-detail">
                    <div className="investor-project-detail-heading">
                      <div><span className="eyebrow">{projectDetail.development.name}</span><h3>{projectDetail.name}</h3></div>
                      <span className={`status-badge ${projectDetail.status.replaceAll('_', '-')}`}>
                        <span />{projectDetail.status.replaceAll('_', ' ')}
                      </span>
                    </div>
                    <p>{projectDetail.description || 'Project information is not included in the authorized update.'}</p>
                    {projectDetail.location && <div className="investor-location"><Icon name="projects" size={15} />{projectDetail.location}</div>}

                    {projectDetail.milestone_access && (
                      <div className="investor-verified-progress">
                        <div className="investor-subheading">
                          <span>Reviewed physical progress</span>
                          <small>PM-approved quantities · no project-wide total</small>
                        </div>
                        {projectDetail.verified_progress.length ? (
                          <div className="investor-progress-list">
                            {projectDetail.verified_progress.map((item) => (
                              <article className="investor-progress-item" key={`${item.work_package_id}-${item.unit}`}>
                                <div className="investor-progress-copy">
                                  <strong>{item.work_package}</strong>
                                  <span>{item.reviewed_quantity} / {item.planned_quantity} {item.unit} reviewed</span>
                                </div>
                                <div aria-label={`${item.reviewed_progress_percent}% reviewed`} className="investor-progress-track">
                                  <span style={{ width: `${item.reviewed_progress_percent}%` }} />
                                </div>
                                <strong className="investor-progress-percent">{item.reviewed_progress_percent}%</strong>
                              </article>
                            ))}
                          </div>
                        ) : (
                          <p className="api-empty">Reviewed quantities will appear when every measurable task in a work package has PM-approved evidence.</p>
                        )}
                      </div>
                    )}

                    {projectDetail.milestone_access && (
                      <div className="investor-milestones">
                        <div className="investor-subheading"><span>Approved milestones</span><small>{projectDetail.milestones.length} records</small></div>
                        {projectDetail.milestones.length ? (
                          <div className="investor-milestone-list">
                            {projectDetail.milestones.map((milestone) => (
                              <div className="investor-milestone" key={milestone.id}>
                                <span className={`milestone-state ${milestone.status}`}><Icon name={milestone.status === 'achieved' ? 'check' : 'calendar'} size={15} /></span>
                                <div><strong>{milestone.name}</strong><small>{milestone.achieved_date ? `Achieved ${formatDate(milestone.achieved_date)}` : `Target ${formatDate(milestone.target_date)}`}</small></div>
                                <span className="milestone-status">{milestone.status.replaceAll('_', ' ')}</span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="api-empty">No approved milestone information is available yet.</p>
                        )}
                      </div>
                    )}
                  </article>
                )}
              </div>
            </section>
          )}

          {access?.grants.some((grant) => grant.content_category === 'documents' && grant.status === 'active') && (
            <section className="investor-section" id="investor-documents">
              <div className="investor-section-heading">
                <div><span className="eyebrow">AUTHORIZED RECORDS</span><h2>Documents</h2></div>
                <span className="investor-record-count">{visibleDocuments.length} records</span>
              </div>
              {visibleDocuments.length ? (
                <div className="investor-document-list">
                  {visibleDocuments.map((document) => (
                    <article className="investor-document" key={document.id}>
                      <button className="investor-document-heading" onClick={() => void loadVersions(document)} type="button">
                        <span className="document-icon"><Icon name="documents" size={18} /></span>
                        <span><strong>{document.title}</strong><small>{document.description || 'Authorized project document'} · Updated {formatDate(document.updated_at)}</small></span>
                        <span className="document-version">v{document.latest_version}</span>
                        <Icon name="chevron-right" size={16} />
                      </button>
                      {expandedDocument === document.id && (
                        <div className="investor-document-versions">
                          {(versionsByDocument[document.id] ?? []).map((version) => (
                            <div key={version.id}>
                              <span><strong>Version {version.version_number}</strong><small>{version.file_name} · {new Date(version.created_at).toLocaleDateString()}</small></span>
                              <button className="text-button" onClick={() => void downloadDocument(document, version)} type="button">Download</button>
                            </div>
                          ))}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              ) : (
                <div className="investor-empty"><Icon name="documents" size={22} /><h3>No authorized documents</h3><p>Approved documents for your relationship will appear here.</p></div>
              )}
            </section>
          )}

          <DetailModal
            open={Boolean(selectedUpdate)}
            eyebrow={selectedUpdate?.content_type === 'announcement' ? 'OFFICIAL ANNOUNCEMENT' : 'APPROVED INVESTOR UPDATE'}
            title={selectedUpdate?.title ?? ''}
            subtitle={selectedUpdate ? `Published ${formatTimestamp(selectedUpdate.published_at)} · Revision ${selectedUpdate.revision_number}` : undefined}
            fields={selectedUpdate ? [
              {
                label: 'Scope',
                value: selectedUpdate.project
                  ? (projects.find((project) => project.id === selectedUpdate.project)?.name ?? 'Project relationship')
                  : 'Development relationship',
              },
              { label: 'Content type', value: selectedUpdate.content_type === 'announcement' ? 'Announcement' : 'Investor update' },
              { label: 'Relationships', value: access?.relationships.map((relationship) => relationship.name).join(', ') || 'Authorized relationship' },
            ] : []}
            description={selectedUpdate?.body}
            onClose={() => setSelectedUpdate(null)}
          />

          <DetailModal
            open={Boolean(selectedRelationship)}
            eyebrow="AUTHORIZED RELATIONSHIP"
            title={selectedRelationship?.name ?? ''}
            subtitle={selectedRelationship ? relationshipLabel(selectedRelationship.relationship_type) : undefined}
            fields={(() => {
              if (!selectedRelationship) return [] as DetailField[]
              const target = selectedRelationship.scope === 'project'
                ? projects.find((project) => project.id === selectedRelationship.project)?.name
                : selectedRelationship.scope === 'development'
                  ? developments.find((development) => development.id === selectedRelationship.development)?.name
                  : selectedRelationship.property_reference
              return [
                { label: 'Relationship status', value: 'Active' },
                { label: 'Scope', value: selectedRelationship.scope === 'project' ? 'Project' : selectedRelationship.scope === 'development' ? 'Development' : 'Property / plot' },
                { label: 'Authorized target', value: target || 'Not available' },
                { label: 'Effective from', value: formatDate(selectedRelationship.effective_from) },
                { label: 'Effective until', value: selectedRelationship.effective_until ? formatDate(selectedRelationship.effective_until) : 'No end date' },
              ] as DetailField[]
            })()}
            onClose={() => setSelectedRelationship(null)}
          />

          <footer className="investor-footer">
            <span>BSK City Construction &amp; Development</span>
            <span>Authorized investor view · Information shown only within your relationship scope</span>
          </footer>
        </div>
      </main>
    </div>
  )
}
