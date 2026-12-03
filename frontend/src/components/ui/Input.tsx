import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, helperText, id, className = '', ...rest }, ref) => {
    const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label htmlFor={inputId} className="font-display font-bold text-sm text-ink">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={inputId}
          className={`min-h-[44px] w-full rounded-[14px] bg-surface px-3.5 py-2 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted focus:bg-surface ${
            error ? 'border-danger' : ''
          } ${className}`}
          aria-invalid={Boolean(error)}
          {...rest}
        />
        {error && <span className="text-xs font-semibold text-danger">{error}</span>}
        {!error && helperText && <span className="text-xs text-muted">{helperText}</span>}
      </div>
    );
  }
);
Input.displayName = 'Input';

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ label, error, helperText, id, className = '', ...rest }, ref) => {
    const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label htmlFor={inputId} className="font-display font-bold text-sm text-ink">
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          id={inputId}
          className={`min-h-[96px] w-full rounded-[14px] bg-surface px-3.5 py-2.5 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted ${
            error ? 'border-danger' : ''
          } ${className}`}
          aria-invalid={Boolean(error)}
          {...rest}
        />
        {error && <span className="text-xs font-semibold text-danger">{error}</span>}
        {!error && helperText && <span className="text-xs text-muted">{helperText}</span>}
      </div>
    );
  }
);
Textarea.displayName = 'Textarea';
