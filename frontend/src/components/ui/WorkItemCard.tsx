import { StatusBadge, type StatusTone } from './StatusBadge'

type WorkItemCardProps = {
  title: string
  subtitle: string
  statusLabel: string
  statusTone?: StatusTone
  metaLeft?: string
  actionLabel?: string
  onAction?: () => void
}

export function WorkItemCard({
  title,
  subtitle,
  statusLabel,
  statusTone = 'neutral',
  metaLeft,
  actionLabel = 'Open',
  onAction,
}: WorkItemCardProps) {
  return (
    <article className="bsk-work-card">
      <div className="bsk-work-card-top">
        <div style={{ minWidth: 0 }}>
          <h3 className="bsk-work-card-title">{title}</h3>
          <p className="bsk-work-card-sub">{subtitle}</p>
        </div>
        <StatusBadge label={statusLabel} tone={statusTone} />
      </div>
      <div className="bsk-work-card-meta">
        <span>{metaLeft ?? ''}</span>
        {onAction && (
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
