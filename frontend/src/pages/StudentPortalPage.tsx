import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarDays,
  Clock,
  FlaskConical,
  GraduationCap,
  Info,
  MapPin,
  Search,
  User,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type {
  StudentBatchOption,
  StudentDepartmentOption,
  StudentSemesterOption,
  StudentTimetableResponse,
} from '../types';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

export function StudentPortalPage(): React.ReactElement {
  const [departments, setDepartments] = useState<StudentDepartmentOption[]>([]);
  const [semesters, setSemesters] = useState<StudentSemesterOption[]>([]);
  const [batches, setBatches] = useState<StudentBatchOption[]>([]);

  const [selectedDeptId, setSelectedDeptId] = useState<string>('');
  const [selectedSemId, setSelectedSemId] = useState<string>('');
  const [selectedBatchId, setSelectedBatchId] = useState<string>('');

  const [loadingOptions, setLoadingOptions] = useState(true);
  const [loadingTimetable, setLoadingTimetable] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [timetableData, setTimetableData] = useState<StudentTimetableResponse | null>(null);

  useEffect(() => {
    setLoadingOptions(true);
    schedulixApi
      .getStudentOptions()
      .then((opts) => {
        setDepartments(opts.departments);
        setSemesters(opts.semesters);
        setBatches(opts.batches);
        if (opts.departments[0]) {
          setSelectedDeptId(String(opts.departments[0].id));
        }
      })
      .catch((err) => setErrorMsg(extractApiError(err).message))
      .finally(() => setLoadingOptions(false));
  }, []);

  // Show all active semesters (1-8) loaded dynamically from SQLite
  const availableSemesters = useMemo(() => {
    return [...semesters].sort((a, b) => a.semester_number - b.semester_number || a.id - b.id);
  }, [semesters]);

  useEffect(() => {
    if (availableSemesters.length === 0) {
      setSelectedSemId('');
      return;
    }
    if (!availableSemesters.some((s) => String(s.id) === selectedSemId)) {
      const preferred =
        availableSemesters.find((s) =>
          batches.some((b) => b.department_id === Number(selectedDeptId) && b.semester_id === s.id)
        ) || availableSemesters[0];
      setSelectedSemId(String(preferred.id));
    }
  }, [availableSemesters, batches, selectedDeptId, selectedSemId]);

  // Matching batches for selected department + semester
  const matchingBatches = useMemo(() => {
    return batches.filter((b) => {
      if (selectedDeptId && b.department_id !== Number(selectedDeptId)) return false;
      if (selectedSemId && b.semester_id !== Number(selectedSemId)) return false;
      return true;
    });
  }, [batches, selectedDeptId, selectedSemId]);

  useEffect(() => {
    if (matchingBatches.length === 0) {
      setSelectedBatchId('');
      return;
    }
    if (!matchingBatches.some((b) => String(b.id) === selectedBatchId)) {
      setSelectedBatchId(String(matchingBatches[0].id));
    }
  }, [matchingBatches, selectedBatchId]);

  const handleGo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBatchId) {
      setErrorMsg('Please select a valid department, semester, and batch.');
      return;
    }
    setErrorMsg(null);
    setLoadingTimetable(true);
    try {
      const data = await schedulixApi.getStudentTimetable(Number(selectedBatchId));
      setTimetableData(data);
    } catch (err) {
      setTimetableData(null);
      setErrorMsg(extractApiError(err).message);
    } finally {
      setLoadingTimetable(false);
    }
  };

  const timeRows = useMemo(() => {
    if (!timetableData) return [];
    const seen = new Set<string>();
    const rows: Array<{ start_time: string; end_time: string }> = [];
    for (const sl of timetableData.time_slots) {
      const key = `${sl.start_time}-${sl.end_time}`;
      if (!seen.has(key)) {
        seen.add(key);
        rows.push({ start_time: sl.start_time, end_time: sl.end_time });
      }
    }
    return rows.sort((a, b) => a.start_time.localeCompare(b.start_time));
  }, [timetableData]);

  return (
    <div className="sx-app min-h-screen flex flex-col">
      <header className="sticky top-0 z-20 bg-[#070b1e]/80 backdrop-blur-xl border-b border-indigo-400/20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-cyan-950/50 ring-1 ring-white/25">
                S
              </div>
              <div>
                <div className="text-sm font-bold text-white">Schedulix Student Portal</div>
                <div className="text-[11px] text-cyan-300/80">Published Class Timetables</div>
              </div>
            </Link>
          </div>
          <Link
            to="/get-started"
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/25 bg-white/5 hover:bg-white/10 px-3.5 py-1.5 text-sm font-medium text-slate-200 hover:text-white transition-colors"
          >
            <ArrowLeft className="w-4 h-4 text-cyan-300" />
            Switch Role
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        <div className="sx-glass rounded-3xl p-6 space-y-5">
          <div className="flex items-center gap-3">
            <div className="rounded-2xl border border-cyan-400/35 bg-gradient-to-br from-cyan-500/25 to-blue-500/20 p-3 text-cyan-300 shadow-lg">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-extrabold text-white">
                Find Your Published Weekly Timetable
              </h1>
              <p className="text-xs sm:text-sm text-slate-300">
                Select your department, semester, and batch/section. Only administrator-published
                timetables are shown.
              </p>
            </div>
          </div>

          {loadingOptions ? (
            <LoadingSpinner label="Loading departments and batches..." />
          ) : departments.length === 0 ? (
            <EmptyState
              icon={<GraduationCap className="w-6 h-6" />}
              title="No departments available"
              description="Institutional academic records have not been configured yet."
            />
          ) : (
            <form
              onSubmit={handleGo}
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
            >
              <div>
                <label
                  htmlFor="stu-dept"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
                >
                  Department
                </label>
                <select
                  id="stu-dept"
                  value={selectedDeptId}
                  onChange={(e) => {
                    setSelectedDeptId(e.target.value);
                    setTimetableData(null);
                  }}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm bg-white"
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="stu-sem"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
                >
                  Semester
                </label>
                <select
                  id="stu-sem"
                  value={selectedSemId}
                  onChange={(e) => {
                    setSelectedSemId(e.target.value);
                    setTimetableData(null);
                  }}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm bg-white"
                >
                  {availableSemesters.map((s) => (
                    <option key={s.id} value={s.id}>
                      Sem {s.semester_number} — {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="stu-batch"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
                >
                  Batch / Section
                </label>
                <select
                  id="stu-batch"
                  value={selectedBatchId}
                  onChange={(e) => {
                    setSelectedBatchId(e.target.value);
                    setTimetableData(null);
                  }}
                  disabled={matchingBatches.length === 0}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm bg-white disabled:bg-slate-100"
                >
                  {matchingBatches.length === 0 ? (
                    <option value="">No batches for selection</option>
                  ) : (
                    matchingBatches.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} (Section {b.section})
                      </option>
                    ))
                  )}
                </select>
              </div>

              <button
                type="submit"
                disabled={loadingTimetable || !selectedBatchId}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-cyan-950/50 disabled:opacity-50 transition-all"
              >
                <Search className="w-4 h-4" />
                {loadingTimetable ? 'Loading...' : 'Go'}
              </button>
            </form>
          )}

          {!loadingOptions && departments.length > 0 && matchingBatches.length === 0 && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs sm:text-sm text-slate-600 flex items-center gap-2">
              <Info className="w-4 h-4 text-slate-500 shrink-0" />
              No active batches are currently registered for the selected department and semester.
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
            >
              {errorMsg}
            </div>
          )}
        </div>

        {loadingTimetable && <LoadingSpinner label="Fetching published timetable..." />}

        {!loadingTimetable && timetableData && !timetableData.has_published_timetable && (
          <div className="bg-white rounded-2xl border border-amber-200 bg-amber-50/40 p-8 text-center space-y-2 shadow-sm">
            <Info className="w-8 h-8 text-amber-600 mx-auto" />
            <h2 className="text-lg font-semibold text-slate-900">
              No Published Timetable Available
            </h2>
            <p className="text-sm text-slate-600 max-w-lg mx-auto">
              {timetableData.message ||
                'There is currently no published timetable for this batch.'}
            </p>
          </div>
        )}

        {!loadingTimetable && timetableData && timetableData.has_published_timetable && (
          <div className="space-y-4">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm px-5 py-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-base font-bold text-slate-900">
                    {timetableData.batch.name}
                  </span>
                  <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    Published v{timetableData.timetable_version}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  {timetableData.batch.department_name} • {timetableData.batch.semester_name} •{' '}
                  {timetableData.timetable_name}
                </p>
              </div>
              <div className="text-xs text-slate-600">
                <strong>{timetableData.sessions.length}</strong> weekly session(s)
              </div>
            </div>

            {/* Desktop Weekly Grid */}
            <div className="hidden lg:block bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
              <table className="w-full border-collapse">
                <caption className="sr-only">Published Student Weekly Timetable</caption>
                <thead>
                  <tr className="bg-slate-900/95 text-cyan-200 text-xs uppercase tracking-wider border-b border-indigo-400/25">
                    <th scope="col" className="px-4 py-3 text-left w-32 border-r border-indigo-400/20">
                      Time
                    </th>
                    {timetableData.working_days.map((day) => (
                      <th
                        key={day}
                        scope="col"
                        className="px-4 py-3 text-left border-r border-indigo-400/20 last:border-r-0"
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
                      {timetableData.working_days.map((day) => {
                        const cellSessions = timetableData.sessions.filter(
                          (s) => s.day_of_week === day && s.start_time === row.start_time
                        );
                        const continuation = timetableData.sessions.find(
                          (s) =>
                            s.day_of_week === day &&
                            s.start_time < row.start_time &&
                            s.end_time > row.start_time
                        );
                        return (
                          <td
                            key={`${day}-${row.start_time}`}
                            className="p-2 border-r border-slate-200 last:border-r-0 min-h-[76px]"
                          >
                            {cellSessions.map((sess) => {
                              const isLab = sess.session_type === 'laboratory';
                              return (
                                <div
                                  key={sess.id}
                                  className={`rounded-xl border p-2.5 ${
                                    isLab
                                      ? 'bg-emerald-500/15 border-emerald-400/35'
                                      : 'bg-cyan-500/15 border-cyan-400/35'
                                  }`}
                                >
                                  <div className="flex items-center justify-between gap-1">
                                    <span
                                      className={`font-bold ${
                                        isLab ? 'text-emerald-300' : 'text-cyan-300'
                                      }`}
                                    >
                                      {sess.subject_code}
                                    </span>
                                    <span
                                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                                        isLab
                                          ? 'bg-emerald-500/25 text-emerald-200'
                                          : 'bg-cyan-500/25 text-cyan-200'
                                      }`}
                                    >
                                      {isLab ? `LAB (${sess.duration_minutes}m)` : `LEC (${sess.duration_minutes}m)`}
                                    </span>
                                  </div>
                                  <div className="font-medium text-white mt-0.5">
                                    {sess.subject_name}
                                  </div>
                                  <div className="text-[11px] text-slate-300 mt-1 space-y-0.5">
                                    <div>{sess.faculty_name}</div>
                                    <div className="font-medium text-slate-200">
                                      {sess.room_name}
                                      {sess.room_building ? ` (${sess.room_building})` : ''} •{' '}
                                      {sess.start_time}–{sess.end_time}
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
                                <div className="text-[11px] text-emerald-300/90">
                                  Ends {continuation.end_time} • {continuation.room_name}
                                </div>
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

            {/* Mobile / Tablet Day Cards */}
            <div className="lg:hidden space-y-4">
              {timetableData.working_days.map((day) => {
                const daySessions = timetableData.sessions
                  .filter((s) => s.day_of_week === day)
                  .sort((a, b) => a.start_time.localeCompare(b.start_time));
                return (
                  <div
                    key={day}
                    className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden"
                  >
                    <div className="bg-slate-900 text-white px-4 py-2.5 text-sm font-semibold flex items-center justify-between">
                      <span>{day}</span>
                      <span className="text-xs text-slate-300">
                        {daySessions.length} class(es)
                      </span>
                    </div>
                    {daySessions.length === 0 ? (
                      <p className="p-4 text-xs text-slate-500">No classes scheduled.</p>
                    ) : (
                      <div className="divide-y divide-slate-100">
                        {daySessions.map((sess) => (
                          <div key={sess.id} className="p-4 space-y-1.5">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-sm font-bold text-slate-900">
                                {sess.subject_code} — {sess.subject_name}
                              </span>
                              <span className="text-xs font-semibold text-sky-700 bg-sky-50 px-2 py-0.5 rounded-full">
                                {sess.start_time}–{sess.end_time} ({sess.duration_minutes}m)
                              </span>
                            </div>
                            <div className="flex flex-wrap gap-3 text-xs text-slate-600">
                              <span className="inline-flex items-center gap-1">
                                <User className="w-3.5 h-3.5" />
                                {sess.faculty_name}
                              </span>
                              <span className="inline-flex items-center gap-1">
                                <MapPin className="w-3.5 h-3.5" />
                                {sess.room_name}
                                {sess.room_building ? ` (${sess.room_building})` : ''}
                              </span>
                              <span className="capitalize font-medium text-slate-700">
                                {sess.session_type}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {!loadingOptions && !loadingTimetable && !timetableData && (
          <EmptyState
            icon={<CalendarDays className="w-6 h-6" />}
            title="Ready to look up your schedule"
            description="Choose your department, semester, and batch above, then click Go."
          />
        )}
      </main>
    </div>
  );
}
