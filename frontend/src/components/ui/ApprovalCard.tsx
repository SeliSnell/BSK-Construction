import { StatusBadge, type StatusTone } from './StatusBadge'

type ApprovalCardProps = {
  eyebrow: string
  title: string
  statusLabel: string
  statusTone?: StatusTone
  summary: string
  commentValue: string
  onCommentChange: (value: string) => void
  onApprove: () => void
  onReturn: () => void
  approveLabel?: string
  returnLabel?: string
  busy?: boolean
}

export function ApprovalCard({
  eyebrow,
  title,
  statusLabel,
  statusTone = 'warning',
  summary,
  commentValue,
  onCommentChange,
  onApprove,
  onReturn,
  approveLabel = 'Approve request',
  returnLabel = 'Return request',
  busy = false,
}: ApprovalCardProps) {
  return (
    <article className="governance-record">
      <div className="governance-record-heading">
        <div>
          <span className="eyebrow">{eyebrow}</span>
          <h3>{title}</h3>
        </div>
        <StatusBadge label={statusLabel} tone={statusTone} />
      </div>
      <p>{summary}</p>
      <label className="approval-review-note">
        Review comment
        <input
          onChange={(event) => onCommentChange(event.target.value)}
          placeholder="Optional comment; required for a useful return"
          value={commentValue}
        />
      </label>
      <div className="governance-record-actions">
        <button
          className="button-primary"
          disabled={busy}
          onClick={onApprove}
          style={{ minHeight: '44px' }}
          type="button"
        >
          {approveLabel}
        </button>
        <button
          className="button-secondary"
          disabled={busy}
          onClick={onReturn}
          style={{ minHeight: '44px' }}
          type="button"
        >
          {returnLabel}
        </button>
      </div>
    </article>
  )
}
