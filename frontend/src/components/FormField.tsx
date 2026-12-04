import { useId, type InputHTMLAttributes } from 'react'

type FormFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string
  hint?: string
  error?: string
  labelHidden?: boolean
}

export function FormField({
  label,
  hint,
  error,
  labelHidden = false,
  id,
  className,
  ...inputProps
}: FormFieldProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const descriptionId = `${inputId}-description`

  return (
    <div className="form-field">
      <label className={labelHidden ? 'sr-only' : 'field-label'} htmlFor={inputId}>{label}</label>
      <input
        {...inputProps}
        aria-describedby={hint || error ? descriptionId : undefined}
        aria-invalid={error ? true : undefined}
        className={`form-control${className ? ` ${className}` : ''}`}
        id={inputId}
      />
      {error ? (
        <span className="field-error" id={descriptionId} role="alert">{error}</span>
      ) : hint ? (
        <span className="field-hint" id={descriptionId}>{hint}</span>
      ) : null}
    </div>
  )
}
