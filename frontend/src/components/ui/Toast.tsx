import React from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

export type ToastVariant = 'info' | 'success' | 'warning' | 'error';

export interface ToastItem {
  id: string;
  title?: string;
  message: string;
  variant: ToastVariant;
}

const VARIANT_STYLES: Record<ToastVariant, { bg: string; icon: React.ReactNode }> = {
  info: { bg: 'bg-surface text-ink', icon: <Info className="w-5 h-5 text-accent shrink-0" /> },
  success: {
    bg: 'bg-[#DCFCE7] text-[#14532D]',
    icon: <CheckCircle2 className="w-5 h-5 text-[#15803D] shrink-0" />,
  },
  warning: {
    bg: 'bg-highlight text-[#111111]',
    icon: <AlertTriangle className="w-5 h-5 text-[#B45309] shrink-0" />,
  },
  error: {
    bg: 'bg-[#FEE2E2] text-[#7F1D1D]',
    icon: <XCircle className="w-5 h-5 text-[#B91C1C] shrink-0" />,
  },
};

export const ToastContainer: React.FC<{
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}> = ({ toasts, onDismiss }) => {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-[60] flex flex-col gap-3 max-w-sm w-[calc(100%-2rem)]"
    >
      {toasts.map((t) => {
        const style = VARIANT_STYLES[t.variant];
        return (
          <div
            key={t.id}
            role="status"
            className={`flex items-start gap-3 p-4 rounded-card nb-border nb-shadow-md ${style.bg}`}
          >
            {style.icon}
            <div className="flex-1 min-w-0">
              {t.title && <div className="font-display font-bold text-sm">{t.title}</div>}
              <div className="text-sm font-medium break-words">{t.message}</div>
            </div>
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              aria-label="Dismiss notification"
              className="p-1 rounded-lg hover:bg-black/10"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
