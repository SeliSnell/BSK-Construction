import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, apiRequest, login } from '../api'
import bskLogoFull from '../assets/BSK-Logo-full.png'
import bskLogoFullWhite from '../assets/BSK-Logo-full-white.png'
import { markCodeManual, suggestUsername } from '../formHelpers'
import { ThemeToggle } from './ThemeToggle'

type LoginPageProps = { onAuthenticated: () => void }
type SignupOptions = { enabled: boolean; organizations: { id: string; code: string; name: string }[]; projects: { id: string; organization_id: string; code: string; name: string }[]; roles: { code: string; name: string; description: string }[] }

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'The account service could not be reached. Try again.'
  if (error.details && typeof error.details === 'object') {
    return Object.entries(error.details as Record<string, unknown>).map(([field, detail]) => {
      const message = Array.isArray(detail) ? detail.join(' ') : String(detail)
      return `${field.replaceAll('_', ' ')}: ${message}`
    }).join(' · ') || error.message
  }
  return error.message
}

export function LoginPage({ onAuthenticated }: LoginPageProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [signupOptions, setSignupOptions] = useState<SignupOptions | null>(null)
  const [signupMode, setSignupMode] = useState(false)
  const [signupNotice, setSignupNotice] = useState('')
  const [signupOrganization, setSignupOrganization] = useState('')
  const [signupRole, setSignupRole] = useState('')
  const [signupProject, setSignupProject] = useState('')

  // oxlint-disable-next-line react/set-state-in-effect -- Signup options are loaded from the public account API.
  useEffect(() => { void apiRequest<SignupOptions>('/api/auth/signup-options/').then(setSignupOptions).catch(() => setSignupOptions(null)) }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(username.trim(), password)
      onAuthenticated()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Unable to sign in. Check the server connection and try again.')
    } finally {
      setBusy(false)
    }
  }

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setSignupNotice(''); setBusy(true)
    const form = new FormData(event.currentTarget)
    const payload = Object.fromEntries(form.entries())
    try {
      await apiRequest('/api/auth/register/', { method: 'POST', body: JSON.stringify(payload) })
      setUsername(String(payload.username)); setPassword(''); setSignupMode(false)
      setSignupNotice('Your account is ready. Sign in with the username and password you just created.')
    } catch (cause) { setError(errorText(cause)) }
    finally { setBusy(false) }
  }

  return (
    <main className="login-screen">
      <ThemeToggle className="login-theme-toggle" />
      {signupMode ? <form className="login-card signup-card" onSubmit={register}>
        <div className="login-logo-wrap">
          <img alt="BSK City" className="login-logo-full login-logo-dark" src={bskLogoFullWhite} />
          <img alt="BSK City" className="login-logo-full login-logo-light" src={bskLogoFull} />
        </div>
        <h1>Create your account</h1>
        <p>Choose your organization and work role. Administrator access is provisioned separately.</p>
        <label className="login-field">First name<input autoComplete="given-name" name="first_name" onChange={(e) => {
          const form = e.currentTarget.form
          const userInput = form?.elements.namedItem('username')
          const lastInput = form?.elements.namedItem('last_name')
          if (userInput instanceof HTMLInputElement && userInput.dataset.manual !== 'true') {
            userInput.value = suggestUsername(e.target.value, lastInput instanceof HTMLInputElement ? lastInput.value : '')
          }
        }} required /></label>
        <label className="login-field">Last name<input autoComplete="family-name" name="last_name" onChange={(e) => {
          const form = e.currentTarget.form
          const userInput = form?.elements.namedItem('username')
          const firstInput = form?.elements.namedItem('first_name')
          if (userInput instanceof HTMLInputElement && userInput.dataset.manual !== 'true') {
            userInput.value = suggestUsername(firstInput instanceof HTMLInputElement ? firstInput.value : '', e.target.value)
          }
        }} required /></label>
        <label className="login-field">Email<input autoComplete="email" name="email" required type="email" /></label>
        <label className="login-field">Username<input autoComplete="username" name="username" onChange={(e) => markCodeManual(e.currentTarget)} required /></label>
        <label className="login-field">Organization<select name="organization" onChange={(event) => { setSignupOrganization(event.target.value); setSignupProject('') }} required value={signupOrganization}><option value="">Choose organization</option>{signupOptions?.organizations.map((organization) => <option key={organization.id} value={organization.id}>{organization.name}</option>)}</select>
        </label>
        <label className="login-field">User type<select name="role" onChange={(event) => { setSignupRole(event.target.value); setSignupProject('') }} required value={signupRole}><option value="">Choose user type</option>{signupOptions?.roles.map((role) => <option key={role.code} value={role.code}>{role.name}</option>)}</select>
        </label>
        {signupRole === 'contractor-subcontractor' && <label className="login-field">Assigned project<select name="project" onChange={(event) => setSignupProject(event.target.value)} required value={signupProject}><option value="">Choose an active project</option>{signupOptions?.projects.filter((project) => project.organization_id === signupOrganization).map((project) => <option key={project.id} value={project.id}>{project.code} · {project.name}</option>)}</select>{!signupOptions?.projects.some((project) => project.organization_id === signupOrganization) && <span className="login-footnote">Create a project first, then register its contractor account.</span>}</label>}
        <label className="login-field">Password<input autoComplete="new-password" minLength={10} name="password" required type="password" /></label>
        <label className="login-field">Confirm password<input autoComplete="new-password" name="password_confirm" required type="password" /></label>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="button-primary login-submit" disabled={busy || !signupOptions?.organizations.length || !signupOptions.roles.length} type="submit">{busy ? 'Creating account…' : 'Create account'}</button>
        {(!signupOptions?.organizations.length || !signupOptions.roles.length) && <span className="login-footnote">Registration needs an active organization and roles to be set up by an administrator.</span>}
        <button className="login-switch" onClick={() => { setSignupMode(false); setError('') }} type="button">Already have an account? Sign in</button>
      </form> : <form className="login-card" onSubmit={submit}>
        <div className="login-logo-wrap">
          <img alt="BSK City" className="login-logo-full login-logo-dark" src={bskLogoFullWhite} />
          <img alt="BSK City" className="login-logo-full login-logo-light" src={bskLogoFull} />
        </div>
        <h1>Sign in to your workspace</h1>
        <p>Use your BSK City account to access projects and operational records.</p>
        <label className="login-field">Username<input autoComplete="username" onChange={(event) => setUsername(event.target.value)} required value={username} /></label>
        <label className="login-field">Password<input autoComplete="current-password" onChange={(event) => setPassword(event.target.value)} required type="password" value={password} /></label>
        {error && <p className="login-error" role="alert">{error}</p>}{signupNotice && <p className="login-notice" role="status">{signupNotice}</p>}
        <button className="button-primary login-submit" disabled={busy} type="submit">{busy ? 'Signing in…' : 'Sign in'}</button>
        {signupOptions?.enabled && <button className="login-switch" onClick={() => { setSignupMode(true); setError(''); setSignupNotice('') }} type="button">New to BSK City? Create an account</button>}
        <span className="login-footnote">Access is controlled by your assigned organization and project roles.</span>
      </form>}
    </main>
  )
}
