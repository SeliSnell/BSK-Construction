import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { apiList, apiRequest, ApiError, unwrapList } from '../api'
import { suggestUsername } from '../formHelpers'
import { EmptyState, LoadingState } from './Feedback'
import { Icon } from './Icon'

type Project = { id: string; name: string; code: string; development_phase: string }
type Development = { id: string; name: string; code: string }

type InvestorAccount = {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  is_active: boolean
  date_joined: string
}

type Relationship = {
  id: string
  organization: string
  account_user: number
  account_user_username?: string
  account_user_name?: string
  account_user_email?: string
  name: string
  relationship_type: string
  scope: 'development' | 'project' | 'property'
  development: string | null
  development_name?: string | null
  project: string | null
  project_code?: string | null
  project_name?: string | null
  property_reference: string
  status: 'active' | 'suspended' | 'revoked'
  effective_from: string
  effective_until: string | null
  notes: string
}

type Grant = {
  id: string
  relationship: string
  content_category: string
  status: 'active' | 'revoked'
  effective_from: string
  effective_until: string | null
}

type Props = {
  organizationId: string
  projects: Project[]
  canManage: boolean
}

const RELATIONSHIP_TYPES = [
  { value: 'project_financier', label: 'Project financier' },
  { value: 'development_level', label: 'Development-level relationship' },
  { value: 'property_interest', label: 'Property/plot interest' },
  { value: 'development_partner', label: 'Development partner' },
] as const

const GRANT_CATEGORIES = [
  { value: 'approved_updates', label: 'Approved updates' },
  { value: 'milestones', label: 'Milestones' },
  { value: 'announcements', label: 'Announcements' },
  { value: 'documents', label: 'Documents' },
] as const

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'Could not connect to the server. Try again.'
  if (error.details && typeof error.details === 'object') {
    const formatted = Object.entries(error.details as Record<string, unknown>)
      .map(([field, detail]) => {
        const text = Array.isArray(detail) ? detail.join(' ') : String(detail)
        return field === 'non_field_errors' ? text : `${field.replaceAll('_', ' ')}: ${text}`
      })
      .filter(Boolean)
      .join(' · ')
    if (formatted) return formatted
  }
  return error.message
}

function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

function relationshipTarget(relationship: Relationship) {
  if (relationship.scope === 'project') {
    return relationship.project_code
      ? `${relationship.project_code} · ${relationship.project_name ?? ''}`.trim()
      : 'Project-scoped'
  }
  if (relationship.scope === 'development') {
    return relationship.development_name || 'Development-scoped'
  }
  return relationship.property_reference || 'Property/plot reference'
}

