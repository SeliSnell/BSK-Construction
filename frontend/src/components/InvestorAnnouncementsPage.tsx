import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { EmptyState, LoadingState } from './Feedback'
import { Icon } from './Icon'
import { InvestorManagementPanel } from './InvestorManagementPanel'

type Project = { id: string; name: string; code: string; development_phase: string }
type Development = { id: string; name: string; code: string }
type DevelopmentPhase = { id: string; development: string }
type Relationship = {
  id: string
  organization: string
  name: string
  scope: string
  status: string
  development: string | null
  project: string | null
  effective_from: string
  effective_until: string | null
}
type Grant = {
  relationship: string
  content_category: string
  status: string
  effective_from: string
  effective_until: string | null
}
type AudienceGroup = {
  id: string
  organization: string
  name: string
  relationships: string[]
}
type Announcement = {
  id: string
  organization: string
  development: string | null
  project: string | null
  content_type: 'update' | 'announcement'
  title: string
  body: string
  status: string
  revision_number: number
  revision_reason: string
  previous_revision: string | null
  audience_relationships: string[]
  audience_groups: string[]
  author: number
  review_comment: string
  published_at: string | null
  created_at: string
  can_edit: boolean
  can_submit: boolean
  can_review: boolean
  can_publish: boolean
  can_withdraw: boolean
  can_revise: boolean
}
type Props = {
  organizationId: string
  organizationName: string
  projects: Project[]
  canManage: boolean
  canDraft: boolean
  activeProjectId?: string
}
type ScopeType = 'project' | 'development'

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'Could not connect to the server. Try again.'
  if (!error.details) return error.message
  if (typeof error.details === 'string') return error.details
  try { return Object.values(error.details as Record<string, unknown>).flat().join(' ') || error.message }
  catch { return error.message }
}

