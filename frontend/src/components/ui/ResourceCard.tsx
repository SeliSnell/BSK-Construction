import { StatusBadge, type StatusTone } from './StatusBadge'

type ResourceCardProps = {
  title: string
  code?: string
  metric: string
  subtitle?: string
  statusLabel?: string
  statusTone?: StatusTone
  actionLabel?: string
  onAction?: () => void
}

export function ResourceCard({
  title,
  code,
  metric,
  subtitle,
  statusLabel,
  statusTone = 'neutral',
  actionLabel,
  onAction,
}: ResourceCardProps) {
  return (
    <article className="bsk-work-card">
      <div className="bsk-work-card-top">
        <div>
          <h3 className="bsk-work-card-title">{code ? `${code} · ${title}` : title}</h3>
          {subtitle && <p className="bsk-work-card-sub">{subtitle}</p>}
        </div>
        {statusLabel && <StatusBadge label={statusLabel} tone={statusTone} />}
      </div>
      <div className="bsk-work-card-meta">
        <strong>{metric}</strong>
        {actionLabel && onAction && (
          <button
            className="button-secondary"
            onClick={onAction}
            style={{ minHeight: '36px', padding: '0 12px', fontSize: '12.5px' }}
            type="button"
          >
            {actionLabel}
          </button>
        )}
      </div>
    </article>
  )
}
