import React from 'react';
import { Check } from 'lucide-react';

export interface StepItem {
  id: string;
  label: string;
  status: 'completed' | 'current' | 'upcoming' | 'rejected';
}

export const Stepper: React.FC<{ steps: StepItem[] }> = ({ steps }) => {
  return (
    <ol className="flex flex-wrap items-center gap-2 sm:gap-3">
      {steps.map((step, idx) => {
        const isDone = step.status === 'completed';
        const isCurrent = step.status === 'current';
        const isRejected = step.status === 'rejected';

        const circleClass = isDone
          ? 'bg-[#DCFCE7] text-[#14532D]'
          : isCurrent
          ? 'bg-highlight text-[#111111]'
          : isRejected
          ? 'bg-[#FEE2E2] text-[#7F1D1D]'
          : 'bg-surface-warm text-muted';

        return (
          <li key={step.id} className="flex items-center gap-2">
            <div
              className={`w-7 h-7 rounded-full nb-border flex items-center justify-center text-xs font-display font-extrabold ${circleClass}`}
            >
              {isDone ? <Check className="w-3.5 h-3.5" /> : idx + 1}
            </div>
            <span
              className={`text-xs font-display font-bold ${
                isCurrent || isDone ? 'text-ink' : 'text-muted'
              }`}
            >
              {step.label}
            </span>
            {idx < steps.length - 1 && (
              <span className="hidden sm:inline-block w-5 h-[2px] bg-ink/30 mx-1" aria-hidden="true" />
            )}
          </li>
        );
      })}
    </ol>
  );
};
