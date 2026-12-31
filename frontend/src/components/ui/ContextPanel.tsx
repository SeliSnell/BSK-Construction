import type { ReactNode } from 'react'

type ContextPanelProps = {
  eyebrow?: string
  title: string
  subtitle?: string
  actions?: ReactNode
  children: ReactNode
}

export function ContextPanel({
  eyebrow,
  title,
  subtitle,
  actions,
  children,
}: ContextPanelProps) {
  return (
    <section className="bsk-section-card">
      <div className="bsk-section-head">
        <div>
          {eyebrow && <span className="bsk-home-eyebrow">{eyebrow}</span>}
          <h2 style={{ marginTop: eyebrow ? '4px' : 0 }}>{title}</h2>
          {subtitle && <p style={{ margin: '3px 0 0', fontSize: '13px', color: 'var(--text-secondary)' }}>{subtitle}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  )
}
