import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CalendarClock,
  CalendarDays,
  CheckCircle2,
  Clock,
  FilePlus2,
  FlaskConical,
  Inbox,
  LogOut,
  Send,
  Timer,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { extractApiError, schedulixApi } from '../services/api';
import type {
  FacultyDashboardData,
  FacultyRequestItem,
  FacultyRoomOption,
} from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

type FacultyTab = 'timetable' | 'leave' | 'change' | 'requests';

export function FacultyDashboardPage(): React.ReactElement {
  const { logout } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [tab, setTab] = useState<FacultyTab>('timetable');
  const [dashboard, setDashboard] = useState<FacultyDashboardData | null>(null);
  const [requests, setRequests] = useState<FacultyRequestItem[]>([]);
  const [rooms, setRooms] = useState<FacultyRoomOption[]>([]);
  const [loading, setLoading] = useState(true);

  // Leave / Unavailability form
  const [leaveDate, setLeaveDate] = useState('');
  const [leaveSessionId, setLeaveSessionId] = useState<string>('');
  const [leaveReason, setLeaveReason] = useState('');
  const [leavePrefAlt, setLeavePrefAlt] = useState('');
  const [leaveRemarks, setLeaveRemarks] = useState('');

  // Timetable Change form
  const [chgSessionId, setChgSessionId] = useState<string>('');
  const [chgRequestedChange, setChgRequestedChange] = useState('');
  const [chgReason, setChgReason] = useState('');
  const [chgPrefDay, setChgPrefDay] = useState('');
  const [chgPrefTime, setChgPrefTime] = useState('');
  const [chgPrefRoomId, setChgPrefRoomId] = useState('');
  const [chgPrefAlt, setChgPrefAlt] = useState('');

  const [submitting, setSubmitting] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [dash, reqs, rms] = await Promise.all([
        schedulixApi.getFacultyDashboard(),
        schedulixApi.getFacultyRequests(),
        schedulixApi.getFacultyPortalRooms(),
      ]);
      setDashboard(dash);
      setRequests(reqs);
      setRooms(rms);
      if (dash.weekly_sessions.length > 0 && !chgSessionId) {
        setChgSessionId(String(dash.weekly_sessions[0].id));
      }
    } catch (err) {
      notify('error', 'Failed to load faculty portal', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [notify, chgSessionId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const timeRows = useMemo(() => {
    if (!dashboard) return [];
    const seen = new Set<string>();
    const rows: Array<{ start_time: string; end_time: string }> = [];
    for (const sl of dashboard.time_slots) {
      const key = `${sl.start_time}-${sl.end_time}`;
      if (!seen.has(key)) {
        seen.add(key);
        rows.push({ start_time: sl.start_time, end_time: sl.end_time });
      }
    }
    return rows.sort((a, b) => a.start_time.localeCompare(b.start_time));
  }, [dashboard]);

  const handleLeaveSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!leaveDate) {
      notify('error', 'Validation error', 'Please select the unavailable date.');
      return;
    }
    if (leaveReason.trim().length < 3) {
      notify('error', 'Validation error', 'Please provide a reason (at least 3 characters).');
      return;
    }
    setSubmitting(true);
    try {
      await schedulixApi.submitFacultyRequest({
        request_type: 'leave_unavailability',
        requested_date: leaveDate,
        session_id: leaveSessionId ? Number(leaveSessionId) : undefined,
        reason: leaveReason.trim(),
        preferred_alternative: leavePrefAlt.trim() || undefined,
        faculty_remarks: leaveRemarks.trim() || undefined,
      });
      notify(
        'success',
        'Unavailability request submitted',
        'Your request is pending administrator review.'
      );
      setLeaveDate('');
      setLeaveSessionId('');
      setLeaveReason('');
      setLeavePrefAlt('');
      setLeaveRemarks('');
      await loadAll();
      setTab('requests');
    } catch (err) {
      notify('error', 'Submission failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleChangeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chgSessionId) {
      notify('error', 'Validation error', 'Please select an affected timetable session.');
      return;
    }
    if (chgRequestedChange.trim().length < 3 || chgReason.trim().length < 3) {
      notify('error', 'Validation error', 'Requested change and reason are required.');
      return;
    }
    setSubmitting(true);
    try {
      await schedulixApi.submitFacultyRequest({
        request_type: 'timetable_change',
        session_id: Number(chgSessionId),
        requested_change: chgRequestedChange.trim(),
        reason: chgReason.trim(),
        preferred_day: chgPrefDay || undefined,
        preferred_start_time: chgPrefTime || undefined,
        preferred_room_id: chgPrefRoomId ? Number(chgPrefRoomId) : undefined,
        preferred_alternative: chgPrefAlt.trim() || undefined,
      });
      notify(
        'success',
        'Timetable change request submitted',
        'No changes are applied until approved by an administrator.'
      );
      setChgRequestedChange('');
      setChgReason('');
      setChgPrefDay('');
      setChgPrefTime('');
      setChgPrefRoomId('');
      setChgPrefAlt('');
      await loadAll();
      setTab('requests');
    } catch (err) {
      notify('error', 'Submission failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/faculty/login', { replace: true });
  };

  if (loading || !dashboard) {
    return (
      <div className="sx-app min-h-screen flex items-center justify-center">
        <LoadingSpinner label="Loading Faculty Portal..." />
      </div>
    );
  }

  const summary = dashboard.request_summary;

  return (
    <div className="sx-app min-h-screen flex flex-col">
      {/* Header */}
      <header className="sticky top-0 z-20 bg-[#070b1e]/85 backdrop-blur-xl border-b border-indigo-400/20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-emerald-950/50 ring-1 ring-white/25">
              S
            </div>
            <div>
              <div className="text-sm font-bold text-white">Schedulix Faculty Portal</div>
              <div className="text-xs text-slate-300">
                {dashboard.faculty.name} • {dashboard.faculty.designation}
                {dashboard.faculty.department_name ? ` (${dashboard.faculty.department_name})` : ''}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {dashboard.timetable_name && (
              <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/35 px-3 py-1 text-xs font-medium text-emerald-300">
                {dashboard.timetable_name} v{dashboard.timetable_version}
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/30 bg-white/[0.06] hover:bg-white/[0.12] px-3.5 py-2 text-xs font-semibold text-slate-100 transition-colors"
            >
              <LogOut className="w-4 h-4 text-cyan-300" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        {/* Dashboard Summary Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-slate-500 flex items-center gap-1">
              <CalendarClock className="w-3.5 h-3.5 text-indigo-600" />
              Today ({dashboard.today_day})
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {dashboard.todays_classes.length}
            </div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-slate-500 flex items-center gap-1">
              <CalendarDays className="w-3.5 h-3.5 text-sky-600" />
              Upcoming
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {dashboard.upcoming_classes.length}
            </div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-slate-500 flex items-center gap-1">
              <Timer className="w-3.5 h-3.5 text-emerald-600" />
              Weekly Hours
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {dashboard.weekly_teaching_hours}h
            </div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-slate-500 flex items-center gap-1">
              <Inbox className="w-3.5 h-3.5 text-slate-600" />
              Total Requests
            </div>
            <div className="text-xl font-bold text-slate-900 mt-1">{summary.total}</div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-amber-700 font-medium">Pending</div>
            <div className="text-xl font-bold text-amber-800 mt-1">{summary.pending}</div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-emerald-700 font-medium flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Approved
            </div>
            <div className="text-xl font-bold text-emerald-800 mt-1">
              {summary.approved + summary.resolved}
            </div>
          </div>
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs text-rose-700 font-medium flex items-center gap-1">
              <XCircle className="w-3.5 h-3.5" />
              Rejected
            </div>
            <div className="text-xl font-bold text-rose-800 mt-1">{summary.rejected}</div>
          </div>
        </div>

        {/* Portal Navigation Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
          {(
            [
              { id: 'timetable', label: 'My Timetable', icon: CalendarDays },
              { id: 'leave', label: 'Request Leave / Unavailability', icon: UserCheck },
              { id: 'change', label: 'Request Timetable Change', icon: FilePlus2 },
              { id: 'requests', label: `My Requests (${summary.total})`, icon: Inbox },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-all ${
                  tab === item.id
                    ? 'bg-gradient-to-r from-emerald-500 to-teal-600 text-white shadow-lg shadow-emerald-950/50'
                    : 'bg-white/[0.04] border border-indigo-400/20 text-slate-300 hover:bg-white/[0.08] hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4" />
                {item.label}
              </button>
            );
          })}
        </div>

        {/* TAB 1: My Timetable */}
        {tab === 'timetable' && (
          <div className="space-y-6">
            {/* Today's & Upcoming Classes */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900">
                  Today&apos;s Classes ({dashboard.today_day})
                </h2>
                {dashboard.todays_classes.length === 0 ? (
                  <p className="text-xs text-slate-500 py-4">
                    No classes scheduled for you today.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {dashboard.todays_classes.map((s) => (
                      <div
                        key={s.id}
                        className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 flex items-center justify-between gap-3 text-xs"
                      >
                        <div>
                          <div className="font-bold text-slate-900">
                            {s.subject_code} — {s.subject_name}
                          </div>
                          <div className="text-slate-600 mt-0.5">
                            Batch {s.batch_name} • Room {s.room_name}
                          </div>
                        </div>
                        <span className="rounded-lg bg-emerald-500/20 border border-emerald-400/35 text-emerald-200 px-2.5 py-1 font-semibold whitespace-nowrap">
                          {s.start_time}–{s.end_time}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900">Upcoming Classes</h2>
                {dashboard.upcoming_classes.length === 0 ? (
                  <p className="text-xs text-slate-500 py-4">No upcoming classes found.</p>
                ) : (
                  <div className="space-y-2 max-h-56 overflow-y-auto">
                    {dashboard.upcoming_classes.map((s) => (
                      <div
                        key={s.id}
                        className="rounded-xl border border-slate-200 px-4 py-2.5 flex items-center justify-between gap-3 text-xs"
                      >
                        <div>
                          <div className="font-semibold text-slate-900">
                            {s.day_of_week} • {s.subject_code} ({s.batch_name})
                          </div>
                          <div className="text-slate-500">
                            {s.room_name} • {s.session_type}
                          </div>
                        </div>
                        <span className="font-semibold text-indigo-700 whitespace-nowrap">
                          {s.start_time}–{s.end_time}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Weekly Grid */}
            {!dashboard.timetable_id || dashboard.weekly_sessions.length === 0 ? (
              <EmptyState
                icon={<CalendarDays className="w-6 h-6" />}
                title="No published timetable assigned yet"
                description="Once the administrator publishes a timetable containing your courses, your weekly schedule will appear here."
              />
            ) : (
              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
                <table className="w-full border-collapse min-w-[780px]">
                  <caption className="sr-only">Faculty Weekly Teaching Timetable</caption>
                  <thead>
                    <tr className="bg-slate-900 text-white text-xs uppercase tracking-wider">
                      <th scope="col" className="px-4 py-3 text-left w-32 border-r border-slate-700">
                        Time Slot
                      </th>
                      {dashboard.working_days.map((day) => (
                        <th
                          key={day}
                          scope="col"
                          className="px-4 py-3 text-left border-r border-slate-700 last:border-r-0"
                        >
                          {day}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 text-xs">
                    {timeRows.map((row) => (
                      <tr key={`${row.start_time}-${row.end_time}`} className="align-top">
                        <th
                          scope="row"
                          className="px-3 py-3 bg-slate-50 font-semibold text-slate-700 border-r border-slate-200 whitespace-nowrap"
                        >
                          <div className="flex items-center gap-1.5">
                            <Clock className="w-3.5 h-3.5 text-slate-400" />
                            <span>
                              {row.start_time} – {row.end_time}
                            </span>
                          </div>
                        </th>
                        {dashboard.working_days.map((day) => {
                          const cellSessions = dashboard.weekly_sessions.filter(
                            (s) => s.day_of_week === day && s.start_time === row.start_time
                          );
                          const continuation = dashboard.weekly_sessions.find(
                            (s) =>
                              s.day_of_week === day &&
                              s.start_time < row.start_time &&
                              s.end_time > row.start_time
                          );
                          return (
                            <td
                              key={`${day}-${row.start_time}`}
                              className="p-2 border-r border-slate-200 last:border-r-0 min-h-[72px]"
                            >
                              {cellSessions.map((sess) => {
                                const isLab = sess.session_type === 'laboratory';
                                return (
                                  <div
                                    key={sess.id}
                                    className={`rounded-xl border p-2.5 ${
                                      isLab
                                        ? 'bg-emerald-500/15 border-emerald-400/35'
                                        : 'bg-indigo-500/15 border-indigo-400/35'
                                    }`}
                                  >
                                    <div className="flex items-center justify-between gap-1">
                                      <span
                                        className={`font-bold ${
                                          isLab ? 'text-emerald-300' : 'text-indigo-200'
                                        }`}
                                      >
                                        {sess.subject_code}
                                      </span>
                                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-200">
                                        {sess.duration_minutes}m
                                      </span>
                                    </div>
                                    <div className="font-medium text-white mt-0.5">
                                      {sess.subject_name}
                                    </div>
                                    <div className="text-[11px] text-slate-300 mt-1">
                                      <div>Batch: {sess.batch_name}</div>
                                      <div className="font-medium text-slate-200">
                                        Room: {sess.room_name} • {sess.start_time}–{sess.end_time}
                                      </div>
                                    </div>
                                  </div>
                                );
                              })}
                              {cellSessions.length === 0 && continuation && (
                                <div className="rounded-xl border border-dashed border-emerald-400/40 bg-emerald-500/10 p-2 text-emerald-200">
                                  <div className="flex items-center gap-1 font-semibold">
                                    <FlaskConical className="w-3.5 h-3.5 text-emerald-300" />
                                    {continuation.subject_code} Lab (cont.)
                                  </div>
                                  <div className="text-[11px] text-emerald-300/90">Ends {continuation.end_time}</div>
                                </div>
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: Request Leave / Unavailability */}
        {tab === 'leave' && (
          <form
            onSubmit={handleLeaveSubmit}
            className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 max-w-2xl space-y-4"
          >
            <div>
              <h2 className="text-lg font-bold text-slate-900">
                Request Leave / Report Unavailability
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Notify administration when you cannot attend a scheduled class or are unavailable on a
                specific date.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="lv-date" className="block text-sm font-medium text-slate-700 mb-1">
                  Unavailable Date *
                </label>
                <input
                  id="lv-date"
                  type="date"
                  required
                  value={leaveDate}
                  onChange={(e) => setLeaveDate(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="lv-session"
                  className="block text-sm font-medium text-slate-700 mb-1"
                >
                  Affected Timetable Session (optional)
                </label>
                <select
                  id="lv-session"
                  value={leaveSessionId}
                  onChange={(e) => setLeaveSessionId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  <option value="">General Date Unavailability</option>
                  {dashboard.weekly_sessions.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.day_of_week} {s.start_time}-{s.end_time} | {s.subject_code} ({s.batch_name})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="lv-reason" className="block text-sm font-medium text-slate-700 mb-1">
                Reason *
              </label>
              <textarea
                id="lv-reason"
                rows={3}
                required
                value={leaveReason}
                onChange={(e) => setLeaveReason(e.target.value)}
                placeholder="Medical appointment, academic conference, official duty..."
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="lv-pref" className="block text-sm font-medium text-slate-700 mb-1">
                Preferred Alternative Date or Time (optional)
              </label>
              <input
                id="lv-pref"
                value={leavePrefAlt}
                onChange={(e) => setLeavePrefAlt(e.target.value)}
                placeholder="e.g., Reschedule to Thursday afternoon or assign Prof. Mehta"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="lv-remarks" className="block text-sm font-medium text-slate-700 mb-1">
                Additional Remarks (optional)
              </label>
              <input
                id="lv-remarks"
                value={leaveRemarks}
                onChange={(e) => setLeaveRemarks(e.target.value)}
                placeholder="Any extra context for the administrator"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              <Send className="w-4 h-4" />
              {submitting ? 'Submitting...' : 'Submit Unavailability Request'}
            </button>
          </form>
        )}

        {/* TAB 3: Request Timetable Change */}
        {tab === 'change' && (
          <form
            onSubmit={handleChangeSubmit}
            className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 max-w-2xl space-y-4"
          >
            <div>
              <h2 className="text-lg font-bold text-slate-900">Request Timetable Change</h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Request a time, room, or schedule adjustment for one of your assigned sessions.
                Changes take effect only after administrator validation and approval.
              </p>
            </div>

            {dashboard.weekly_sessions.length === 0 ? (
              <EmptyState
                icon={<CalendarDays className="w-6 h-6" />}
                title="No assigned sessions to modify"
                description="A published timetable with your assigned sessions is required before requesting a session change."
              />
            ) : (
              <>
                <div>
                  <label
                    htmlFor="chg-session"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Affected Session *
                  </label>
                  <select
                    id="chg-session"
                    required
                    value={chgSessionId}
                    onChange={(e) => setChgSessionId(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    {dashboard.weekly_sessions.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.day_of_week} {s.start_time}-{s.end_time} | {s.subject_code} (
                        {s.batch_name}) • Room {s.room_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="chg-desc"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Requested Change *
                  </label>
                  <input
                    id="chg-desc"
                    required
                    value={chgRequestedChange}
                    onChange={(e) => setChgRequestedChange(e.target.value)}
                    placeholder="e.g., Move lecture to Tuesday 11:00 or change room"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="chg-reason"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Reason *
                  </label>
                  <textarea
                    id="chg-reason"
                    rows={3}
                    required
                    value={chgReason}
                    onChange={(e) => setChgReason(e.target.value)}
                    placeholder="Department seminar overlap, lab hardware requirement..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label
                      htmlFor="chg-day"
                      className="block text-xs font-medium text-slate-700 mb-1"
                    >
                      Preferred Day (optional)
                    </label>
                    <select
                      id="chg-day"
                      value={chgPrefDay}
                      onChange={(e) => setChgPrefDay(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                    >
                      <option value="">Any Day</option>
                      {dashboard.working_days.map((d) => (
                        <option key={d} value={d}>
                          {d}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="chg-time"
                      className="block text-xs font-medium text-slate-700 mb-1"
                    >
                      Preferred Start Time
                    </label>
                    <select
                      id="chg-time"
                      value={chgPrefTime}
                      onChange={(e) => setChgPrefTime(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                    >
                      <option value="">Any Time</option>
                      {timeRows.map((r) => (
                        <option key={r.start_time} value={r.start_time}>
                          {r.start_time}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="chg-room"
                      className="block text-xs font-medium text-slate-700 mb-1"
                    >
                      Preferred Room
                    </label>
                    <select
                      id="chg-room"
                      value={chgPrefRoomId}
                      onChange={(e) => setChgPrefRoomId(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                    >
                      <option value="">Any Compatible Room</option>
                      {rooms.map((rm) => (
                        <option key={rm.id} value={rm.id}>
                          {rm.name} ({rm.room_type})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="chg-alt"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Additional Preferred Alternative Notes (optional)
                  </label>
                  <input
                    id="chg-alt"
                    value={chgPrefAlt}
                    onChange={(e) => setChgPrefAlt(e.target.value)}
                    placeholder="Optional notes on acceptable slots"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
                >
                  <Send className="w-4 h-4" />
                  {submitting ? 'Submitting...' : 'Submit Timetable Change Request'}
                </button>
              </>
            )}
          </form>
        )}

        {/* TAB 4: My Requests */}
        {tab === 'requests' && (
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
            <div className="px-5 py-4 border-b border-slate-100">
              <h2 className="text-base font-bold text-slate-900">My Submitted Requests</h2>
            </div>
            {requests.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                You have not submitted any leave or timetable change requests yet.
              </div>
            ) : (
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
                    <th scope="col" className="px-4 py-3">ID</th>
                    <th scope="col" className="px-4 py-3">Type</th>
                    <th scope="col" className="px-4 py-3">Submitted</th>
                    <th scope="col" className="px-4 py-3">Affected Session / Date</th>
                    <th scope="col" className="px-4 py-3">Reason</th>
                    <th scope="col" className="px-4 py-3">Status</th>
                    <th scope="col" className="px-4 py-3">Admin Remarks &amp; Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {requests.map((r) => {
                    const snap = r.session_snapshot as Record<string, string | number | undefined>;
                    return (
                      <tr key={r.id} className="hover:bg-slate-50/70 align-top">
                        <td className="px-4 py-3 font-semibold text-slate-700">#{r.id}</td>
                        <td className="px-4 py-3 capitalize text-slate-800">
                          {r.request_type.replace(/_/g, ' ')}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                          {new Date(r.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700">
                          {snap && snap.subject_code ? (
                            <div>
                              <span className="font-semibold">
                                {String(snap.subject_code)} ({String(snap.batch_name)})
                              </span>
                              <div className="text-slate-500">
                                {String(snap.day_of_week)} {String(snap.start_time)}–
                                {String(snap.end_time)} • {String(snap.room_name)}
                              </div>
                            </div>
                          ) : (
                            <span>
                              {r.requested_date || r.day_of_week || 'General unavailability'}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700 max-w-xs">
                          <div>{r.reason}</div>
                          {r.requested_change && (
                            <div className="text-indigo-700 mt-1">
                              Change: {r.requested_change}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={r.status} />
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">
                          <div>{r.admin_remarks || '—'}</div>
                          {r.decided_at && (
                            <div className="text-[11px] text-slate-400 mt-1">
                              Decided: {new Date(r.decided_at).toLocaleString()}
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
