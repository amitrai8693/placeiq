import React, { useMemo, useState } from 'react';
import { Check, Circle, Eye, EyeOff, X } from 'lucide-react';

interface PasswordPolicyInputProps {
  password: string;
  onPasswordChange: (val: string) => void;
  confirmPassword?: string;
  onConfirmPasswordChange?: (val: string) => void;
  minLength?: number;
  maxLength?: number;
  userName?: string;
  userEmail?: string;
  userRollNo?: string;
  label?: string;
  confirmLabel?: string;
  showConfirm?: boolean;
}

export interface PolicyRuleStatus {
  id: string;
  label: string;
  met: boolean;
  optional?: boolean;
}

export function passwordContainsEmail(password: string, userEmail = ''): boolean {
  const cleanEmail = userEmail.trim().toLowerCase();
  if (!password || !cleanEmail) return false;
  const pwLower = password.toLowerCase();
  if (pwLower.includes(cleanEmail)) return true;
  const emailLocal = cleanEmail.includes('@') ? cleanEmail.split('@')[0].trim() : '';
  return emailLocal.length >= 3 && pwLower.includes(emailLocal);
}

export function evaluatePasswordPolicy(
  password: string,
  {
    minLength = 8,
    maxLength = 64,
    userEmail = '',
  }: { minLength?: number; maxLength?: number; userName?: string; userEmail?: string; userRollNo?: string } = {}
): PolicyRuleStatus[] {
  const _ = { maxLength, userEmail };
  void _;

  return [
    { id: 'len', label: `Minimum ${minLength} characters`, met: password.length >= minLength },
    { id: 'upper', label: 'One uppercase letter', met: /[A-Z]/.test(password) },
    { id: 'lower', label: 'One lowercase letter', met: /[a-z]/.test(password) },
    { id: 'num', label: 'One number', met: /[0-9]/.test(password) },
    { id: 'space', label: 'No spaces', met: password.length > 0 && !/\s/.test(password) },
    {
      id: 'spec',
      label: 'Special character (optional)',
      met: /[^A-Za-z0-9\s]/.test(password),
      optional: true,
    },
  ];
}

export function validatePasswordSubmission(
  password: string,
  confirmPassword: string,
  {
    minLength = 8,
    maxLength = 64,
    userEmail = '',
  }: { minLength?: number; maxLength?: number; userEmail?: string } = {}
): string | null {
  if (!password || password.length < minLength) {
    return `Password must be at least ${minLength} characters long.`;
  }
  if (password.length > maxLength) {
    return `Password must be at most ${maxLength} characters long.`;
  }
  if (/\s/.test(password)) {
    return 'Password must not contain spaces.';
  }
  if (!/[A-Z]/.test(password)) {
    return 'Password must include at least one uppercase letter (A-Z).';
  }
  if (!/[a-z]/.test(password)) {
    return 'Password must include at least one lowercase letter (a-z).';
  }
  if (!/[0-9]/.test(password)) {
    return 'Password must include at least one number (0-9).';
  }
  if (passwordContainsEmail(password, userEmail)) {
    return 'Password must not contain your email address.';
  }
  if (password !== confirmPassword) {
    return 'Passwords do not match.';
  }
  return null;
}

