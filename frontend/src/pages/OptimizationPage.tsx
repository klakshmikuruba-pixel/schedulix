import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckCircle2, Play, Sparkles } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { OptimizationResult, Timetable } from '../types';
import { useToast } from '../contexts/ToastContext';
import { LoadingSpinner } from '../components/StateFeedback';

export function OptimizationPage(): React.ReactElement {
  const { notify } = useToast();
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [selectedTimetableId, setSelectedTimetableId] = useState<number>(0);
  const [timeLimit, setTimeLimit] = useState<number>(20);
  const [applyImmediately, setApplyImmediately] = useState<boolean>(true);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<OptimizationResult | null>(null);

  useEffect(() => {
    schedulixApi
      .getTimetables()
      .then((tt) => {
        setTimetables(tt);
        const pref = tt.find((x) => x.status === 'published') || tt.find((x) => x.status === 'validated') || tt[0];
        if (pref) setSelectedTimetableId(pref.id);
      })
      .catch((err) => notify('error', 'Failed to load timetables', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTimetableId) return;
    setRunning(true);
    try {
      const res = await schedulixApi.runOptimization({
        timetable_id: selectedTimetableId,
        time_limit_seconds: timeLimit,
        apply_immediately: applyImmediately,
      });
      setResult(res);
      const refreshed = await schedulixApi.getTimetables();
      setTimetables(refreshed);
      notify(
        'success',
        `Optimization ${res.solver_status}`,
        `Quality score: ${res.before.quality_score} → ${res.after.quality_score}`
      );
    } catch (err) {
      notify('error', 'Optimization failed', extractApiError(err).message);
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading soft-constraint optimizer..." />;

  const comparisonData = result
    ? [
        { metric: 'Overall Quality', Before: result.before.quality_score, After: result.after.quality_score },
        { metric: 'Student Gap Score', Before: result.before.student_gap_score, After: result.after.student_gap_score },
        { metric: 'Faculty Workload', Before: result.before.faculty_workload_score, After: result.after.faculty_workload_score },
        { metric: 'Room Utilization', Before: result.before.room_utilization_score, After: result.after.room_utilization_score },
        { metric: 'Weekly Spread', Before: result.before.schedule_distribution_score, After: result.after.schedule_distribution_score },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Sparkles className="w-6 h-6 text-indigo-600" />
          Soft-Constraint Optimization
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Minimize student idle gaps, faculty consecutive teaching fatigue, and room changes while preserving 100% hard-constraint validity.
        </p>
      </div>

      <form
        onSubmit={handleRun}
        className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 grid grid-cols-1 md:grid-cols-4 gap-4 items-end"
      >
        <div className="md:col-span-2">
          <label htmlFor="opt-tt" className="block text-sm font-medium text-slate-700 mb-1">
            Target Validated / Published Timetable
          </label>
          <select
            id="opt-tt"
            value={selectedTimetableId}
            onChange={(e) => setSelectedTimetableId(Number(e.target.value))}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            {timetables.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} (v{t.version} • {t.status} • Score {t.quality_score.toFixed(1)})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="opt-sec" className="block text-sm font-medium text-slate-700 mb-1">
            Time Budget (sec)
          </label>
          <input
            id="opt-sec"
            type="number"
            min={5}
            max={120}
            value={timeLimit}
            onChange={(e) => setTimeLimit(Number(e.target.value))}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="flex flex-col gap-2">
          <label className="inline-flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={applyImmediately}
              onChange={(e) => setApplyImmediately(e.target.checked)}
            />
            Apply if validated &amp; improved
          </label>
          <button
            type="submit"
            disabled={running || !selectedTimetableId}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {running ? 'Optimizing...' : 'Run Optimizer'}
          </button>
        </div>
      </form>

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs text-slate-500">Overall Quality</div>
              <div className="text-lg font-bold text-slate-900 mt-1">
                {result.before.quality_score} →{' '}
                <span className="text-indigo-700">{result.after.quality_score}</span>
              </div>
              <div className="text-xs text-emerald-700 font-medium mt-0.5">
                Delta: {result.quality_delta >= 0 ? `+${result.quality_delta}` : result.quality_delta}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs text-slate-500">Student Idle Gaps</div>
              <div className="text-lg font-bold text-slate-900 mt-1">
                {result.before.total_student_idle_gaps} → {result.after.total_student_idle_gaps}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">
                Score: {result.after.student_gap_score}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs text-slate-500">Faculty Fatigue Streaks</div>
              <div className="text-lg font-bold text-slate-900 mt-1">
                {result.before.faculty_consecutive_fatigue_count} →{' '}
                {result.after.faculty_consecutive_fatigue_count}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">
                Score: {result.after.faculty_workload_score}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs text-slate-500">Room Changes</div>
              <div className="text-lg font-bold text-slate-900 mt-1">
                {result.before.room_change_count} → {result.after.room_change_count}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">
                Util Score: {result.after.room_utilization_score}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="text-xs text-slate-500">Validation Gate</div>
              <div className="flex items-center gap-1.5 text-sm font-bold text-emerald-700 mt-1.5">
                <CheckCircle2 className="w-4 h-4" />
                {result.validation?.is_valid ? 'Zero Violations' : 'Check Violations'}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">
                {result.applied ? 'Applied to timetable' : 'Preview only'}
              </div>
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
            <h2 className="text-base font-semibold text-slate-900 mb-4">
              Before vs. After Quality Sub-Scores
            </h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Before" fill="#94a3b8" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="After" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
