import { useState } from 'react'
import { Icon } from '../Icon'
import { ThemeToggle } from '../ThemeToggle'
import { StatusBadge } from '../ui/StatusBadge'

type UserMenuProps = {
  displayName: string
  username: string
  roleLabel: string
  organizationName: string
  onSignOut: () => void
}

export function UserMenu({
  displayName,
  username,
  roleLabel,
  organizationName,
  onSignOut,
}: UserMenuProps) {
  const [open, setOpen] = useState(false)
  const initial = (displayName || username).slice(0, 1).toUpperCase()

  return (
    <div className="bsk-popover-anchor">
      <button
        aria-expanded={open}
        aria-label="Account menu"
        className="bsk-icon-btn"
        onClick={() => setOpen((prev) => !prev)}
        style={{ width: 'auto', padding: '0 10px', gap: '8px' }}
        type="button"
      >
        <span
          style={{
            width: '24px',
            height: '24px',
            borderRadius: '999px',
            background: 'var(--bsk-navy)',
            color: '#ffffff',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '12px',
            fontWeight: 700,
          }}
        >
          {initial}
        </span>
        <span className="today-date" style={{ fontSize: '13px', fontWeight: 600 }}>{username}</span>
        <Icon name="chevron-down" size={14} />
      </button>

      {open && (
        <div className="bsk-popover" role="dialog" aria-label="User account">
          <div className="bsk-popover-head">
            <div>
              <strong style={{ display: 'block' }}>{displayName || username}</strong>
              <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{roleLabel}</span>
            </div>
            <StatusBadge label="Active" tone="success" />
          </div>
          <p style={{ margin: '0 0 12px', fontSize: '12.5px', color: 'var(--text-secondary)' }}>
            Workspace: <strong>{organizationName}</strong>
          </p>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', paddingTop: '10px', borderTop: '1px solid var(--line-soft)' }}>
            <ThemeToggle />
            <button
              className="button-secondary"
              onClick={() => {
                setOpen(false)
                onSignOut()
              }}
              type="button"
            >
              Sign out
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
