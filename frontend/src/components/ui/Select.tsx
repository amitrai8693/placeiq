import React from 'react';

export interface SelectOption {
  value: string;
  label: string;
}

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  options: SelectOption[];
  error?: string;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ label, options, error, id, className = '', ...rest }, ref) => {
    const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);
    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label htmlFor={selectId} className="font-display font-bold text-sm text-ink">
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={`min-h-[44px] w-full rounded-[14px] bg-surface px-3.5 py-2 text-sm text-ink nb-border nb-shadow-sm cursor-pointer ${
            error ? 'border-danger' : ''
          } ${className}`}
          {...rest}
        >
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        {error && <span className="text-xs font-semibold text-danger">{error}</span>}
      </div>
    );
  }
);
Select.displayName = 'Select';
