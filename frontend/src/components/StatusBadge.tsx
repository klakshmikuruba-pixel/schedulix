export function StatusBadge({ value }: { value: string }) {
  const norm = value.toLowerCase();
  const styles: Record<string, string> = {
    active: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35',
    published: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35',
    validated: 'bg-indigo-500/20 text-indigo-200 border-indigo-400/40',
    optimal: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35',
    feasible: 'bg-cyan-500/15 text-cyan-300 border-cyan-400/35',
    approved: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35',
    resolved: 'bg-cyan-500/15 text-cyan-300 border-cyan-400/35',
    draft: 'bg-slate-500/15 text-slate-300 border-slate-400/30',
    pending: 'bg-amber-500/15 text-amber-300 border-amber-400/35',
    open: 'bg-rose-500/15 text-rose-300 border-rose-400/35',
    maintenance: 'bg-amber-500/15 text-amber-300 border-amber-400/35',
    inactive: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
    archived: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
    infeasible: 'bg-rose-500/15 text-rose-300 border-rose-400/35',
    rejected: 'bg-rose-500/15 text-rose-300 border-rose-400/35',
    unknown: 'bg-amber-500/15 text-amber-300 border-amber-400/35',
    model_invalid: 'bg-rose-500/15 text-rose-300 border-rose-400/35',
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
        styles[norm] ?? 'bg-slate-500/15 text-slate-300 border-slate-400/30'
      }`}
    >
      {value.replace(/_/g, ' ')}
    </span>
  );
}
