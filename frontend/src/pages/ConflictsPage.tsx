import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Check,
  DoorClosed,
  RefreshCw,
  UserX,
  X,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { ConflictReport, Faculty, Room, Timetable } from '../types';
import { useToast } from '../contexts/ToastContext';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export function ConflictsPage(): React.ReactElement {
  const { notify } = useToast();
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [facultyList, setFacultyList] = useState<Faculty[]>([]);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [conflicts, setConflicts] = useState<ConflictReport[]>([]);
  const [selectedTimetableId, setSelectedTimetableId] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [mode, setMode] = useState<'faculty' | 'room'>('faculty');

  // Form fields
  const [facultyId, setFacultyId] = useState<number>(0);
  const [roomId, setRoomId] = useState<number>(0);
  const [dayOfWeek, setDayOfWeek] = useState('Monday');
  const [startTime, setStartTime] = useState('09:00');
  const [endTime, setEndTime] = useState('17:00');
  const [reason, setReason] = useState('');

  const loadAll = useCallback(async (ttId?: number) => {
    try {
      const [tt, fac, rms, confs] = await Promise.all([
        schedulixApi.getTimetables(),
        schedulixApi.getFaculty({ status: 'active' }),
        schedulixApi.getRooms(),
        schedulixApi.getConflicts(ttId),
      ]);
      setTimetables(tt);
      setFacultyList(fac);
      setRooms(rms);
      setConflicts(confs);
      if (!ttId && tt.length > 0) {
        const pref = tt.find((x) => x.status === 'published') || tt.find((x) => x.status === 'validated') || tt[0];
        if (pref) setSelectedTimetableId(pref.id);
      }
      if (fac[0]) setFacultyId((prev) => prev || fac[0].id);
      if (rms[0]) setRoomId((prev) => prev || rms[0].id);
    } catch (err) {
      notify('error', 'Failed to load conflict data', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTimetableId) {
      notify('error', 'No timetable selected', 'Generate a timetable first.');
      return;
    }
    setSubmitting(true);
    try {
      let created: ConflictReport;
      if (mode === 'faculty') {
        created = await schedulixApi.reportFacultyUnavailability({
          timetable_id: selectedTimetableId,
          faculty_id: facultyId,
          day_of_week: dayOfWeek,
          start_time: startTime,
          end_time: endTime,
          reason: reason || 'Faculty medical / academic leave',
        });
      } else {
        created = await schedulixApi.reportRoomOutage({
          timetable_id: selectedTimetableId,
          room_id: roomId,
          day_of_week: dayOfWeek,
          start_time: startTime,
          end_time: endTime,
          reason: reason || 'Scheduled equipment or facility maintenance',
        });
      }
      notify(
        'info',
        'Conflict analyzed',
        `${created.affected_session_ids.length} affected session(s), ${created.recommendations.length} ranked recovery plan(s) generated.`
      );
      setReason('');
      await loadAll(selectedTimetableId);
    } catch (err) {
      notify('error', 'Conflict analysis failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleApprove = async (recId: number) => {
    try {
      await schedulixApi.approveRecommendation(recId);
      notify(
        'success',
        'Rescheduling Approved & Applied',
        'All Batch, Faculty, and Room timetable views have been synchronized.'
      );
      await loadAll(selectedTimetableId || undefined);
    } catch (err) {
      notify('error', 'Approval failed', extractApiError(err).message);
    }
  };

  const handleReject = async (recId: number) => {
    try {
      await schedulixApi.rejectRecommendation(recId);
      notify('info', 'Recommendation rejected');
      await loadAll(selectedTimetableId || undefined);
    } catch (err) {
      notify('error', 'Reject failed', extractApiError(err).message);
    }
  };

  const handleRegenerate = async (conflictId: number) => {
    try {
      await schedulixApi.regenerateRecommendations(conflictId);
      notify('success', 'Recommendations refreshed');
      await loadAll(selectedTimetableId || undefined);
    } catch (err) {
      notify('error', 'Regeneration failed', extractApiError(err).message);
    }
  };

  if (loading) return <LoadingSpinner label="Loading Conflict Resolution Engine..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <AlertTriangle className="w-6 h-6 text-amber-600" />
          Dynamic Conflict Assistant
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Report faculty unavailability or room outages and review minimal-disruption recovery plans validated across the entire schedule.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Report Disruption Form */}
        <form
          onSubmit={handleReport}
          className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4 h-fit"
        >
          <div className="flex rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setMode('faculty')}
              className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-all ${
                mode === 'faculty' ? 'sx-gradient-btn text-white shadow' : 'text-slate-300 hover:text-white'
              }`}
            >
              <UserX className="w-4 h-4" />
              Faculty Unavailable
            </button>
            <button
              type="button"
              onClick={() => setMode('room')}
              className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-all ${
                mode === 'room' ? 'sx-gradient-btn text-white shadow' : 'text-slate-300 hover:text-white'
              }`}
            >
              <DoorClosed className="w-4 h-4" />
              Room Outage
            </button>
          </div>

          <div>
            <label htmlFor="c-tt" className="block text-sm font-medium text-slate-700 mb-1">
              Target Timetable
            </label>
            <select
              id="c-tt"
              value={selectedTimetableId}
              onChange={(e) => setSelectedTimetableId(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              {timetables.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} (v{t.version} • {t.status})
                </option>
              ))}
            </select>
          </div>

          {mode === 'faculty' ? (
            <div>
              <label htmlFor="c-fac" className="block text-sm font-medium text-slate-700 mb-1">
                Faculty Member
              </label>
              <select
                id="c-fac"
                value={facultyId}
                onChange={(e) => setFacultyId(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {facultyList.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} ({f.department_name})
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div>
              <label htmlFor="c-room" className="block text-sm font-medium text-slate-700 mb-1">
                Room / Laboratory
              </label>
              <select
                id="c-room"
                value={roomId}
                onChange={(e) => setRoomId(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.room_type})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="grid grid-cols-3 gap-2">
            <div>
              <label htmlFor="c-day" className="block text-xs font-medium text-slate-700 mb-1">
                Day
              </label>
              <select
                id="c-day"
                value={dayOfWeek}
                onChange={(e) => setDayOfWeek(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-2 py-2 text-xs bg-white"
              >
                {DAYS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="c-start" className="block text-xs font-medium text-slate-700 mb-1">
                From
              </label>
              <input
                id="c-start"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-xs"
                placeholder="09:00"
              />
            </div>
            <div>
              <label htmlFor="c-end" className="block text-xs font-medium text-slate-700 mb-1">
                To
              </label>
              <input
                id="c-end"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-xs"
                placeholder="17:00"
              />
            </div>
          </div>

          <div>
            <label htmlFor="c-reason" className="block text-sm font-medium text-slate-700 mb-1">
              Reason
            </label>
            <textarea
              id="c-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={
                mode === 'faculty'
                  ? 'Medical leave / conference travel...'
                  : 'Projector failure / power maintenance...'
              }
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !selectedTimetableId}
            className="w-full rounded-xl bg-amber-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
          >
            {submitting ? 'Analyzing Ripple Effects...' : 'Report & Compute Recovery Plans'}
          </button>
        </form>

        {/* Conflict & Recommendations Feed */}
        <div className="lg:col-span-2 space-y-5">
          {conflicts.length === 0 ? (
            <EmptyState
              icon={<AlertTriangle className="w-6 h-6" />}
              title="No active or historical conflicts"
              description="Report a faculty unavailability or room outage on the left to generate minimal-disruption rescheduling plans."
            />
          ) : (
            conflicts.map((conflict) => (
              <div
                key={conflict.id}
                className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-bold text-slate-900">{conflict.title}</h2>
                      <StatusBadge value={conflict.status} />
                    </div>
                    <p className="text-xs text-slate-600 mt-1">{conflict.description}</p>
                  </div>
                  {conflict.status === 'open' && (
                    <button
                      type="button"
                      onClick={() => handleRegenerate(conflict.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      Recompute
                    </button>
                  )}
                </div>

                {conflict.affected_sessions.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                      Affected Sessions ({conflict.affected_sessions.length})
                    </h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {conflict.affected_sessions.map((s) => (
                        <div
                          key={s.session_id}
                          className="rounded-xl border border-rose-200 bg-rose-50/70 px-3 py-2 text-xs"
                        >
                          <div className="font-semibold text-rose-900">
                            {s.batch_name} • {s.subject_code} ({s.session_type})
                          </div>
                          <div className="text-rose-800 mt-0.5">
                            {s.day_of_week} {s.start_time}–{s.end_time} | {s.room_name} | {s.faculty_name}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {conflict.recommendations.length > 0 && (
                  <div className="space-y-3">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Ranked Minimal-Disruption Proposals
                    </h3>
                    {conflict.recommendations.map((rec) => (
                      <div
                        key={rec.id}
                        className={`rounded-xl border p-4 space-y-3 ${
                          rec.status === 'approved'
                            ? 'border-emerald-400/40 bg-emerald-500/10'
                            : rec.rank === 1 && rec.status === 'pending'
                            ? 'border-indigo-400/45 bg-indigo-500/10'
                            : 'border-indigo-400/20 bg-slate-900/50'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="inline-flex items-center rounded-lg bg-gradient-to-r from-blue-500 to-indigo-600 px-2.5 py-0.5 text-xs font-bold text-white shadow">
                              Rank #{rec.rank}
                            </span>
                            <span className="text-xs font-semibold text-cyan-300">
                              Disruption Score: {rec.disruption_score}
                            </span>
                            <StatusBadge value={rec.status} />
                          </div>
                          {rec.status === 'pending' && conflict.status === 'open' && (
                            <div className="flex gap-2">
                              <button
                                type="button"
                                onClick={() => handleReject(rec.id)}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                              >
                                <X className="w-3.5 h-3.5" />
                                Reject
                              </button>
                              <button
                                type="button"
                                onClick={() => handleApprove(rec.id)}
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                              >
                                <Check className="w-3.5 h-3.5" />
                                Approve &amp; Apply
                              </button>
                            </div>
                          )}
                        </div>

                        <p className="text-xs text-slate-700">{rec.explanation}</p>

                        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-[11px]">
                          <div className="rounded-lg bg-white border border-slate-200 px-2.5 py-1.5">
                            <span className="text-slate-500">Time Moves:</span>{' '}
                            <strong>{rec.ripple_metrics.moved_sessions}</strong>
                          </div>
                          <div className="rounded-lg bg-white border border-slate-200 px-2.5 py-1.5">
                            <span className="text-slate-500">Faculty Swaps:</span>{' '}
                            <strong>{rec.ripple_metrics.faculty_changes}</strong>
                          </div>
                          <div className="rounded-lg bg-white border border-slate-200 px-2.5 py-1.5">
                            <span className="text-slate-500">Room Changes:</span>{' '}
                            <strong>{rec.ripple_metrics.room_changes}</strong>
                          </div>
                          <div className="rounded-lg bg-white border border-slate-200 px-2.5 py-1.5">
                            <span className="text-slate-500">Unchanged:</span>{' '}
                            <strong className="text-emerald-700">
                              {rec.ripple_metrics.unchanged_sessions}
                            </strong>
                          </div>
                          <div className="rounded-lg bg-white border border-slate-200 px-2.5 py-1.5">
                            <span className="text-slate-500">Quality:</span>{' '}
                            <strong>
                              {rec.ripple_metrics.before_quality_score} →{' '}
                              {rec.ripple_metrics.after_quality_score}
                            </strong>
                          </div>
                        </div>

                        {/* Before-and-after change table */}
                        <div className="space-y-1.5">
                          {rec.proposed_changes.map((ch) => (
                            <div
                              key={ch.session_id}
                              className="flex flex-wrap items-center gap-2 rounded-lg bg-white border border-slate-200 px-3 py-2 text-xs"
                            >
                              <span className="font-semibold text-slate-900">
                                {ch.original.batch_name} ({ch.original.subject_code}):
                              </span>
                              <span className="text-rose-300 line-through">
                                {ch.original.day_of_week} {ch.original.start_time} • {ch.original.room_name} • {ch.original.faculty_name}
                              </span>
                              <ArrowRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                              <span className="text-emerald-300 font-semibold">
                                {ch.proposed.day_of_week} {ch.proposed.start_time}–{ch.proposed.end_time} • {ch.proposed.room_name} • {ch.proposed.faculty_name}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {conflict.resolution_notes && (
                  <p className="text-xs text-emerald-700 font-medium">{conflict.resolution_notes}</p>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
