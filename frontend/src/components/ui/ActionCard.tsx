import type { ReactNode } from 'react'
import { Icon, type IconName } from '../Icon'

type ActionCardProps = {
  icon: IconName
  title: string
  description: string
  badge?: ReactNode
  primary?: boolean
  disabled?: boolean
  onClick: () => void
}

export function ActionCard({
  icon,
  title,
  description,
  badge,
  primary = false,
  disabled = false,
  onClick,
}: ActionCardProps) {
  return (
    <button
      className={`bsk-action-card${primary ? ' bsk-action-card--primary' : ''}`}
      disabled={disabled}
      onClick={onClick}
      type="button"
    >
      <span className="bsk-action-card-icon">
        <Icon name={icon} size={20} />
      </span>
      <span className="bsk-action-card-copy">
        <strong>{title}</strong>
        <span>{description}</span>
      </span>
      {badge}
      <Icon className="bsk-action-card-chevron" name="chevron-right" size={18} />
    </button>
  )
}
