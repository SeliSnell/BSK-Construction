import { BottomSheet } from './BottomSheet'

type ConfirmationDialogProps = {
  open: boolean
  title: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  danger?: boolean
  busy?: boolean
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmationDialog({
  open,
  title,
  message,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmationDialogProps) {
  return (
    <BottomSheet open={open} title={title} onClose={onCancel}>
      <p style={{ margin: 0, fontSize: '14px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
        {message}
      </p>
      <div className="bsk-confirm-actions">
        <button className="button-secondary" disabled={busy} onClick={onCancel} type="button">
          {cancelLabel}
        </button>
        <button
          className={danger ? 'button-danger' : 'button-primary'}
          disabled={busy}
          onClick={onConfirm}
          type="button"
        >
          {busy ? 'Working…' : confirmLabel}
        </button>
      </div>
    </BottomSheet>
  )
}
