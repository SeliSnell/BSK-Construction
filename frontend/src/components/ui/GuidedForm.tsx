import type { ReactNode } from 'react'

export type GuidedStep = {
  id: string
  label: string
}

type GuidedFormProps = {
  title: string
  subtitle?: string
  steps: GuidedStep[]
  currentStepIndex: number
  onStepChange?: (index: number) => void
  onBack?: () => void
  onNext?: () => void
  onSubmit?: () => void
  onCancel?: () => void
  busy?: boolean
  error?: string
  submitLabel?: string
  children: ReactNode
}

export function GuidedForm({
  title,
  subtitle,
  steps,
  currentStepIndex,
  onStepChange,
  onBack,
  onNext,
  onSubmit,
  onCancel,
  busy = false,
  error,
  submitLabel = 'Submit',
  children,
}: GuidedFormProps) {
  const isFirst = currentStepIndex === 0
  const isLast = currentStepIndex >= steps.length - 1

  return (
    <section className="bsk-guided-form">
      <div className="bsk-guided-steps">
        <div>
          <span className="bsk-home-eyebrow">
            Step {currentStepIndex + 1} of {steps.length}
          </span>
          <h2 style={{ margin: '4px 0 2px', fontSize: '18px' }}>{title}</h2>
          {subtitle && <p style={{ margin: 0, fontSize: '13px', color: 'var(--text-secondary)' }}>{subtitle}</p>}
        </div>
        {onCancel && (
          <button className="button-secondary" onClick={onCancel} type="button">
            Close
          </button>
        )}
      </div>

      <div className="bsk-guided-step-pills" aria-label="Form steps">
        {steps.map((step, index) => {
          const stateClass =
            index === currentStepIndex
              ? ' is-active'
              : index < currentStepIndex
                ? ' is-done'
                : ''
          return (
            <button
              className={`bsk-guided-step-pill${stateClass}`}
              disabled={!onStepChange}
              key={step.id}
              onClick={() => onStepChange?.(index)}
              style={{ border: 'none', cursor: onStepChange ? 'pointer' : 'default' }}
              type="button"
            >
              {index + 1}. {step.label}
            </button>
          )
        })}
      </div>

      {error && (
        <div className="api-alert" role="alert">
          {error}
        </div>
      )}

      <div>{children}</div>

      <div className="bsk-guided-actions">
        <div>
          {!isFirst && onBack && (
            <button className="button-secondary" disabled={busy} onClick={onBack} type="button">
              Back
            </button>
          )}
        </div>
        <div style={{ display: 'flex', gap: '8px' }}>
          {!isLast && onNext && (
            <button className="button-primary" disabled={busy} onClick={onNext} type="button">
              Continue
            </button>
          )}
          {isLast && onSubmit && (
            <button className="button-primary" disabled={busy} onClick={onSubmit} type="button">
              {busy ? 'Submitting…' : submitLabel}
            </button>
          )}
        </div>
      </div>
    </section>
  )
}
