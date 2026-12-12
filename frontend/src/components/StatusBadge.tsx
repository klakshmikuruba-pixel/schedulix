export function StatusBadge({ value }: { value: string }) {
  const norm = value.toLowerCase();
  const styles: Record<string, string> = {
    active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    published: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    validated: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    optimal: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    feasible: 'bg-sky-50 text-sky-700 border-sky-200',
    approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    draft: 'bg-slate-100 text-slate-700 border-slate-200',
    pending: 'bg-amber-50 text-amber-700 border-amber-200',
    open: 'bg-rose-50 text-rose-700 border-rose-200',
    maintenance: 'bg-amber-50 text-amber-700 border-amber-200',
    inactive: 'bg-slate-100 text-slate-600 border-slate-200',
    archived: 'bg-slate-100 text-slate-600 border-slate-200',
    infeasible: 'bg-rose-50 text-rose-700 border-rose-200',
    rejected: 'bg-rose-50 text-rose-700 border-rose-200',
    unknown: 'bg-amber-50 text-amber-700 border-amber-200',
    model_invalid: 'bg-rose-50 text-rose-700 border-rose-200',
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
        styles[norm] ?? 'bg-slate-100 text-slate-700 border-slate-200'
      }`}
    >
      {value.replace(/_/g, ' ')}
    </span>
  );
}