export function InvestorManagementPanel({ organizationId, projects, canManage }: Props) {
  const [accounts, setAccounts] = useState<InvestorAccount[]>([])
  const [developments, setDevelopments] = useState<Development[]>([])
  const [relationships, setRelationships] = useState<Relationship[]>([])
  const [grants, setGrants] = useState<Grant[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  // Account registration form state
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [usernameTouched, setUsernameTouched] = useState(false)
  const [password, setPassword] = useState('')
  const [passwordConfirm, setPasswordConfirm] = useState('')

  // Relationship form state
  const [editingRelationshipId, setEditingRelationshipId] = useState<string | null>(null)
  const [selectedAccountId, setSelectedAccountId] = useState('')
  const [relationshipName, setRelationshipName] = useState('')
  const [relationshipType, setRelationshipType] = useState('project_financier')
  const [scope, setScope] = useState<'project' | 'development' | 'property'>('project')
  const [projectId, setProjectId] = useState('')
  const [developmentId, setDevelopmentId] = useState('')
  const [propertyReference, setPropertyReference] = useState('')
  const [relationshipStatus, setRelationshipStatus] = useState<'active' | 'suspended'>('active')
  const [effectiveFrom, setEffectiveFrom] = useState(todayIso)
  const [effectiveUntil, setEffectiveUntil] = useState('')
  const [notes, setNotes] = useState('')

  const reload = useCallback(async (signal?: AbortSignal) => {
    if (!organizationId) {
      setAccounts([])
      setDevelopments([])
      setRelationships([])
      setGrants([])
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      const [accountsResult, relationshipsResult, grantsResult, developmentsResult] = await Promise.all([
        apiRequest<InvestorAccount[]>(`/api/investor-relations/management/accounts/?organization=${encodeURIComponent(organizationId)}`, { signal }),
        apiList<Relationship>(`/api/investor-relations/relationships/?organization=${encodeURIComponent(organizationId)}&page_size=200`, signal),
        apiList<Grant>(`/api/investor-relations/grants/?organization=${encodeURIComponent(organizationId)}&page_size=500`, signal),
        apiList<Development>(`/api/projects/developments/?organization=${encodeURIComponent(organizationId)}&page_size=100`, signal),
      ])
      setAccounts(accountsResult)
      setRelationships(unwrapList(relationshipsResult))
      setGrants(unwrapList(grantsResult))
      setDevelopments(unwrapList(developmentsResult))
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === 'AbortError')) setError(errorText(cause))
    } finally {
      setLoading(false)
    }
  }, [organizationId])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect -- Load server-backed investor records when the organization changes.
    void reload(controller.signal)
    return () => controller.abort()
  }, [reload])

  const grantsByRelationship = useMemo(() => {
    const map = new Map<string, Grant[]>()
    grants.forEach((grant) => {
      const existing = map.get(grant.relationship) ?? []
      existing.push(grant)
      map.set(grant.relationship, existing)
    })
    return map
  }, [grants])

  function resetRelationshipForm() {
    setEditingRelationshipId(null)
    setSelectedAccountId('')
    setRelationshipName('')
    setRelationshipType('project_financier')
    setScope('project')
    setProjectId('')
    setDevelopmentId('')
    setPropertyReference('')
    setRelationshipStatus('active')
    setEffectiveFrom(todayIso())
    setEffectiveUntil('')
    setNotes('')
  }

  function startEditingRelationship(relationship: Relationship) {
    setEditingRelationshipId(relationship.id)
    setSelectedAccountId(String(relationship.account_user))
    setRelationshipName(relationship.name)
    setRelationshipType(relationship.relationship_type)
    setScope(relationship.scope)
    setProjectId(relationship.project ?? '')
    setDevelopmentId(relationship.development ?? '')
    setPropertyReference(relationship.property_reference ?? '')
    setRelationshipStatus(relationship.status === 'suspended' ? 'suspended' : 'active')
    setEffectiveFrom(relationship.effective_from)
    setEffectiveUntil(relationship.effective_until ?? '')
    setNotes(relationship.notes ?? '')
    setError('')
    setNotice('')
  }

  async function registerAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!organizationId) {
      setError('Select an active organization before registering an investor account.')
      return
    }
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const created = await apiRequest<InvestorAccount>('/api/investor-relations/management/accounts/', {
        method: 'POST',
        body: JSON.stringify({
          organization: organizationId,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          email: email.trim(),
          username: username.trim(),
          password,
          password_confirm: passwordConfirm,
        }),
      })
      setFirstName('')
      setLastName('')
      setEmail('')
      setUsername('')
      setUsernameTouched(false)
      setPassword('')
      setPasswordConfirm('')
      setSelectedAccountId(String(created.id))
      if (!relationshipName) setRelationshipName(`${created.full_name} — Relationship`)
      await reload()
      setNotice(`Investor account "${created.username}" created with zero internal roles. Link it to a relationship below to grant access.`)
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function saveRelationship(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!organizationId) return
    setSaving(true)
    setError('')
    setNotice('')
    const payload = {
      organization: organizationId,
      account_user: Number(selectedAccountId),
      name: relationshipName.trim(),
      relationship_type: relationshipType,
      scope,
      project: scope === 'project' ? projectId : null,
      development: scope === 'development' ? developmentId : null,
      property_reference: scope === 'property' ? propertyReference.trim() : '',
      status: relationshipStatus,
      effective_from: effectiveFrom,
      effective_until: effectiveUntil || null,
      notes: notes.trim(),
    }
    try {
      if (editingRelationshipId) {
        await apiRequest(`/api/investor-relations/relationships/${editingRelationshipId}/`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        })
        setNotice('Investor relationship updated.')
      } else {
        await apiRequest('/api/investor-relations/relationships/', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
        setNotice('Investor relationship created. Enable content grants below to control what this investor can view.')
      }
      resetRelationshipForm()
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function toggleGrant(relationship: Relationship, category: string, existingGrant: Grant | undefined) {
    setSaving(true)
    setError('')
    setNotice('')
    try {
      if (existingGrant && existingGrant.status === 'active') {
        await apiRequest(`/api/investor-relations/grants/${existingGrant.id}/`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'revoked' }),
        })
        setNotice(`Revoked ${category.replaceAll('_', ' ')} access for ${relationship.name}.`)
      } else if (existingGrant) {
        await apiRequest(`/api/investor-relations/grants/${existingGrant.id}/`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'active', effective_from: todayIso(), effective_until: null }),
        })
        setNotice(`Restored ${category.replaceAll('_', ' ')} access for ${relationship.name}.`)
      } else {
        await apiRequest('/api/investor-relations/grants/', {
          method: 'POST',
          body: JSON.stringify({
            relationship: relationship.id,
            content_category: category,
            status: 'active',
            effective_from: todayIso(),
          }),
        })
        setNotice(`Granted ${category.replaceAll('_', ' ')} access to ${relationship.name}.`)
      }
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function setStatus(relationship: Relationship, nextStatus: 'active' | 'suspended') {
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await apiRequest(`/api/investor-relations/relationships/${relationship.id}/`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      })
      setNotice(`Relationship "${relationship.name}" marked ${nextStatus}.`)
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  async function revokeRelationship(relationship: Relationship) {
    const confirmed = window.confirm(`Revoke "${relationship.name}"? This immediately removes all investor portal access for this relationship.`)
    if (!confirmed) return
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await apiRequest(`/api/investor-relations/relationships/${relationship.id}/revoke/`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
      setNotice(`Relationship "${relationship.name}" revoked.`)
      await reload()
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="investor-management-stack">
      {error && <div className="api-alert" role="alert">{error}</div>}
      {notice && <div className="api-notice" role="status">{notice}</div>}

      {canManage && (
        <div className="investor-management-forms">
          <form className="panel api-form" onSubmit={(event) => void registerAccount(event)}>
            <div className="panel-header">
              <div>
                <span className="eyebrow">STEP 1 · ACCOUNT PROVISIONING</span>
                <h2>Register investor account</h2>
              </div>
            </div>
            <p className="form-guidance">
              Creates a dedicated external login with <strong>no internal role</strong>. No project or document is visible until you link a relationship and enable content grants.
            </p>
            <div className="api-form-grid">
              <label>
                First name
                <input required value={firstName} onChange={(event) => {
                  const next = event.target.value
                  setFirstName(next)
                  if (!usernameTouched) setUsername(suggestUsername(next, lastName))
                }} />
              </label>
              <label>
                Last name
                <input required value={lastName} onChange={(event) => {
                  const next = event.target.value
                  setLastName(next)
                  if (!usernameTouched) setUsername(suggestUsername(firstName, next))
                }} />
              </label>
              <label>
                Email
                <input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
              </label>
              <label>
                Username
                <input required value={username} onChange={(event) => {
                  setUsernameTouched(Boolean(event.target.value))
                  setUsername(event.target.value)
                }} />
              </label>
              <label>
                Temporary password
                <input minLength={10} required type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
              </label>
              <label>
                Confirm password
                <input minLength={10} required type="password" value={passwordConfirm} onChange={(event) => setPasswordConfirm(event.target.value)} />
              </label>
            </div>
            <div className="api-form-actions">
              <button className="button-primary" disabled={saving || !organizationId} type="submit">
                <Icon name="check" size={16} /> {saving ? 'Creating…' : 'Create investor account'}
              </button>
            </div>
          </form>

          <form className="panel api-form" onSubmit={(event) => void saveRelationship(event)}>
            <div className="panel-header">
              <div>
                <span className="eyebrow">{editingRelationshipId ? 'EDIT RELATIONSHIP' : 'STEP 2 · RELATIONSHIP & SCOPE'}</span>
                <h2>{editingRelationshipId ? 'Update investor relationship' : 'Link account to a relationship'}</h2>
              </div>
              {editingRelationshipId && (
                <button className="button-secondary" type="button" onClick={resetRelationshipForm}>Cancel</button>
              )}
            </div>
            <p className="form-guidance">
              Scope each relationship explicitly to one project, one development, or a neutral property/plot reference. Financial disclosure remains disabled for this release.
            </p>
            <div className="api-form-grid">
              <label>
                Investor account
                <select required disabled={Boolean(editingRelationshipId)} value={selectedAccountId} onChange={(event) => setSelectedAccountId(event.target.value)}>
                  <option value="">Select eligible account</option>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.full_name} ({account.username}) — {account.email}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Relationship name
                <input maxLength={200} placeholder="e.g. Nana Adjei — Road Project Investment" required value={relationshipName} onChange={(event) => setRelationshipName(event.target.value)} />
              </label>
              <label>
                Relationship type
                <select value={relationshipType} onChange={(event) => setRelationshipType(event.target.value)}>
                  {RELATIONSHIP_TYPES.map((item) => (
                    <option key={item.value} value={item.value}>{item.label}</option>
                  ))}
                </select>
              </label>
              <label>
                Access scope
                <select value={scope} onChange={(event) => {
                  const nextScope = event.target.value as 'project' | 'development' | 'property'
                  setScope(nextScope)
                  setProjectId('')
                  setDevelopmentId('')
                  setPropertyReference('')
                }}>
                  <option value="project">Project</option>
                  <option value="development">Development</option>
                  <option value="property">Property/plot reference</option>
                </select>
              </label>

              {scope === 'project' && (
                <label>
                  Project
                  <select required value={projectId} onChange={(event) => setProjectId(event.target.value)}>
                    <option value="">Select project</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>{project.code} · {project.name}</option>
                    ))}
                  </select>
                </label>
              )}
              {scope === 'development' && (
                <label>
                  Development
                  <select required value={developmentId} onChange={(event) => setDevelopmentId(event.target.value)}>
                    <option value="">Select development</option>
                    {developments.map((development) => (
                      <option key={development.id} value={development.id}>{development.code} · {development.name}</option>
                    ))}
                  </select>
                </label>
              )}
              {scope === 'property' && (
                <label>
                  Property/plot reference
                  <input maxLength={255} placeholder="Neutral agreement reference" required value={propertyReference} onChange={(event) => setPropertyReference(event.target.value)} />
                </label>
              )}

              <label>
                Status
                <select value={relationshipStatus} onChange={(event) => setRelationshipStatus(event.target.value as 'active' | 'suspended')}>
                  <option value="active">Active</option>
                  <option value="suspended">Suspended</option>
                </select>
              </label>
              <label>
                Effective from
                <input required type="date" value={effectiveFrom} onChange={(event) => setEffectiveFrom(event.target.value)} />
              </label>
              <label>
                Effective until (optional)
                <input type="date" value={effectiveUntil} onChange={(event) => setEffectiveUntil(event.target.value)} />
              </label>
              <label className="api-form-wide">
                Notes
                <textarea rows={2} value={notes} onChange={(event) => setNotes(event.target.value)} />
              </label>
            </div>
            <div className="api-form-actions">
              <button className="button-primary" disabled={saving || !organizationId} type="submit">
                <Icon name="check" size={16} /> {saving ? 'Saving…' : editingRelationshipId ? 'Save changes' : 'Create relationship'}
              </button>
            </div>
          </form>
        </div>
      )}

      <section className="panel investor-announcement-queue">
        <div className="panel-header">
          <div>
            <span className="eyebrow">RELATIONSHIPS & CONTENT GRANTS</span>
            <h2>Investor access directory</h2>
          </div>
          <span className="investor-record-count">{relationships.length} relationships · {accounts.length} eligible accounts</span>
        </div>

        {loading ? (
          <LoadingState label="Loading investor relationships" />
        ) : relationships.length ? (
          <div className="investor-announcement-records">
            {relationships.map((relationship) => {
              const relationshipGrants = grantsByRelationship.get(relationship.id) ?? []
              return (
                <article className="investor-relationship-card" key={relationship.id}>
                  <div className="investor-relationship-head">
                    <div>
                      <div className="investor-update-meta">
                        <span className={`status-badge status-${relationship.status}`}>{relationship.status}</span>
                        <span>{relationship.relationship_type.replaceAll('_', ' ')}</span>
                        <span>{relationship.scope} scope</span>
                      </div>
                      <h3>{relationship.name}</h3>
                      <p className="investor-relationship-meta">
                        <strong>{relationship.account_user_name || `User #${relationship.account_user}`}</strong>
                        {relationship.account_user_username ? ` (${relationship.account_user_username})` : ''}
                        {relationship.account_user_email ? ` · ${relationship.account_user_email}` : ''}
                      </p>
                      <small>
                        Target: {relationshipTarget(relationship)}
                        {' · '}Effective {relationship.effective_from}
                        {relationship.effective_until ? ` to ${relationship.effective_until}` : ' onward'}
                      </small>
                    </div>
                    {canManage && relationship.status !== 'revoked' && (
                      <div className="investor-announcement-actions">
                        <button className="button-secondary" disabled={saving} onClick={() => startEditingRelationship(relationship)} type="button">Edit</button>
                        {relationship.status === 'active' ? (
                          <button className="button-secondary" disabled={saving} onClick={() => void setStatus(relationship, 'suspended')} type="button">Suspend</button>
                        ) : (
                          <button className="button-primary" disabled={saving} onClick={() => void setStatus(relationship, 'active')} type="button">Reactivate</button>
                        )}
                        <button className="button-secondary danger-text" disabled={saving} onClick={() => void revokeRelationship(relationship)} type="button">Revoke</button>
                      </div>
                    )}
                  </div>

                  <div className="investor-grants-bar">
                    <span className="investor-grants-label">Content access:</span>
                    <div className="investor-grant-chips">
                      {GRANT_CATEGORIES.map((category) => {
                        const existing = relationshipGrants.find((item) => item.content_category === category.value)
                        const active = existing?.status === 'active'
                        return (
                          <button
                            key={category.value}
                            type="button"
                            disabled={!canManage || saving || relationship.status === 'revoked'}
                            className={`investor-grant-chip${active ? ' active' : ''}`}
                            onClick={() => void toggleGrant(relationship, category.value, existing)}
                            title={active ? `Click to revoke ${category.label}` : `Click to grant ${category.label}`}
                          >
                            <Icon name={active ? 'check' : 'close'} size={13} />
                            <span>{category.label}</span>
                          </button>
                        )
                      })}
                      <span className="investor-grant-chip disabled" title="Financial disclosure is disabled for this release.">
                        Financial summaries (off)
                      </span>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        ) : (
          <EmptyState
            icon="workforce"
            title="No investor relationships yet"
            description="Register an investor account above and link it to a project or development relationship to control portal access."
          />
        )}
      </section>
    </div>
  )
}
