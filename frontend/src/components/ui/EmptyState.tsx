import React from 'react';
import { Inbox } from 'lucide-react';
import { Card } from './Card';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  action,
  icon,
}) => {
  return (
    <Card warm className="flex flex-col items-center text-center py-10 px-6 gap-3">
      <div className="w-12 h-12 rounded-[14px] bg-surface nb-border nb-shadow-sm flex items-center justify-center">
        {icon || <Inbox className="w-6 h-6 text-ink" />}
      </div>
      <h3 className="font-display font-extrabold text-lg">{title}</h3>
      <p className="text-sm text-muted max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </Card>
  );
};