export const PasswordPolicyInput: React.FC<PasswordPolicyInputProps> = ({
  password,
  onPasswordChange,
  confirmPassword = '',
  onConfirmPasswordChange,
  minLength = 8,
  maxLength = 64,
  userName = '',
  userEmail = '',
  userRollNo = '',
  label = 'Password',
  confirmLabel = 'Confirm Password',
  showConfirm = true,
}) => {
  const [showPw, setShowPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);

  const rules = useMemo(
    () => evaluatePasswordPolicy(password, { minLength, maxLength, userName, userEmail, userRollNo }),
    [password, minLength, maxLength, userName, userEmail, userRollNo]
  );

  const tooLong = password.length > maxLength;
  const hasEmail = passwordContainsEmail(password, userEmail);
  const requiredRules = rules.filter((r) => !r.optional);
  const requiredMet = requiredRules.filter((r) => r.met).length;
  const allRequiredMet = requiredMet === requiredRules.length && !tooLong && !hasEmail;
  const hasSpecial = Boolean(rules.find((r) => r.id === 'spec')?.met);

  const pct = !password
    ? 0
    : allRequiredMet
    ? hasSpecial && password.length >= 10
      ? 100
      : hasSpecial || password.length >= 12
      ? 90
      : 78
    : Math.round((requiredMet / requiredRules.length) * 65);

  const strengthLabel = !password
    ? 'Enter password'
    : !allRequiredMet
    ? requiredMet <= 2
      ? 'Weak'
      : 'Fair'
    : hasSpecial && password.length >= 10
    ? 'Strong'
    : 'Good';

  const strengthColor = !allRequiredMet
    ? requiredMet <= 2
      ? 'bg-danger'
      : 'bg-warning'
    : 'bg-success';

  const confirmMismatch = showConfirm && confirmPassword.length > 0 && password !== confirmPassword;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1.5 w-full">
        <label htmlFor="policy-password-input" className="font-display font-bold text-sm text-ink">
          {label}
        </label>
        <div className="relative">
          <input
            id="policy-password-input"
            type={showPw ? 'text' : 'password'}
            value={password}
            onChange={(e) => onPasswordChange(e.target.value)}
            className="min-h-[44px] w-full rounded-[14px] bg-surface pl-3.5 pr-11 py-2 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted focus:outline-none"
            placeholder={`${minLength}–${maxLength} characters`}
          />
          <button
            type="button"
            onClick={() => setShowPw((s) => !s)}
            aria-label={showPw ? 'Hide password' : 'Show password'}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted hover:text-ink"
          >
            {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        </div>
        {tooLong && (
          <span className="text-xs font-semibold text-danger">
            Password must be at most {maxLength} characters long.
          </span>
        )}
        {hasEmail && (
          <span className="text-xs font-semibold text-danger">
            Password must not contain your email address.
          </span>
        )}
      </div>

      {/* Live Strength Meter + Rule Checklist */}
      <div className="p-3 rounded-[12px] bg-surface-warm nb-border flex flex-col gap-2">
        <div className="flex items-center justify-between text-xs font-display font-bold">
          <span>Password Strength</span>
          <span>{strengthLabel}</span>
        </div>
        <div className="h-2 w-full rounded-full bg-surface nb-border overflow-hidden">
          <div className={`h-full transition-all duration-200 ${strengthColor}`} style={{ width: `${pct}%` }} />
        </div>
        <ul className="grid grid-cols-1 gap-1 pt-1 text-xs">
          {rules.map((r) => (
            <li
              key={r.id}
              className={`flex items-center gap-1.5 font-medium ${r.met ? 'text-success font-bold' : 'text-muted'}`}
            >
              {r.met ? (
                <Check className="w-3.5 h-3.5 shrink-0 text-success" />
              ) : r.optional ? (
                <Circle className="w-3.5 h-3.5 shrink-0 text-muted" />
              ) : (
                <X className="w-3.5 h-3.5 shrink-0" />
              )}
              <span>{r.label}</span>
            </li>
          ))}
        </ul>
      </div>

      {showConfirm && onConfirmPasswordChange && (
        <div className="flex flex-col gap-1.5 w-full">
          <label htmlFor="policy-confirm-password-input" className="font-display font-bold text-sm text-ink">
            {confirmLabel}
          </label>
          <div className="relative">
            <input
              id="policy-confirm-password-input"
              type={showConfirmPw ? 'text' : 'password'}
              value={confirmPassword}
              onChange={(e) => onConfirmPasswordChange(e.target.value)}
              className={`min-h-[44px] w-full rounded-[14px] bg-surface pl-3.5 pr-11 py-2 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted focus:outline-none ${
                confirmMismatch ? 'border-danger' : ''
              }`}
              placeholder="Re-enter password"
            />
            <button
              type="button"
              onClick={() => setShowConfirmPw((s) => !s)}
              aria-label={showConfirmPw ? 'Hide confirm password' : 'Show confirm password'}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted hover:text-ink"
            >
              {showConfirmPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
          {confirmMismatch && (
            <span className="text-xs font-semibold text-danger">Passwords do not match.</span>
          )}
        </div>
      )}
    </div>
  );
};
