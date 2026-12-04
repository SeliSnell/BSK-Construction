import { Icon, type IconName } from './Icon'

type EmptyStateProps = {
  icon?: IconName
  title: string
  description: string
}

export function EmptyState({ icon = 'documents', title, description }: EmptyStateProps) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon"><Icon name={icon} size={20} /></div>
      <strong>{title}</strong>
      <span>{description}</span>
    </div>
  )
}

type LoadingStateProps = {
  label?: string
}

export function LoadingState({ label = 'Loading content' }: LoadingStateProps) {
  return (
    <div aria-busy="true" aria-label={label} className="loading-state" role="status">
      <span className="loading-skeleton loading-title" />
      <span className="loading-skeleton loading-line" />
      <span className="loading-skeleton loading-line short" />
    </div>
  )
}
