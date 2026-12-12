import React, { useCallback, useEffect, useState } from 'react';
import { CalendarDays, CheckCircle2, PlusCircle, Save, Settings } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { AcademicYear, InstitutionalConfiguration, Semester } from '../types';
import { useToast } from '../contexts/ToastContext';
import { LoadingSpinner } from '../components/StateFeedback';

const ALL_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export function SettingsPage(): React.ReactElement {
  const { notify } = useToast();
  const [config, setConfig] = useState<InstitutionalConfiguration | null>(null);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [selectedYearId, setSelectedYearId] = useState<string>('');
  const [updatingSemId, setUpdatingSemId] = useState<number | null>(null);
  const [seedingYear, setSeedingYear] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadAcademicData = useCallback(async () => {
    try {
      const [yrs, sems] = await Promise.all([
        schedulixApi.getAcademicYears(),
        schedulixApi.getSemesters(),
      ]);
      setAcademicYears(yrs);
      setSemesters(sems);
      setSelectedYearId((prev) => {
        if (prev && yrs.some((y) => String(y.id) === prev)) return prev;
        const current = yrs.find((y) => y.is_current) || yrs[0];
        return current ? String(current.id) : '';
      });
    } catch (err) {
      notify('error', 'Failed to load semesters', extractApiError(err).message);
    }
  }, [notify]);

  useEffect(() => {
    Promise.all([
      schedulixApi
        .getConfiguration()
        .then(setConfig)
        .catch((err) => notify('error', 'Failed to load settings', extractApiError(err).message)),
      loadAcademicData(),
    ]).finally(() => setLoading(false));
  }, [loadAcademicData, notify]);

  const toggleDay = (day: string) => {
    if (!config) return;
    const exists = config.working_days.includes(day);
    const updated = exists
      ? config.working_days.filter((d) => d !== day)
      : ALL_DAYS.filter((d) => config.working_days.includes(d) || d === day);
    setConfig({ ...config, working_days: updated });
  };

  const updateWeight = (key: string, val: number) => {
    if (!config) return;
    setConfig({
      ...config,
      disruption_weights: { ...config.disruption_weights, [key]: val },
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSaving(true);
    try {
      const updated = await schedulixApi.updateConfiguration({
        institution_name: config.institution_name,
        working_days: config.working_days,
        start_time: config.start_time,
        end_time: config.end_time,
        slot_duration_minutes: config.slot_duration_minutes,
        lunch_break_start: config.lunch_break_start,
        lunch_break_end: config.lunch_break_end,
        timezone: config.timezone,
        disruption_weights: config.disruption_weights,
      });
      setConfig(updated);
      notify('success', 'Settings saved', 'Institutional scheduling configuration updated.');
    } catch (err) {
      notify('error', 'Save failed', extractApiError(err).message);
    } finally {
      setSaving(false);
    }
  };

  const handleSetCurrentSemester = async (sem: Semester) => {
    setUpdatingSemId(sem.id);
    try {
      await schedulixApi.updateSemester(sem.id, { is_current: true });
      await loadAcademicData();
      notify('success', 'Current semester updated', `Sem ${sem.semester_number} — ${sem.name} is now active.`);
    } catch (err) {
      notify('error', 'Update failed', extractApiError(err).message);
    } finally {
      setUpdatingSemId(null);
    }
  };

  const handleSeedSemesters = async () => {
    if (!selectedYearId) return;
    setSeedingYear(true);
    try {
      await schedulixApi.seedYearSemesters(Number(selectedYearId));
      await loadAcademicData();
      notify('success', 'Semesters verified', 'Semesters 1–8 are initialized for the selected academic year.');
    } catch (err) {
      notify('error', 'Seed failed', extractApiError(err).message);
    } finally {
      setSeedingYear(false);
    }
  };

  const visibleSemesters = semesters
    .filter((s) => !selectedYearId || s.academic_year_id === Number(selectedYearId))
    .sort((a, b) => a.semester_number - b.semester_number || a.id - b.id);

  if (loading || !config) {
    return <LoadingSpinner label="Loading institutional configuration..." />;
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Settings className="w-6 h-6 text-indigo-600" />
          Institutional Settings
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Configure working days, institutional hours, lunch breaks, and conflict rescheduling weights.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
          <h2 className="text-base font-semibold text-slate-900">Academic Hours &amp; Calendar</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="cfg-inst" className="block text-sm font-medium text-slate-700 mb-1">
                Institution Name
              </label>
              <input
                id="cfg-inst"
                value={config.institution_name}
                onChange={(e) => setConfig({ ...config, institution_name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="cfg-tz" className="block text-sm font-medium text-slate-700 mb-1">
                Timezone
              </label>
              <input
                id="cfg-tz"
                value={config.timezone}
                onChange={(e) => setConfig({ ...config, timezone: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <p className="block text-sm font-medium text-slate-700 mb-2">Working Days</p>
            <div className="flex flex-wrap gap-2">
              {ALL_DAYS.map((day) => (
                <label
                  key={day}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-sm cursor-pointer ${
                    config.working_days.includes(day)
                      ? 'border-indigo-300 bg-indigo-50 text-indigo-700 font-medium'
                      : 'border-slate-200 text-slate-600'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={config.working_days.includes(day)}
                    onChange={() => toggleDay(day)}
                  />
                  {day}
                </label>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
            <div>
              <label htmlFor="cfg-start" className="block text-xs font-medium text-slate-700 mb-1">
                Start Time
              </label>
              <input
                id="cfg-start"
                value={config.start_time}
                onChange={(e) => setConfig({ ...config, start_time: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="cfg-end" className="block text-xs font-medium text-slate-700 mb-1">
                End Time
              </label>
              <input
                id="cfg-end"
                value={config.end_time}
                onChange={(e) => setConfig({ ...config, end_time: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="cfg-slot" className="block text-xs font-medium text-slate-700 mb-1">
                Slot (mins)
              </label>
              <input
                id="cfg-slot"
                type="number"
                value={config.slot_duration_minutes}
                onChange={(e) =>
                  setConfig({ ...config, slot_duration_minutes: Number(e.target.value) })
                }
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="cfg-lstart" className="block text-xs font-medium text-slate-700 mb-1">
                Lunch Start
              </label>
              <input
                id="cfg-lstart"
                value={config.lunch_break_start || ''}
                onChange={(e) => setConfig({ ...config, lunch_break_start: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="cfg-lend" className="block text-xs font-medium text-slate-700 mb-1">
                Lunch End
              </label>
              <input
                id="cfg-lend"
                value={config.lunch_break_end || ''}
                onChange={(e) => setConfig({ ...config, lunch_break_end: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">
            Minimal-Disruption Rescheduling Weights
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {Object.entries(config.disruption_weights).map(([k, v]) => (
              <div key={k}>
                <label htmlFor={`dw-${k}`} className="block text-xs font-medium text-slate-700 mb-1 capitalize">
                  {k.replace(/_/g, ' ')}
                </label>
                <input
                  id={`dw-${k}`}
                  type="number"
                  min={0}
                  max={100}
                  value={v}
                  onChange={(e) => updateWeight(k, Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            ))}
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>
      </form>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <CalendarDays className="w-5 h-5 text-indigo-600" />
              Academic Years &amp; Semesters (1–8)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              All eight semesters stored in SQLite for institutional batch, subject, and timetable planning.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {academicYears.length > 0 && (
              <select
                aria-label="Academic Year"
                value={selectedYearId}
                onChange={(e) => setSelectedYearId(e.target.value)}
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white"
              >
                {academicYears.map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.name} {y.is_current ? '(Current)' : ''}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={handleSeedSemesters}
              disabled={!selectedYearId || seedingYear}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              {seedingYear ? 'Checking...' : 'Ensure Semesters 1–8'}
            </button>
          </div>
        </div>

        {visibleSemesters.length === 0 ? (
          <p className="text-xs text-slate-500 py-2">
            No semesters found for this academic year. Click &ldquo;Ensure Semesters 1–8&rdquo; to initialize them.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-500">
                  <th className="py-2 pr-3">Sem #</th>
                  <th className="py-2 px-3">Name</th>
                  <th className="py-2 px-3">Term</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 pl-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visibleSemesters.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 pr-3 font-mono font-semibold text-slate-800">
                      Sem {s.semester_number}
                    </td>
                    <td className="py-2.5 px-3 font-medium text-slate-900">
                      {s.name}
                      {s.is_current && (
                        <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                          <CheckCircle2 className="w-3 h-3" /> Current
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-xs text-slate-600">
                      {s.semester_number % 2 === 1 ? 'Odd' : 'Even'}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className="inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 capitalize">
                        {s.status}
                      </span>
                    </td>
                    <td className="py-2.5 pl-3 text-right">
                      {s.is_current ? (
                        <span className="text-xs text-slate-400">Active term</span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleSetCurrentSemester(s)}
                          disabled={updatingSemId === s.id}
                          className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 disabled:opacity-50"
                        >
                          {updatingSemId === s.id ? 'Updating...' : 'Set Current'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
