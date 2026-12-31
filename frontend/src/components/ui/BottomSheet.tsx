import { useEffect, useId, type ReactNode } from 'react'
import { Icon } from '../Icon'

type BottomSheetProps = {
  open: boolean
  title: string
  subtitle?: string
  onClose: () => void
  children: ReactNode
}

export function BottomSheet({ open, title, subtitle, onClose, children }: BottomSheetProps) {
  const titleId = useId()

  useEffect(() => {
    if (!open) return
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [open, onClose])

  if (!open) return null

  return (
    <div
      className="bsk-sheet-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
      role="presentation"
    >
      <div
        aria-labelledby={titleId}
        aria-modal="true"
        className="bsk-sheet"
        role="dialog"
      >
        <div className="bsk-sheet-handle" />
        <div className="bsk-sheet-header">
          <div>
            <h2 id={titleId}>{title}</h2>
            {subtitle && <p>{subtitle}</p>}
          </div>
          <button
            aria-label={`Close ${title}`}
            className="bsk-icon-btn"
            onClick={onClose}
            type="button"
          >
            <Icon name="close" size={18} />
          </button>
        </div>
        <div className="bsk-sheet-body">{children}</div>
      </div>
    </div>
  )
}
