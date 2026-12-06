import React, { useState } from 'react';
import { ExternalLink, ShieldCheck, Clock, User } from 'lucide-react';
import { Badge } from '../ui';

export const NOT_PUBLICLY_AVAILABLE = 'Not Publicly Available';

interface AlumniPhotoProps {
  src?: string | null;
  alt: string;
  sizeClass?: string;
}

export const AlumniPhoto: React.FC<AlumniPhotoProps> = ({
  src,
  alt,
  sizeClass = 'w-16 h-16',
}) => {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        title="Official photo not publicly available"
        className={`${sizeClass} rounded-[14px] bg-surface-warm text-muted flex flex-col items-center justify-center nb-border shrink-0 p-1 text-center`}
      >
        <User className="w-5 h-5 mb-0.5" />
        <span className="text-[9px] font-bold leading-tight">No Photo</span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      loading="lazy"
      onError={() => setFailed(true)}
      className={`${sizeClass} rounded-[14px] object-cover object-top nb-border nb-shadow-sm shrink-0 bg-surface-warm`}
    />
  );
};

export function formatDisplayValue(val: string | number | null | undefined, suffix = ''): string {
  if (val === null || val === undefined || val === '') {
    return NOT_PUBLICLY_AVAILABLE;
  }
  return suffix ? `${val}${suffix}` : String(val);
}

interface SourceAttributionProps {
  sourceUrl: string;
  sourceTitle: string;
  verificationStatus?: string;
  updatedAt?: string | null;
  compact?: boolean;
}

export const SourceAttribution: React.FC<SourceAttributionProps> = ({
  sourceUrl,
  sourceTitle,
  verificationStatus = 'verified',
  updatedAt,
  compact = false,
}) => {
  const statusVariant =
    verificationStatus === 'verified'
      ? 'success'
      : verificationStatus === 'pending_review'
      ? 'warning'
      : 'danger';

  const statusLabel =
    verificationStatus === 'verified'
      ? 'Verified Official'
      : verificationStatus === 'pending_review'
      ? 'Pending Review'
      : 'Rejected';

  const dateText = updatedAt ? new Date(updatedAt).toLocaleDateString() : null;

  return (
    <div className={`flex flex-wrap items-center gap-2 ${compact ? 'text-[11px]' : 'text-xs'}`}>
      <Badge variant={statusVariant}>
        <ShieldCheck className="w-3 h-3" />
        {statusLabel}
      </Badge>
      {sourceUrl && (
        <a
          href={sourceUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 font-semibold text-accent hover:underline"
          title={sourceTitle}
        >
          <span className="truncate max-w-[220px]">{sourceTitle || 'Official Source'}</span>
          <ExternalLink className="w-3 h-3 shrink-0" />
        </a>
      )}
      {dateText && !compact && (
        <span className="inline-flex items-center gap-1 text-muted">
          <Clock className="w-3 h-3" />
          Updated {dateText}
        </span>
      )}
    </div>
  );
};
