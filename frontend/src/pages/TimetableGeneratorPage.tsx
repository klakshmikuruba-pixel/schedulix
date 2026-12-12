import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Cpu,
  Play,
  ShieldCheck,
  Trash2,
  UploadCloud,
  AlertTriangle,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { AcademicYear, Department, Semester, Timetable } from '../types';
import { useToast } from '../contexts/ToastContext';
import { StatusBadge } from '../components/StatusBadge';
import { LoadingSpinner } from '../components/StateFeedback';
import { TimetableDeleteModal } from '../components/TimetableDeleteModal';

export function TimetableGeneratorPage(): React.ReactElement {
  const { notify } = useToast();
  const [name, setName] = useState('Master Academic Timetable');
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [yearId, setYearId] = useState<string>('');
  const [semesterId, setSemesterId] = useState<string>('');
  const [departmentId, setDepartmentId] = useState<string>('');
  const [timeLimit, setTimeLimit] = useState<number>(30);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [latestResult, setLatestResult] = useState<Timetable | null>(null);
  const [deletingTarget, setDeletingTarget] = useState<Timetable | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadInitial = async () => {
    setLoading(true);
    try {
      const [yData, sData, dData, tData, cfg] = await Promise.all([
        schedulixApi.getAcademicYears(),
        schedulixApi.getSemesters(),
        schedulixApi.getDepartments(),
        schedulixApi.getTimetables(),
        schedulixApi.getConfiguration(),
      ]);
      setYears(yData);
      setSemesters(sData);
      setDepartments(dData);
      setTimetables(tData);
      if (cfg.academic_year_id) setYearId(String(cfg.academic_year_id));
      if (cfg.semester_id) setSemesterId(String(cfg.semester_id));
      if (tData.length > 0 && !latestResult) setLatestResult(tData[0]);
    } catch (err) {
      notify('error', 'Failed to load generator data', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const res = await schedulixApi.generateTimetable({
        name,
        academic_year_id: yearId ? Number(yearId) : null,
        semester_id: semesterId ? Number(semesterId) : null,
        department_id: departmentId ? Number(departmentId) : null,
        time_limit_seconds: timeLimit,
      });
      setLatestResult(res.timetable);
      const all = await schedulixApi.getTimetables();
      setTimetables(all);
      if (res.timetable.validation_summary?.is_valid) {
        notify(
          'success',
          `Solver ${res.timetable.solver_status}`,
          `Scheduled ${res.timetable.scheduled_sessions_count}/${res.timetable.required_sessions_count} sessions with 0 hard-constraint violations.`
        );
      } else {
        notify(
          'error',
          `Generation ${res.timetable.solver_status}`,
          res.timetable.diagnostics[0] || 'Check diagnostics below.'
        );
      }
    } catch (err) {
      notify('error', 'Generation error', extractApiError(err).message);
    } finally {
      setGenerating(false);
    }
  };

  const handleValidate = async (id: number) => {
    try {
      const val = await schedulixApi.validateTimetable(id);
      const all = await schedulixApi.getTimetables();
      setTimetables(all);
      const updated = all.find((t) => t.id === id) || null;
      if (updated) setLatestResult(updated);
      notify(
        val.is_valid ? 'success' : 'error',
        val.is_valid ? 'Validation Passed' : 'Validation Failed',
        `${val.hard_constraint_violations} hard constraint violation(s).`
      );
    } catch (err) {
      notify('error', 'Validation error', extractApiError(err).message);
    }
  };

  const handlePublish = async (id: number) => {
    try {
      const pub = await schedulixApi.publishTimetable(id);
      const all = await schedulixApi.getTimetables();
      setTimetables(all);
      setLatestResult(pub);
      notify('success', 'Timetable Published', `${pub.name} v${pub.version} is now live.`);
    } catch (err) {
      notify('error', 'Publish rejected', extractApiError(err).message);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingTarget) return;
    setDeleting(true);
    try {
      const res = await schedulixApi.deleteTimetable(deletingTarget.id);
      const remaining = await schedulixApi.getTimetables();
      setTimetables(remaining);
      if (latestResult?.id === deletingTarget.id) {
        setLatestResult(remaining[0] || null);
      }
      setDeletingTarget(null);
      notify('success', 'Timetable deleted', res.message);
    } catch (err) {
      notify('error', 'Delete failed', extractApiError(err).message);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading scheduling engine..." />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Cpu className="w-6 h-6 text-indigo-600" />
          CP-SAT Timetable Generator
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Execute Google OR-Tools CP-SAT constraint optimization with independent hard-constraint verification.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handleGenerate}
          className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4"
        >
          <h2 className="text-base font-semibold text-slate-900">Generation Parameters</h2>

          <div>
            <label htmlFor="gen-name" className="block text-sm font-medium text-slate-700 mb-1">
              Timetable Name
            </label>
            <input
              id="gen-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="gen-year" className="block text-sm font-medium text-slate-700 mb-1">
              Academic Year
            </label>
            <select
              id="gen-year"
              value={yearId}
              onChange={(e) => setYearId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Academic Years</option>
              {years.map((y) => (
                <option key={y.id} value={y.id}>
                  {y.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="gen-sem" className="block text-sm font-medium text-slate-700 mb-1">
              Semester
            </label>
            <select
              id="gen-sem"
              value={semesterId}
              onChange={(e) => setSemesterId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Semesters</option>
              {semesters
                .filter((s) => !yearId || s.academic_year_id === Number(yearId))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    Sem {s.semester_number} — {s.name}
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label htmlFor="gen-dept" className="block text-sm font-medium text-slate-700 mb-1">
              Department Scope
            </label>
            <select
              id="gen-dept"
              value={departmentId}
              onChange={(e) => setDepartmentId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Departments (Institution-Wide)</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code} — {d.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="gen-limit" className="block text-sm font-medium text-slate-700 mb-1">
              Solver Time Limit (seconds)
            </label>
            <input
              id="gen-limit"
              type="number"
              min={5}
              max={180}
              value={timeLimit}
              onChange={(e) => setTimeLimit(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={generating}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
          >
            <Play className="w-4 h-4" />
            {generating ? 'Running CP-SAT Solver...' : 'Generate Timetable'}
          </button>

          {generating && (
            <div className="rounded-xl bg-indigo-50 border border-indigo-200 p-3 text-xs text-indigo-800">
              Constructing CP-SAT interval variables, enforcing zero-clash constraints, and validating solution...
            </div>
          )}
        </form>

        <div className="lg:col-span-2 space-y-6">
          {latestResult && (
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-semibold text-slate-900">
                      {latestResult.name} (v{latestResult.version})
                    </h2>
                    <StatusBadge value={latestResult.status} />
                    <StatusBadge value={latestResult.solver_status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    Solved in {latestResult.generation_time_ms.toFixed(0)} ms • Soft Penalty:{' '}
                    {latestResult.soft_penalty}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => handleValidate(latestResult.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <ShieldCheck className="w-4 h-4 text-indigo-600" />
                    Re-validate
                  </button>
                  <button
                    type="button"
                    onClick={() => handlePublish(latestResult.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <UploadCloud className="w-4 h-4" />
                    Publish Schedule
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="rounded-xl bg-slate-50 p-3 border border-slate-200">
                  <div className="text-xs text-slate-500">Required Sessions</div>
                  <div className="text-xl font-bold text-slate-900 mt-0.5">
                    {latestResult.required_sessions_count}
                  </div>
                </div>
                <div className="rounded-xl bg-emerald-50 p-3 border border-emerald-200">
                  <div className="text-xs text-emerald-700">Scheduled</div>
                  <div className="text-xl font-bold text-emerald-900 mt-0.5">
                    {latestResult.scheduled_sessions_count}
                  </div>
                </div>
                <div className="rounded-xl bg-rose-50 p-3 border border-rose-200">
                  <div className="text-xs text-rose-700">Hard Violations</div>
                  <div className="text-xl font-bold text-rose-900 mt-0.5">
                    {latestResult.validation_summary?.hard_constraint_violations ?? 0}
                  </div>
                </div>
                <div className="rounded-xl bg-indigo-50 p-3 border border-indigo-200">
                  <div className="text-xs text-indigo-700">Quality Score</div>
                  <div className="text-xl font-bold text-indigo-900 mt-0.5">
                    {latestResult.quality_score.toFixed(1)} / 100
                  </div>
                </div>
              </div>

              {latestResult.validation_summary && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="rounded-lg border border-slate-200 px-3 py-2 flex justify-between">
                    <span className="text-slate-600">Faculty Conflicts</span>
                    <strong className="text-slate-900">
                      {latestResult.validation_summary.faculty_conflicts ?? 0}
                    </strong>
                  </div>
                  <div className="rounded-lg border border-slate-200 px-3 py-2 flex justify-between">
                    <span className="text-slate-600">Room Conflicts</span>
                    <strong className="text-slate-900">
                      {latestResult.validation_summary.room_conflicts ?? 0}
                    </strong>
                  </div>
                  <div className="rounded-lg border border-slate-200 px-3 py-2 flex justify-between">
                    <span className="text-slate-600">Batch Conflicts</span>
                    <strong className="text-slate-900">
                      {latestResult.validation_summary.batch_conflicts ?? 0}
                    </strong>
                  </div>
                  <div className="rounded-lg border border-slate-200 px-3 py-2 flex justify-between">
                    <span className="text-slate-600">Capacity / Avail</span>
                    <strong className="text-slate-900">
                      {(latestResult.validation_summary.capacity_violations ?? 0) +
                        (latestResult.validation_summary.availability_violations ?? 0)}
                    </strong>
                  </div>
                </div>
              )}

              {latestResult.diagnostics.length > 0 && (
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-1.5">
                  <div className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    {latestResult.validation_summary?.is_valid ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="w-4 h-4 text-amber-600" />
                    )}
                    Solver &amp; Validator Diagnostics
                  </div>
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {latestResult.diagnostics.map((d, idx) => (
                      <li key={idx}>{d}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
            <div className="px-5 py-4 border-b border-slate-100">
              <h2 className="text-base font-semibold text-slate-900">Generated Timetable Versions</h2>
            </div>
            <table className="w-full text-left text-sm border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
                  <th scope="col" className="px-4 py-3">Name</th>
                  <th scope="col" className="px-4 py-3">Solver</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Sessions</th>
                  <th scope="col" className="px-4 py-3">Quality</th>
                  <th scope="col" className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {timetables.map((t) => (
                  <tr
                    key={t.id}
                    className={`hover:bg-slate-50 cursor-pointer ${
                      latestResult?.id === t.id ? 'bg-indigo-50/40' : ''
                    }`}
                    onClick={() => setLatestResult(t)}
                  >
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {t.name} <span className="text-xs text-slate-500">v{t.version}</span>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={t.solver_status} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={t.status} />
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {t.scheduled_sessions_count}/{t.required_sessions_count}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {t.quality_score.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap space-x-3">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handlePublish(t.id);
                        }}
                        className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                      >
                        Publish
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete timetable ${t.name} v${t.version}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          setDeletingTarget(t);
                        }}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600 hover:text-rose-800"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
                {timetables.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                      No timetables generated yet. Run the CP-SAT solver on the left.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <TimetableDeleteModal
        timetable={deletingTarget}
        years={years}
        semesters={semesters}
        departments={departments}
        deleting={deleting}
        onClose={() => setDeletingTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
