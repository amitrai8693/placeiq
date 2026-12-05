import React, { useMemo, useState } from 'react';
import { Check, Eye, EyeOff, X } from 'lucide-react';

interface PasswordPolicyInputProps {
  password: string;
  onPasswordChange: (val: string) => void;
  confirmPassword?: string;
  onConfirmPasswordChange?: (val: string) => void;
  minLength?: number;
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
}

export function evaluatePasswordPolicy(
  password: string,
  {
    minLength = 10,
    userName = '',
    userEmail = '',
    userRollNo = '',
  }: { minLength?: number; userName?: string; userEmail?: string; userRollNo?: string } = {}
): PolicyRuleStatus[] {
  const pwLower = password.toLowerCase();
  const nameTokens = userName
    .split(/[^a-zA-Z0-9]+/)
    .map((t) => t.trim().toLowerCase())
    .filter((t) => t.length >= 3);
  const emailLocal = userEmail.includes('@') ? userEmail.split('@')[0].trim().toLowerCase() : '';
  const rollClean = userRollNo.trim().toLowerCase();

  const containsPersonal =
    password.length > 0 &&
    (nameTokens.some((tok) => pwLower.includes(tok)) ||
      (emailLocal.length >= 3 && pwLower.includes(emailLocal)) ||
      (rollClean.length >= 2 && pwLower.includes(rollClean)));

  return [
    { id: 'len', label: `At least ${minLength} characters`, met: password.length >= minLength },
    { id: 'upper', label: 'At least 1 uppercase letter (A–Z)', met: /[A-Z]/.test(password) },
    { id: 'lower', label: 'At least 1 lowercase letter (a–z)', met: /[a-z]/.test(password) },
    { id: 'num', label: 'At least 1 number (0–9)', met: /[0-9]/.test(password) },
    { id: 'spec', label: 'At least 1 special character (!@#$...)', met: /[^A-Za-z0-9\s]/.test(password) },
    { id: 'space', label: 'No spaces', met: password.length > 0 && !/\s/.test(password) },
    {
      id: 'personal',
      label: 'Does not contain your name, Gmail username, or roll number',
      met: password.length > 0 && !containsPersonal,
    },
  ];
}

export const PasswordPolicyInput: React.FC<PasswordPolicyInputProps> = ({
  password,
  onPasswordChange,
  confirmPassword = '',
  onConfirmPasswordChange,
  minLength = 10,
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
    () => evaluatePasswordPolicy(password, { minLength, userName, userEmail, userRollNo }),
    [password, minLength, userName, userEmail, userRollNo]
  );

  const metCount = rules.filter((r) => r.met).length;
  const pct = Math.round((metCount / rules.length) * 100);
  const strengthLabel =
    !password ? 'Enter password' : metCount <= 3 ? 'Weak' : metCount <= 5 ? 'Fair' : metCount === 6 ? 'Good' : 'Strong';
  const strengthColor =
    metCount <= 3 ? 'bg-danger' : metCount <= 5 ? 'bg-warning' : 'bg-success';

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
            minLength={minLength}
            required
            className="min-h-[44px] w-full rounded-[14px] bg-surface pl-3.5 pr-11 py-2 text-sm text-ink nb-border nb-shadow-sm placeholder:text-muted focus:outline-none"
            placeholder={`Minimum ${minLength} characters`}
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
              {r.met ? <Check className="w-3.5 h-3.5 shrink-0 text-success" /> : <X className="w-3.5 h-3.5 shrink-0" />}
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
              minLength={minLength}
              required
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
