import type { ReactNode } from 'react'

export type StatusTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'navy'

type StatusBadgeProps = {
  label: ReactNode
  tone?: StatusTone
  className?: string
}

export function StatusBadge({ label, tone = 'neutral', className }: StatusBadgeProps) {
  return (
    <span className={`bsk-badge bsk-badge--${tone}${className ? ` ${className}` : ''}`}>
      {label}
    </span>
  )
}
