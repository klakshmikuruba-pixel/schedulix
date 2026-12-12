import { Loader2 } from 'lucide-react';
import React from 'react';

export function LoadingSpinner({ label = 'Loading...' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center py-12 text-slate-300 gap-2.5">
      <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="sx-glass rounded-2xl border border-dashed border-indigo-400/30 p-10 text-center">
      {icon && (
        <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 text-cyan-300">
          {icon}
        </div>
      )}
      <h2 className="text-base font-semibold text-white">{title}</h2>
      <p className="mx-auto mt-1 max-w-md text-sm text-slate-400">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
