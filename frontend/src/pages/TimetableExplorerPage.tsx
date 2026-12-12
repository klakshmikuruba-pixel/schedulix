import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CalendarDays,
  Clock,
  FlaskConical,
  GripVertical,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type {
  Batch,
  Department,
  EntityTimetableResponse,
  Faculty,
  Room,
  SessionAlternative,
  Timetable,
  TimetableSession,
} from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';
import { TimetableDeleteModal } from '../components/TimetableDeleteModal';

type ViewMode = 'batch' | 'faculty' | 'room';

export function TimetableExplorerPage(): React.ReactElement {
  const { notify } = useToast();
  const [viewMode, setViewMode] = useState<ViewMode>('batch');
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [facultyList, setFacultyList] = useState<Faculty[]>([]);
  const [rooms, setRooms] = useState<Room[]>([]);

  const [selectedTimetableId, setSelectedTimetableId] = useState<number | undefined>(undefined);
  const [deptFilter, setDeptFilter] = useState<string>('');
  const [dayFilter, setDayFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedEntityId, setSelectedEntityId] = useState<number>(0);

  const [gridData, setGridData] = useState<EntityTimetableResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [gridLoading, setGridLoading] = useState(false);

  // Manual edit / detail modal state
  const [activeSession, setActiveSession] = useState<TimetableSession | null>(null);
  const [editDay, setEditDay] = useState('');
  const [editStartTime, setEditStartTime] = useState('');
  const [editRoomId, setEditRoomId] = useState<number>(0);
  const [editFacultyId, setEditFacultyId] = useState<number>(0);
  const [editNotes, setEditNotes] = useState('');
  const [editConflicts, setEditConflicts] = useState<string[]>([]);
  const [editAlternatives, setEditAlternatives] = useState<SessionAlternative[]>([]);
  const [savingEdit, setSavingEdit] = useState(false);
  const [draggedSession, setDraggedSession] = useState<TimetableSession | null>(null);
  const [deletingTarget, setDeletingTarget] = useState<Timetable | null>(null);
  const [deleting, setDeleting] = useState(false);

  const selectedTimetableObj = useMemo(
    () => timetables.find((t) => t.id === selectedTimetableId) || null,
    [timetables, selectedTimetableId]
  );

  const handleConfirmDelete = async () => {
    if (!deletingTarget) return;
    setDeleting(true);
    try {
      const res = await schedulixApi.deleteTimetable(deletingTarget.id);
      const remaining = await schedulixApi.getTimetables();
      setTimetables(remaining);
      const next =
        remaining.find((x) => x.status === 'published') ||
        remaining.find((x) => x.status === 'validated') ||
        remaining[0];
      setSelectedTimetableId(next?.id);
      if (!next) setGridData(null);
      setDeletingTarget(null);
      notify('success', 'Timetable deleted', res.message);
    } catch (err) {
      notify('error', 'Delete failed', extractApiError(err).message);
    } finally {
      setDeleting(false);
    }
  };

  useEffect(() => {
    Promise.all([
      schedulixApi.getTimetables(),
      schedulixApi.getDepartments(),
      schedulixApi.getBatches(),
      schedulixApi.getFaculty(),
      schedulixApi.getRooms(),
    ])
      .then(([tt, d, b, f, r]) => {
        setTimetables(tt);
        setDepartments(d);
        setBatches(b);
        setFacultyList(f);
        setRooms(r);
        const preferred = tt.find((x) => x.status === 'published') || tt.find((x) => x.status === 'validated') || tt[0];
        if (preferred) setSelectedTimetableId(preferred.id);
        if (b[0]) setSelectedEntityId(b[0].id);
      })
      .catch((err) => notify('error', 'Failed to load explorer data', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  const filteredBatches = useMemo(
    () =>
      deptFilter
        ? batches.filter((b) => b.department_id === Number(deptFilter))
        : batches,
    [batches, deptFilter]
  );

  const filteredFaculty = useMemo(
    () =>
      deptFilter
        ? facultyList.filter((f) => f.department_id === Number(deptFilter))
        : facultyList,
    [facultyList, deptFilter]
  );

  // Keep selectedEntityId valid when switching tabs/departments
  useEffect(() => {
    if (viewMode === 'batch' && filteredBatches.length > 0) {
      if (!filteredBatches.some((b) => b.id === selectedEntityId)) {
        setSelectedEntityId(filteredBatches[0].id);
      }
    } else if (viewMode === 'faculty' && filteredFaculty.length > 0) {
      if (!filteredFaculty.some((f) => f.id === selectedEntityId)) {
        setSelectedEntityId(filteredFaculty[0].id);
      }
    } else if (viewMode === 'room' && rooms.length > 0) {
      if (!rooms.some((r) => r.id === selectedEntityId)) {
        setSelectedEntityId(rooms[0].id);
      }
    }
  }, [viewMode, filteredBatches, filteredFaculty, rooms, selectedEntityId]);

  const loadGrid = useCallback(async () => {
    if (!selectedEntityId || timetables.length === 0) {
      setGridData(null);
      return;
    }
    setGridLoading(true);
    try {
      let data: EntityTimetableResponse;
      if (viewMode === 'batch') {
        data = await schedulixApi.getBatchTimetable(selectedEntityId, selectedTimetableId);
      } else if (viewMode === 'faculty') {
        data = await schedulixApi.getFacultyTimetable(selectedEntityId, selectedTimetableId);
      } else {
        data = await schedulixApi.getRoomTimetable(selectedEntityId, selectedTimetableId);
      }
      setGridData(data);
    } catch (err) {
      setGridData(null);
      notify('error', 'Failed to load timetable grid', extractApiError(err).message);
    } finally {
      setGridLoading(false);
    }
  }, [viewMode, selectedEntityId, selectedTimetableId, timetables.length, notify]);

  useEffect(() => {
    loadGrid();
  }, [loadGrid]);

  const openSessionEditor = async (sess: TimetableSession) => {
    setActiveSession(sess);
    setEditDay(sess.day_of_week);
    setEditStartTime(sess.start_time);
    setEditRoomId(sess.room_id);
    setEditFacultyId(sess.faculty_id);
    setEditNotes(sess.notes || '');
    setEditConflicts([]);
    setEditAlternatives([]);
    try {
      const res = await schedulixApi.getSessionAlternatives(sess.id);
      setEditAlternatives(res.alternatives);
    } catch {
      // Non-blocking
    }
  };

  const submitManualEdit = async (override?: {
    day_of_week: string;
    start_time: string;
    room_id: number;
    faculty_id: number;
  }) => {
    if (!activeSession) return;
    setSavingEdit(true);
    setEditConflicts([]);
    try {
      await schedulixApi.updateSession(activeSession.id, {
        day_of_week: override?.day_of_week ?? editDay,
        start_time: override?.start_time ?? editStartTime,
        room_id: override?.room_id ?? editRoomId,
        faculty_id: override?.faculty_id ?? editFacultyId,
        notes: editNotes || undefined,
      });
      notify('success', 'Session updated', 'Backend validated zero hard-constraint conflicts.');
      setActiveSession(null);
      await loadGrid();
    } catch (err) {
      const parsed = extractApiError(err);
      const conflicts = (parsed.details?.conflicts as string[] | undefined) || [parsed.message];
      const alts = (parsed.details?.alternatives as SessionAlternative[] | undefined) || [];
      setEditConflicts(conflicts);
      if (alts.length > 0) setEditAlternatives(alts);
      notify('error', 'Invalid schedule change rejected', parsed.message);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDropOnCell = async (day: string, startTime: string) => {
    if (!draggedSession || !gridData) return;
    if (draggedSession.day_of_week === day && draggedSession.start_time === startTime) {
      setDraggedSession(null);
      return;
    }

    // Optimistic snapshot & rollback on backend rejection
    const previousGrid = gridData;
    setGridData({
      ...gridData,
      sessions: gridData.sessions.map((s) =>
        s.id === draggedSession.id ? { ...s, day_of_week: day, start_time: startTime } : s
      ),
    });

    try {
      await schedulixApi.updateSession(draggedSession.id, {
        day_of_week: day,
        start_time: startTime,
      });
      notify('success', 'Session moved', `${draggedSession.subject_code} moved to ${day} ${startTime}.`);
      await loadGrid();
    } catch (err) {
      setGridData(previousGrid);
      const parsed = extractApiError(err);
      notify('error', 'Move rejected (rolled back)', parsed.message);
      await openSessionEditor(draggedSession);
      const conflicts = (parsed.details?.conflicts as string[] | undefined) || [parsed.message];
      const alts = (parsed.details?.alternatives as SessionAlternative[] | undefined) || [];
      setEditConflicts(conflicts);
      if (alts.length > 0) setEditAlternatives(alts);
    } finally {
      setDraggedSession(null);
    }
  };

  const visibleDays = useMemo(() => {
    const days = gridData?.working_days || ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
    return dayFilter ? days.filter((d) => d === dayFilter) : days;
  }, [gridData, dayFilter]);

  const timeRows = useMemo(() => {
    if (!gridData) return [];
    const seen = new Set<string>();
    const rows: Array<{ start_time: string; end_time: string; slot_index: number }> = [];
    for (const sl of gridData.time_slots) {
      const key = `${sl.start_time}-${sl.end_time}`;
      if (!seen.has(key)) {
        seen.add(key);
        rows.push({ start_time: sl.start_time, end_time: sl.end_time, slot_index: sl.slot_index });
      }
    }
    return rows.sort((a, b) => a.start_time.localeCompare(b.start_time));
  }, [gridData]);

  const filteredSessions = useMemo(() => {
    if (!gridData) return [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return gridData.sessions;
    return gridData.sessions.filter(
      (s) =>
        (s.subject_code || '').toLowerCase().includes(q) ||
        (s.subject_name || '').toLowerCase().includes(q) ||
        (s.faculty_name || '').toLowerCase().includes(q) ||
        (s.room_name || '').toLowerCase().includes(q) ||
        (s.batch_name || '').toLowerCase().includes(q)
    );
  }, [gridData, searchQuery]);

  if (loading) return <LoadingSpinner label="Loading Timetable Explorer..." />;

  if (timetables.length === 0) {
    return (
      <EmptyState
        icon={<CalendarDays className="w-6 h-6" />}
        title="No timetables generated yet"
        description="Go to Timetable Generator to run the OR-Tools CP-SAT solver first."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Timetable Explorer</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Inspect synchronized Batch, Faculty, and Room weekly schedules. Drag or click any session to edit with live backend validation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {gridData && (
            <>
              <StatusBadge value={gridData.timetable_status} />
              <span className="text-xs font-medium text-slate-600">
                {gridData.timetable_name} (v{gridData.timetable_version})
              </span>
            </>
          )}
          {selectedTimetableObj && (
            <button
              type="button"
              onClick={() => setDeletingTarget(selectedTimetableObj)}
              aria-label={`Delete timetable ${selectedTimetableObj.name} v${selectedTimetableObj.version}`}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Delete Timetable
            </button>
          )}
        </div>
      </div>

      {/* View Tabs & Filters */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div role="tablist" aria-label="Timetable views" className="inline-flex rounded-xl bg-slate-100 p-1">
            {(
              [
                { id: 'batch', label: 'Batch Timetable' },
                { id: 'faculty', label: 'Faculty Timetable' },
                { id: 'room', label: 'Room Timetable' },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={viewMode === tab.id}
                onClick={() => setViewMode(tab.id)}
                className={`rounded-lg px-4 py-1.5 text-sm font-semibold transition-all ${
                  viewMode === tab.id
                    ? 'sx-gradient-btn text-white shadow'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="text-xs text-slate-500">
            Showing <strong>{filteredSessions.length}</strong> scheduled session(s)
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label htmlFor="exp-timetable" className="block text-xs font-medium text-slate-600 mb-1">
              Timetable Version
            </label>
            <select
              id="exp-timetable"
              value={selectedTimetableId ?? ''}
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

          <div>
            <label htmlFor="exp-dept" className="block text-xs font-medium text-slate-600 mb-1">
              Department Filter
            </label>
            <select
              id="exp-dept"
              value={deptFilter}
              onChange={(e) => setDeptFilter(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code} — {d.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="exp-entity" className="block text-xs font-medium text-slate-600 mb-1">
              Select {viewMode === 'batch' ? 'Batch' : viewMode === 'faculty' ? 'Faculty' : 'Room'}
            </label>
            <select
              id="exp-entity"
              value={selectedEntityId}
              onChange={(e) => setSelectedEntityId(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              {viewMode === 'batch' &&
                filteredBatches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.student_count} students)
                  </option>
                ))}
              {viewMode === 'faculty' &&
                filteredFaculty.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              {viewMode === 'room' &&
                rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.room_type})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label htmlFor="exp-day" className="block text-xs font-medium text-slate-600 mb-1">
              Day Filter
            </label>
            <select
              id="exp-day"
              value={dayFilter}
              onChange={(e) => setDayFilter(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">Full Week</option>
              {(gridData?.working_days || ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']).map(
                (d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                )
              )}
            </select>
          </div>

          <div>
            <label htmlFor="exp-search" className="block text-xs font-medium text-slate-600 mb-1">
              Search Sessions
            </label>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="exp-search"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Subject, faculty, room..."
                className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Weekly Grid */}
      {gridLoading ? (
        <LoadingSpinner label="Loading weekly grid..." />
      ) : !gridData ? (
        <EmptyState
          icon={<CalendarDays className="w-6 h-6" />}
          title="No schedule data available"
          description="Select a valid entity and generated timetable above."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full border-collapse min-w-[780px]">
            <caption className="sr-only">Weekly Timetable Grid</caption>
            <thead>
              <tr className="bg-slate-900 text-white text-xs uppercase tracking-wider">
                <th scope="col" className="px-4 py-3 text-left w-32 border-r border-slate-700">
                  Time Slot
                </th>
                {visibleDays.map((day) => (
                  <th key={day} scope="col" className="px-4 py-3 text-left border-r border-slate-700 last:border-r-0">
                    {day}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-xs">
              {timeRows.map((row) => (
                <tr key={row.start_time} className="align-top">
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
                  {visibleDays.map((day) => {
                    const cellSessions = filteredSessions.filter(
                      (s) => s.day_of_week === day && s.start_time === row.start_time
                    );
                    const continuation = filteredSessions.find(
                      (s) =>
                        s.day_of_week === day &&
                        s.start_time < row.start_time &&
                        s.end_time > row.start_time
                    );

                    return (
                      <td
                        key={`${day}-${row.start_time}`}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => handleDropOnCell(day, row.start_time)}
                        className="p-2 border-r border-slate-200 last:border-r-0 min-h-[76px] hover:bg-slate-50/70 transition-colors"
                      >
                        {cellSessions.map((sess) => {
                          const isLab = sess.session_type === 'laboratory';
                          return (
                            <button
                              key={sess.id}
                              type="button"
                              draggable
                              onDragStart={() => setDraggedSession(sess)}
                              onClick={() => openSessionEditor(sess)}
                              title={`${sess.subject_code} ${sess.subject_name} | ${sess.faculty_name} | ${sess.room_name} (${sess.start_time}-${sess.end_time})`}
                              className={`w-full text-left rounded-xl border p-2.5 shadow-sm transition-all hover:shadow-md mb-1 last:mb-0 ${
                                isLab
                                  ? 'bg-emerald-500/15 border-emerald-400/35 hover:border-emerald-300/65'
                                  : 'bg-indigo-500/15 border-indigo-400/35 hover:border-cyan-400/60'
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
                                <span className="inline-flex items-center gap-1">
                                  <span
                                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                                      isLab
                                        ? 'bg-emerald-500/25 text-emerald-200'
                                        : 'bg-indigo-500/25 text-indigo-200'
                                    }`}
                                  >
                                    {isLab ? 'LAB (2h)' : 'LEC'}
                                  </span>
                                  <GripVertical className="w-3 h-3 text-slate-400" />
                                </span>
                              </div>
                              <div className="font-medium text-white truncate mt-0.5">
                                {sess.subject_name}
                              </div>
                              <div className="text-[11px] text-slate-300 mt-1 space-y-0.5">
                                <div>
                                  {viewMode === 'batch' ? sess.faculty_name : sess.batch_name}
                                </div>
                                <div className="font-medium text-slate-200">
                                  Room: {sess.room_name} • {sess.start_time}–{sess.end_time}
                                </div>
                              </div>
                            </button>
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
      )}

      {/* Session Detail & Manual Edit Modal */}
      <Modal
        open={Boolean(activeSession)}
        onClose={() => setActiveSession(null)}
        title={
          activeSession
            ? `${activeSession.subject_code} — ${activeSession.subject_name}`
            : 'Session Details'
        }
        subtitle={
          activeSession
            ? `Batch: ${activeSession.batch_name} • Type: ${activeSession.session_type.toUpperCase()} (${activeSession.duration_minutes} mins)`
            : undefined
        }
        maxWidthClass="max-w-2xl"
      >
        {activeSession && (
          <div className="space-y-5">
            {editConflicts.length > 0 && (
              <div
                role="alert"
                className="rounded-xl border border-rose-300 bg-rose-50 p-4 space-y-1.5"
              >
                <div className="text-sm font-semibold text-rose-800 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  Backend Validation Rejected Proposed Edit
                </div>
                <ul className="text-xs text-rose-700 list-disc list-inside space-y-1">
                  {editConflicts.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="ed-day" className="block text-sm font-medium text-slate-700 mb-1">
                  Day of Week
                </label>
                <select
                  id="ed-day"
                  value={editDay}
                  onChange={(e) => setEditDay(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {(gridData?.working_days || ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']).map(
                    (d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    )
                  )}
                </select>
              </div>
              <div>
                <label htmlFor="ed-time" className="block text-sm font-medium text-slate-700 mb-1">
                  Start Time
                </label>
                <select
                  id="ed-time"
                  value={editStartTime}
                  onChange={(e) => setEditStartTime(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {timeRows.map((r) => (
                    <option key={r.start_time} value={r.start_time}>
                      {r.start_time}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="ed-room" className="block text-sm font-medium text-slate-700 mb-1">
                  Assigned Room
                </label>
                <select
                  id="ed-room"
                  value={editRoomId}
                  onChange={(e) => setEditRoomId(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {rooms.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} ({r.room_type}, cap {r.capacity}, {r.operational_status})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="ed-fac" className="block text-sm font-medium text-slate-700 mb-1">
                  Assigned Faculty
                </label>
                <select
                  id="ed-fac"
                  value={editFacultyId}
                  onChange={(e) => setEditFacultyId(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {facultyList
                    .filter((f) => f.status === 'active' || f.id === editFacultyId)
                    .map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name}{f.status !== 'active' ? ' (Inactive)' : ''}
                      </option>
                    ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="ed-notes" className="block text-sm font-medium text-slate-700 mb-1">
                Session Notes
              </label>
              <input
                id="ed-notes"
                value={editNotes}
                onChange={(e) => setEditNotes(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="Optional administrative note..."
              />
            </div>

            {editAlternatives.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold text-indigo-700 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  Valid Conflict-Free Alternatives (Click to Apply)
                </div>
                <div className="max-h-40 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {editAlternatives.map((alt, i) => (
                    <button
                      key={i}
                      type="button"
                      disabled={savingEdit}
                      onClick={() => submitManualEdit(alt)}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-left text-xs hover:border-indigo-400 hover:bg-indigo-50"
                    >
                      <div className="font-semibold text-slate-900">
                        {alt.day_of_week} {alt.start_time}–{alt.end_time}
                      </div>
                      <div className="text-slate-600 mt-0.5">
                        Room: {alt.room_name} • {alt.faculty_name}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="flex justify-end gap-3 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setActiveSession(null)}
                className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Close
              </button>
              <button
                type="button"
                disabled={savingEdit}
                onClick={() => submitManualEdit()}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {savingEdit ? 'Validating...' : 'Validate & Save Changes'}
              </button>
            </div>
          </div>
        )}
      </Modal>

      <TimetableDeleteModal
        timetable={deletingTarget}
        departments={departments}
        deleting={deleting}
        onClose={() => setDeletingTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