function formatDate(value: string | null) {
  if (!value) return 'Not published'
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function activeForDisclosure(status: string, from: string, until: string | null, today: string) {
  return status === 'active' && from <= today && (!until || until >= today)
}

export function InvestorAnnouncementsPage({ organizationId, organizationName, projects, canManage, canDraft, activeProjectId }: Props) {
  const [activeTab, setActiveTab] = useState<'announcements' | 'investors'>('announcements')
  const [announcements, setAnnouncements] = useState<Announcement[]>([])
  const [developments, setDevelopments] = useState<Development[]>([])
  const [phases, setPhases] = useState<DevelopmentPhase[]>([])
  const [relationships, setRelationships] = useState<Relationship[]>([])
  const [grants, setGrants] = useState<Grant[]>([])
  const [groups, setGroups] = useState<AudienceGroup[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [today, setToday] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [lifecycleFilter, setLifecycleFilter] = useState<'submitted' | 'approved' | 'published' | 'draft' | 'returned' | 'all'>(canManage ? 'submitted' : 'all')
  const [reviewComments, setReviewComments] = useState<Record<string, string>>({})
  const [editing, setEditing] = useState<Announcement | null>(null)
  const [contentType, setContentType] = useState<'update' | 'announcement'>('update')
  const [scopeType, setScopeType] = useState<ScopeType>(projects.length ? 'project' : 'development')
  const [projectId, setProjectId] = useState(activeProjectId ?? '')
  const [developmentId, setDevelopmentId] = useState('')
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [audienceRelationshipIds, setAudienceRelationshipIds] = useState<string[]>([])
  const [audienceGroupIds, setAudienceGroupIds] = useState<string[]>([])

  const reload = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    setError('')
    try {
      setToday(new Date().toISOString().slice(0, 10))
      const updateResult = await apiList<Announcement>(
        `/api/investor-relations/management/updates/?page_size=100`,
        signal,
      )
      setAnnouncements(unwrapList(updateResult).filter((item) => item.organization === organizationId))
      if (canManage || canDraft) {
        const [developmentResult, phaseResult, relationshipResult, grantResult, groupResult] = await Promise.all([
          apiList<Development>(`/api/projects/developments/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
          apiList<DevelopmentPhase>(`/api/projects/phases/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
          apiList<Relationship>(`/api/investor-relations/relationships/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
          apiList<Grant>(`/api/investor-relations/grants/?organization=${encodeURIComponent(organizationId)}&page_size=200`, signal),
          apiList<AudienceGroup>(`/api/investor-relations/management/audience-groups/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
        ])
        setDevelopments(unwrapList(developmentResult))
        setPhases(unwrapList(phaseResult))
        setRelationships(unwrapList(relationshipResult))
        setGrants(unwrapList(grantResult))
        setGroups(unwrapList(groupResult))
      }
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause))
    } finally {
      setLoading(false)
    }
  }, [organizationId, canManage, canDraft])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- Load server-backed announcements when the organization changes.
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  useEffect(() => {
    if (!editing && scopeType === 'project' && activeProjectId && projects.some((project) => project.id === activeProjectId)) {
      setProjectId(activeProjectId)
    }
  }, [activeProjectId, editing, projects, scopeType])

  const eligibleRelationships = useMemo(() => {
    const grantCategory = contentType === 'update' ? 'approved_updates' : 'announcements'
    const announcementGrants = new Set(
      grants
        .filter((grant) => grant.content_category === grantCategory
          && activeForDisclosure(grant.status, grant.effective_from, grant.effective_until, today))
        .map((grant) => grant.relationship),
    )
    return relationships.filter((relationship) => {
      if (relationship.organization !== organizationId || !announcementGrants.has(relationship.id)) return false
      if (!activeForDisclosure(relationship.status, relationship.effective_from, relationship.effective_until, today)) return false
      if (scopeType === 'project') {
        const selectedProject = projects.find((project) => project.id === projectId)
        const projectDevelopment = phases.find((phase) => phase.id === selectedProject?.development_phase)?.development
        return Boolean(projectId) && (
          relationship.project === projectId
          || (!relationship.project && relationship.development === projectDevelopment)
        )
      }
      return Boolean(developmentId) && relationship.development === developmentId
    })
  }, [grants, organizationId, projectId, projects, phases, relationships, scopeType, developmentId, today, contentType])

  const eligibleRelationshipIds = useMemo(
    () => new Set(eligibleRelationships.map((relationship) => relationship.id)),
    [eligibleRelationships],
  )
  const eligibleGroups = useMemo(() => groups.filter((group) => (
    group.organization === organizationId
    && group.relationships.length > 0
    && group.relationships.every((relationshipId) => eligibleRelationshipIds.has(relationshipId))
  )), [eligibleRelationshipIds, groups, organizationId])

  const lifecycleAnnouncements = useMemo(() => {
    if (lifecycleFilter === 'all') return announcements
    return announcements.filter((announcement) => announcement.status === lifecycleFilter)
  }, [announcements, lifecycleFilter])

  function clearForm() {
    setEditing(null)
    setContentType('update')
    setTitle('')
    setBody('')
    setAudienceRelationshipIds([])
    setAudienceGroupIds([])
    setProjectId('')
    setDevelopmentId('')
  }

  function startEditing(announcement: Announcement) {
    setEditing(announcement)
    setContentType(announcement.content_type)
    setTitle(announcement.title)
    setBody(announcement.body)
    setAudienceRelationshipIds(announcement.audience_relationships)
    setAudienceGroupIds(announcement.audience_groups)
    setProjectId(announcement.project ?? '')
    setDevelopmentId(announcement.development ?? '')
    setScopeType(announcement.project ? 'project' : 'development')
    setError('')
    setNotice('')
  }

  async function saveDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    const payload = {
      organization: organizationId,
      development: scopeType === 'development' ? developmentId || null : null,
      project: scopeType === 'project' ? projectId || null : null,
      content_type: contentType,
      title: title.trim(),
      body: body.trim(),
      audience_relationships: audienceRelationshipIds,
      audience_groups: audienceGroupIds,
    }
    try {
      if (editing) {
        await apiRequest<Announcement>(`/api/investor-relations/management/updates/${editing.id}/`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        })
      } else {
        await apiRequest<Announcement>('/api/investor-relations/management/updates/', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
      }
      clearForm()
      setNotice('Announcement draft saved. It will not be shared until a separate reviewer approves and publishes it.')
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function runAction(announcement: Announcement, action: string, payload: Record<string, string> = {}) {
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await apiRequest<Announcement>(
        `/api/investor-relations/management/updates/${announcement.id}/${action}/`,
        { method: 'POST', body: JSON.stringify(payload) },
      )
      const actionLabel: Record<string, string> = {
        review: 'review recorded',
        submit: 'submitted for review',
        publish: 'published',
        withdraw: 'withdrawn',
      }
      setNotice(`Announcement ${actionLabel[action] ?? action}.`)
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function review(announcement: Announcement, decision: 'approved' | 'returned' | 'rejected') {
    const comment = reviewComments[announcement.id]?.trim() ?? ''
    if (decision !== 'approved' && !comment) {
      setError(`Add a reason before ${decision === 'returned' ? 'returning' : 'rejecting'} this ${announcement.content_type}.`)
      return
    }
    await runAction(announcement, 'review', { decision, comment })
  }

  async function revise(announcement: Announcement) {
    const reason = window.prompt('Describe why this published announcement needs a new revision:')
    if (!reason?.trim()) return
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const revision = await apiRequest<Announcement>(
        `/api/investor-relations/management/updates/${announcement.id}/revise/`,
        { method: 'POST', body: JSON.stringify({ reason: reason.trim() }) },
      )
      await reload()
      startEditing(revision)
      setNotice('A new draft revision was created. Edit it, then submit it for separate review.')
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  function toggleAudience(id: string, selected: string[], setter: (next: string[]) => void) {
    setter(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id])
  }

  return (
    <div className="workspace-module investor-announcements-management">
      <header className="page-heading">
        <div>
          <span className="eyebrow">INVESTOR RELATIONS · {organizationName}</span>
          <h1>{activeTab === 'announcements' ? 'Announcements' : 'Investors & Access'}</h1>
          <p>{activeTab === 'announcements'
            ? 'Prepare relationship-scoped messages. Authorship, approval and publication remain separate steps.'
            : 'Provision external investor accounts, define relationship scope, and control approved content categories.'}</p>
        </div>
        <div className="workspace-header-badge"><Icon name="reports" size={18} /> Controlled disclosure</div>
      </header>

      <div className="module-tabs" role="tablist" aria-label="Investor relations sections">
        <button
          aria-selected={activeTab === 'announcements'}
          className={activeTab === 'announcements' ? 'active' : ''}
          role="tab"
          type="button"
          onClick={() => setActiveTab('announcements')}
        >
          Announcements
        </button>
        {canManage && (
          <button
            aria-selected={activeTab === 'investors'}
            className={activeTab === 'investors' ? 'active' : ''}
            role="tab"
            type="button"
            onClick={() => setActiveTab('investors')}
          >
            Investors &amp; Access
          </button>
        )}
      </div>

      {activeTab === 'investors' && canManage ? (
        <InvestorManagementPanel
          organizationId={organizationId}
          projects={projects}
          canManage={canManage}
        />
      ) : (
        <>
      {error && <div className="api-alert" role="alert">{error}</div>}
      {notice && <div className="api-notice" role="status">{notice}</div>}

      {canDraft && (
        <form className="panel api-form investor-announcement-form" onSubmit={(event) => void saveDraft(event)}>
          <div className="panel-header">
            <div>
              <span className="eyebrow">{editing ? 'REVISION DRAFT' : 'NEW DISCLOSURE'}</span>
              <h2>{editing ? 'Edit announcement draft' : 'Compose an announcement'}</h2>
            </div>
            {editing && <button className="button button-secondary" type="button" onClick={clearForm}>Cancel editing</button>}
          </div>
          <p className="form-guidance">Only selected active relationships with {contentType === 'update' ? 'approved update' : 'announcement'} grant access can receive this content. Publication requires independent review.</p>
          <div className="api-form-grid">
            <label>
              Content Type
              <select value={contentType} onChange={(event) => {
                setContentType(event.target.value as 'update' | 'announcement')
                setAudienceRelationshipIds([])
                setAudienceGroupIds([])
              }}>
                <option value="update">Update</option>
                <option value="announcement">Announcement</option>
              </select>
            </label>
            <label>
              Disclosure scope
              <select value={scopeType} onChange={(event) => {
                setScopeType(event.target.value as ScopeType)
                setProjectId('')
                setDevelopmentId('')
                setAudienceRelationshipIds([])
                setAudienceGroupIds([])
              }}>
                <option value="project">Project</option>
                <option value="development">Development</option>
              </select>
            </label>
            {scopeType === 'project' ? (
              <label>
                Project
                <select required value={projectId} onChange={(event) => {
                  setProjectId(event.target.value)
                  setAudienceRelationshipIds([])
                  setAudienceGroupIds([])
                }}>
                  <option value="">Select a project</option>
                  {projects.map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}
                </select>
              </label>
            ) : (
              <label>
                Development
                <select required value={developmentId} onChange={(event) => {
                  setDevelopmentId(event.target.value)
                  setAudienceRelationshipIds([])
                  setAudienceGroupIds([])
                }}>
                  <option value="">Select a development</option>
                  {developments.map((development) => <option key={development.id} value={development.id}>{development.code} · {development.name}</option>)}
                </select>
              </label>
            )}
            <label className="api-form-wide investor-announcement-title">
              Title
              <input maxLength={200} required value={title} onChange={(event) => setTitle(event.target.value)} />
            </label>
            <label className="api-form-wide investor-announcement-body">
              {contentType === 'update' ? 'Body' : 'Announcement'}
              <textarea rows={5} required value={body} onChange={(event) => setBody(event.target.value)} />
            </label>
          </div>

          <fieldset className="investor-audience-picker">
            <legend>Choose recipient relationships</legend>
            {eligibleRelationships.length ? (
              <div className="investor-audience-options">
                {eligibleRelationships.map((relationship) => (
                  <label key={relationship.id} className="investor-audience-option">
                    <input
                      type="checkbox"
                      checked={audienceRelationshipIds.includes(relationship.id)}
                      onChange={() => toggleAudience(relationship.id, audienceRelationshipIds, setAudienceRelationshipIds)}
                    />
                    <span><strong>{relationship.name}</strong><small>{relationship.scope} relationship</small></span>
                  </label>
                ))}
              </div>
            ) : (
              <p className="form-guidance">No active relationship with an announcement grant matches this scope.</p>
            )}
          </fieldset>

          {eligibleGroups.length > 0 && (
            <fieldset className="investor-audience-picker">
              <legend>Or include approved audience groups</legend>
              <div className="investor-audience-options">
                {eligibleGroups.map((group) => (
                  <label key={group.id} className="investor-audience-option">
                    <input
                      type="checkbox"
                      checked={audienceGroupIds.includes(group.id)}
                      onChange={() => toggleAudience(group.id, audienceGroupIds, setAudienceGroupIds)}
                    />
                    <span><strong>{group.name}</strong><small>{group.relationships.length} eligible relationships</small></span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div className="api-form-actions investor-announcement-form-actions">
            <button className="button-primary" disabled={saving} type="submit">
              <Icon name="check" size={16} /> {saving ? 'Saving…' : 'Save draft'}
            </button>
            <span className="form-guidance">Saving does not publish or notify recipients.</span>
          </div>
        </form>
      )}

      <section className="panel investor-announcement-queue">
        <div className="panel-header">
          <div><span className="eyebrow">REVIEW & PUBLICATION</span><h2>Announcement lifecycle</h2></div>
          <span className="investor-record-count">{lifecycleAnnouncements.length} records</span>
        </div>
        <div className="module-tabs secondary-tabs lifecycle-tabs" role="tablist" aria-label="Investor update lifecycle">
          {([
            ['submitted', 'Needs review'],
            ['approved', 'Approved'],
            ['published', 'Published'],
            ['draft', 'Draft'],
            ['returned', 'Returned'],
            ['all', 'All'],
          ] as const).map(([status, label]) => (
            <button
              key={status}
              aria-selected={lifecycleFilter === status}
              className={lifecycleFilter === status ? 'active' : ''}
              onClick={() => setLifecycleFilter(status)}
              role="tab"
              type="button"
            >
              {label}
            </button>
          ))}
        </div>
        {loading ? <LoadingState label="Loading announcements" /> : lifecycleAnnouncements.length ? (
          <div className="investor-announcement-records">
            {lifecycleAnnouncements.map((announcement) => (
              <article className="investor-announcement-record" key={announcement.id}>
                <div className="investor-announcement-record-main">
                  <div className="investor-update-meta">
                    <span className={`status-badge status-${announcement.status}`}>{announcement.status.replaceAll('_', ' ')}</span>
                    <span>Revision {announcement.revision_number}</span>
                    {announcement.previous_revision && <span>Correction</span>}
                  </div>
                  <h3>{announcement.title}</h3>
                  <p>{announcement.body}</p>
                  <small>
                    {announcement.content_type === 'update' ? 'Investor update' : 'Announcement'}
                    {' · '}{announcement.project ? `Project ${projects.find((project) => project.id === announcement.project)?.code ?? ''}` : 'Development-scoped'}
                    {' · '}Created {formatDate(announcement.created_at)}
                    {announcement.published_at && ` · Published ${formatDate(announcement.published_at)}`}
                  </small>
                  {announcement.audience_relationships.length > 0 && (
                    <p className="investor-audience-summary">
                      <strong>Audience:</strong>{' '}
                      {announcement.audience_relationships.map((relationshipId) =>
                        relationships.find((relationship) => relationship.id === relationshipId)?.name ?? 'Investor relationship',
                      ).join(', ')}
                    </p>
                  )}
                  {announcement.revision_reason && <p className="investor-review-note"><strong>Correction reason:</strong> {announcement.revision_reason}</p>}
                  {announcement.review_comment && <p className="investor-review-note"><strong>Reviewer note:</strong> {announcement.review_comment}</p>}
                </div>
                <div className="investor-announcement-actions">
                  {announcement.can_edit && <button className="button-secondary" disabled={saving} onClick={() => startEditing(announcement)} type="button">Edit draft</button>}
                  {announcement.can_submit && <button className="button-secondary" disabled={saving} onClick={() => void runAction(announcement, 'submit')} type="button">Submit for review</button>}
                  {announcement.can_review && (
                    <>
                      <label className="investor-review-comment">
                        <span>Review note {announcement.status === 'submitted' ? '(required to return or reject)' : ''}</span>
                        <textarea
                          rows={3}
                          value={reviewComments[announcement.id] ?? ''}
                          onChange={(event) => setReviewComments((current) => ({
                            ...current,
                            [announcement.id]: event.target.value,
                          }))}
                        />
                      </label>
                      <button className="button-primary" disabled={saving} onClick={() => void review(announcement, 'approved')} type="button">Approve</button>
                      <button className="button-secondary" disabled={saving} onClick={() => void review(announcement, 'returned')} type="button">Return</button>
                      <button className="button-secondary danger-text" disabled={saving} onClick={() => void review(announcement, 'rejected')} type="button">Reject</button>
                    </>
                  )}
                  {announcement.can_publish && <button className="button-primary" disabled={saving} onClick={() => void runAction(announcement, 'publish')} type="button">Publish</button>}
                  {announcement.can_withdraw && (
                    <button className="button-secondary danger-text" disabled={saving} onClick={() => {
                      const reason = window.prompt('Why is this announcement being withdrawn?')
                      if (reason?.trim()) void runAction(announcement, 'withdraw', { reason: reason.trim() })
                    }} type="button">Withdraw</button>
                  )}
                  {announcement.can_revise && <button className="button-secondary" disabled={saving} onClick={() => void revise(announcement)} type="button">Create correction</button>}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="reports"
            title="No announcements yet"
            description="Drafts, review decisions and published announcements for this organization will appear here."
          />
        )}
      </section>
        </>
      )}
    </div>
  )
}
