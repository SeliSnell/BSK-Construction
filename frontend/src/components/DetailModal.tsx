import { useEffect, type ReactNode } from 'react'
import { Icon } from './Icon'

export type DetailField = {
  label: string
  value: ReactNode
}

type DetailModalProps = {
  open: boolean
  eyebrow?: string
  title: string
  subtitle?: string
  fields: DetailField[]
  description?: string
  actions?: ReactNode
  onClose: () => void
}

export function DetailModal({
  open,
  eyebrow,
  title,
  subtitle,
  fields,
  description,
  actions,
  onClose,
}: DetailModalProps) {
  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null

  return (
    <div
      className="detail-modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        aria-labelledby="detail-modal-title"
        aria-modal="true"
        className="detail-modal"
        role="dialog"
      >
        <div className="detail-modal-header">
          <div>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            <h2 id="detail-modal-title">{title}</h2>
            {subtitle && <p className="detail-modal-subtitle">{subtitle}</p>}
          </div>
          <button
            aria-label="Close details"
            className="icon-button"
            onClick={onClose}
            type="button"
          >
            <Icon name="close" size={18} />
          </button>
        </div>

        <div className="detail-modal-body">
          <div className="project-facts">
            {fields.map((field) => (
              <span key={field.label}>
                <small>{field.label}</small>
                {field.value}
              </span>
            ))}
          </div>
          {description !== undefined && (
            <div className="detail-modal-description">
              <small>Description</small>
              <p>{description || 'No description provided.'}</p>
            </div>
          )}
        </div>

        <div className="detail-modal-footer">
          {actions}
          <button className="button-secondary" onClick={onClose} type="button">
            Close
          </button>
        </div>
      </div>
    </div>
  )
}
