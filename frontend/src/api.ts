export type ApiEnvelope<T> = { message: string; data: T; errors: unknown }
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }

export type RoleAssignment = {
  role: { code: string; name: string }
  organization: { id: string; code: string; name: string }
  project_id: string | null
  permissions: string[]
}

export type OrganizationSummary = { id: string; code: string; name: string }

export type CurrentUser = {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  is_superuser: boolean
  role_assignments: RoleAssignment[]
  platform_organizations: OrganizationSummary[]
  platform_permissions: string[]
}

type Tokens = { access: string; refresh: string }
const TOKEN_KEY = 'bsk-session-tokens'

export class ApiError extends Error {
  status: number
  details: unknown

  constructor(message: string, status: number, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

function getTokens(): Tokens | null {
  const raw = sessionStorage.getItem(TOKEN_KEY)
  if (!raw) return null
  try { return JSON.parse(raw) as Tokens } catch { return null }
}

export function setTokens(tokens: Tokens | null) {
  if (tokens) sessionStorage.setItem(TOKEN_KEY, JSON.stringify(tokens))
  else sessionStorage.removeItem(TOKEN_KEY)
}

async function readEnvelope<T>(response: Response): Promise<ApiEnvelope<T>> {
  let body: ApiEnvelope<T> | null = null
  try { body = await response.json() as ApiEnvelope<T> } catch { /* The response may have no JSON body. */ }
  if (!response.ok) {
    const errors = body?.errors
    const message = typeof body?.message === 'string' ? body.message : `Request failed (${response.status}).`
    throw new ApiError(message, response.status, errors)
  }
  if (!body || !('data' in body)) throw new ApiError('The server returned an unexpected response.', response.status)
  return body
}

async function refreshAccessToken(): Promise<string | null> {
  const tokens = getTokens()
  if (!tokens?.refresh) return null
  try {
    const response = await fetch('/api/auth/token/refresh/', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: tokens.refresh }),
    })
    const envelope = await readEnvelope<{ access: string; refresh?: string }>(response)
    const refreshed = { access: envelope.data.access, refresh: envelope.data.refresh ?? tokens.refresh }
    setTokens(refreshed)
    return refreshed.access
  } catch {
    setTokens(null)
    window.dispatchEvent(new Event('bsk-session-expired'))
    return null
  }
}

async function authenticatedFetch(path: string, init: RequestInit = {}, canRefresh = true): Promise<Response> {
  const tokens = getTokens()
  const headers = new Headers(init.headers)
  if (tokens?.access) headers.set('Authorization', `Bearer ${tokens.access}`)
  let response = await fetch(path, { ...init, headers })
  if (response.status === 401 && canRefresh && tokens?.refresh) {
    const access = await refreshAccessToken()
    if (access) {
      headers.set('Authorization', `Bearer ${access}`)
      response = await fetch(path, { ...init, headers })
    }
  }
  return response
}

export async function apiRequest<T>(path: string, init: RequestInit = {}, canRefresh = true): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const response = await authenticatedFetch(path, { ...init, headers }, canRefresh)
  const envelope = await readEnvelope<T>(response)
  return envelope.data
}

export async function apiDelete(path: string): Promise<void> {
  const response = await authenticatedFetch(path, { method: 'DELETE' })
  if (response.status === 204) return
  await readEnvelope<unknown>(response)
}

export async function apiDownload(path: string): Promise<Blob> {
  const response = await authenticatedFetch(path)
  if (!response.ok) await readEnvelope<never>(response)
  return response.blob()
}

export function apiList<T>(path: string, signal?: AbortSignal): Promise<T[] | Page<T>> {
  return apiRequest<T[] | Page<T>>(path, { signal })
}

export function unwrapList<T>(result: T[] | Page<T>): T[] {
  return Array.isArray(result) ? result : result.results
}

export async function login(username: string, password: string) {
  const envelope = await readEnvelope<{ access: string; refresh: string }>(await fetch('/api/auth/token/', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  }))
  setTokens(envelope.data)
  return envelope.data
}

export async function logout() {
  const tokens = getTokens()
  try {
    if (tokens?.refresh) await apiRequest('/api/auth/logout/', { method: 'POST', body: JSON.stringify({ refresh: tokens.refresh }) })
  } finally {
    setTokens(null)
  }
}
