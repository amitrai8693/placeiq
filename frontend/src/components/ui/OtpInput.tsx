import React, { useEffect, useRef } from 'react';

interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  length?: number;
  disabled?: boolean;
  autoFocus?: boolean;
  error?: boolean;
  idPrefix?: string;
}

export const OtpInput: React.FC<OtpInputProps> = ({
  value,
  onChange,
  length = 6,
  disabled = false,
  autoFocus = true,
  error = false,
  idPrefix = 'otp-digit',
}) => {
  const refs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length }, (_, idx) => value[idx] || '');

  useEffect(() => {
    if (autoFocus && !disabled) {
      refs.current[0]?.focus();
    }
  }, [autoFocus, disabled]);

  const setCharAt = (idx: number, raw: string) => {
    const cleaned = raw.replace(/\D/g, '');
    if (!cleaned) {
      const next = [...digits];
      next[idx] = '';
      onChange(next.join(''));
      return;
    }

    // Handle multi-digit paste or browser/SMS autocomplete="one-time-code"
    if (cleaned.length > 1) {
      const next = [...digits];
      for (let i = 0; i < cleaned.length && idx + i < length; i += 1) {
        next[idx + i] = cleaned[i];
      }
      onChange(next.join('').slice(0, length));
      const focusIdx = Math.min(length - 1, idx + cleaned.length);
      refs.current[focusIdx]?.focus();
      return;
    }

    const next = [...digits];
    next[idx] = cleaned[0];
    onChange(next.join(''));
    if (idx < length - 1) {
      refs.current[idx + 1]?.focus();
    }
  };

  const handleKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      if (!digits[idx] && idx > 0) {
        e.preventDefault();
        const next = [...digits];
        next[idx - 1] = '';
        onChange(next.join(''));
        refs.current[idx - 1]?.focus();
      } else if (digits[idx]) {
        e.preventDefault();
        const next = [...digits];
        next[idx] = '';
        onChange(next.join(''));
      }
    } else if (e.key === 'ArrowLeft' && idx > 0) {
      e.preventDefault();
      refs.current[idx - 1]?.focus();
    } else if (e.key === 'ArrowRight' && idx < length - 1) {
      e.preventDefault();
      refs.current[idx + 1]?.focus();
    }
  };

  const handlePaste = (idx: number, e: React.ClipboardEvent<HTMLInputElement>) => {
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '');
    if (!pasted) return;
    e.preventDefault();
    setCharAt(idx, pasted);
  };

  return (
    <div className="flex items-center justify-center gap-2 sm:gap-2.5" role="group" aria-label="One-time verification code">
      {digits.map((d, idx) => (
        <input
          key={idx}
          ref={(el) => {
            refs.current[idx] = el;
          }}
          id={`${idPrefix}-${idx + 1}`}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          autoComplete={idx === 0 ? 'one-time-code' : 'off'}
          maxLength={idx === 0 ? length : 1}
          disabled={disabled}
          aria-label={`Digit ${idx + 1} of ${length}`}
          aria-invalid={error}
          value={d}
          onChange={(e) => setCharAt(idx, e.target.value)}
          onKeyDown={(e) => handleKeyDown(idx, e)}
          onPaste={(e) => handlePaste(idx, e)}
          onFocus={(e) => e.target.select()}
          className={`min-h-[48px] w-10 sm:w-12 text-center font-mono text-xl font-extrabold rounded-[14px] bg-surface text-ink nb-border nb-shadow-sm focus:bg-highlight focus:text-[#111111] focus:outline-none ${
            error ? 'border-danger' : ''
          } disabled:opacity-50`}
        />
      ))}
    </div>
  );
};
