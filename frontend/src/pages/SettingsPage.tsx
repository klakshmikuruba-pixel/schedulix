import React, { useEffect, useState } from 'react';
import { Save, Settings } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { InstitutionalConfiguration } from '../types';
import { useToast } from '../contexts/ToastContext';
import { LoadingSpinner } from '../components/StateFeedback';

const ALL_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export function SettingsPage(): React.ReactElement {
  const { notify } = useToast();
  const [config, setConfig] = useState<InstitutionalConfiguration | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    schedulixApi
      .getConfiguration()
      .then(setConfig)
      .catch((err) => notify('error', 'Failed to load settings', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  const toggleDay = (day: string) => {
    if (!config) return;
    const exists = config.working_days.includes(day);
    const updated = exists
      ? config.working_days.filter((d) => d !== day)
      : ALL_DAYS.filter((d) => config.working_days.includes(d) || d === day);
    setConfig({ ...config, working_days: updated });
  };

  const updateWeight = (group: 'solver_weights' | 'disruption_weights', key: string, val: number) => {
    if (!config) return;
    setConfig({
      ...config,
      [group]: { ...config[group], [key]: val },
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
        solver_weights: config.solver_weights,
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
          Configure working days, institutional hours, lunch breaks, and CP-SAT objective weights.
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
            CP-SAT Soft Objective Weights
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {Object.entries(config.solver_weights).map(([k, v]) => (
              <div key={k}>
                <label htmlFor={`sw-${k}`} className="block text-xs font-medium text-slate-700 mb-1 capitalize">
                  {k.replace(/_/g, ' ')}
                </label>
                <input
                  id={`sw-${k}`}
                  type="number"
                  min={0}
                  max={100}
                  value={v}
                  onChange={(e) => updateWeight('solver_weights', k, Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            ))}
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
                  onChange={(e) => updateWeight('disruption_weights', k, Number(e.target.value))}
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
    </div>
  );
}
