type ProgressIndicatorProps = {
  label: string
  percent: number
  variant?: 'default' | 'verified' | 'info'
  sublabel?: string
}

export function ProgressIndicator({
  label,
  percent,
  variant = 'default',
  sublabel,
}: ProgressIndicatorProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(percent)))
  const fillClass =
    variant === 'verified'
      ? 'bsk-progress-fill bsk-progress-fill--verified'
      : variant === 'info'
        ? 'bsk-progress-fill bsk-progress-fill--info'
        : 'bsk-progress-fill'

  return (
    <div className="bsk-progress">
      <div className="bsk-progress-head">
        <span>{label}{sublabel ? ` · ${sublabel}` : ''}</span>
        <strong>{clamped}%</strong>
      </div>
      <div
        aria-label={label}
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={clamped}
        className="bsk-progress-track"
        role="progressbar"
      >
        <div className={fillClass} style={{ width: `${clamped}%` }} />
      </div>
    </div>
  )
}
