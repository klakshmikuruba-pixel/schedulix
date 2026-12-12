import React, { useEffect, useState } from 'react';
import { Calendar, Download, FileText } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { Batch, Department, Faculty, Room, Timetable } from '../types';
import { useToast } from '../contexts/ToastContext';
import { LoadingSpinner } from '../components/StateFeedback';

export function ExportCenterPage(): React.ReactElement {
  const { notify } = useToast();
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selectedTimetableId, setSelectedTimetableId] = useState<number>(0);
  const [pdfScope, setPdfScope] = useState<'batch' | 'faculty' | 'room' | 'department'>('batch');
  const [pdfEntityId, setPdfEntityId] = useState<string>('');
  const [icsScope, setIcsScope] = useState<'batch' | 'faculty'>('batch');
  const [icsEntityId, setIcsEntityId] = useState<string>('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      schedulixApi.getTimetables(),
      schedulixApi.getBatches(),
      schedulixApi.getFaculty(),
      schedulixApi.getRooms(),
      schedulixApi.getDepartments(),
    ])
      .then(([tt, b, f, r, d]) => {
        setTimetables(tt);
        setBatches(b);
        setFaculty(f);
        setRooms(r);
        setDepartments(d);
        const preferred = tt.find((x) => x.status === 'published') || tt[0];
        if (preferred) setSelectedTimetableId(preferred.id);
        if (b[0]) setIcsEntityId(String(b[0].id));
      })
      .catch((err) => notify('error', 'Failed to load export data', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  if (loading) return <LoadingSpinner label="Loading export options..." />;

  const pdfEntities =
    pdfScope === 'batch'
      ? batches.map((b) => ({ id: b.id, label: b.name }))
      : pdfScope === 'faculty'
      ? faculty.map((f) => ({ id: f.id, label: f.name }))
      : pdfScope === 'room'
      ? rooms.map((r) => ({ id: r.id, label: `${r.name} (${r.building})` }))
      : departments.map((d) => ({ id: d.id, label: `${d.code} — ${d.name}` }));

  const icsEntities =
    icsScope === 'batch'
      ? batches.map((b) => ({ id: b.id, label: b.name }))
      : faculty.map((f) => ({ id: f.id, label: f.name }));

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Download className="w-6 h-6 text-indigo-600" />
          Export Center
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Download formatted ReportLab PDF timetables and RFC 5545 ICS calendar feeds.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
        <label htmlFor="exp-tt" className="block text-sm font-medium text-slate-700 mb-1.5">
          Select Timetable Version
        </label>
        <select
          id="exp-tt"
          value={selectedTimetableId}
          onChange={(e) => setSelectedTimetableId(Number(e.target.value))}
          className="w-full max-w-md rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          {timetables.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name} (v{t.version} — {t.status})
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <FileText className="w-5 h-5 text-rose-600" />
            PDF Timetable Export (ReportLab)
          </div>
          <div>
            <label htmlFor="pdf-scope" className="block text-sm font-medium text-slate-700 mb-1">
              Scope
            </label>
            <select
              id="pdf-scope"
              value={pdfScope}
              onChange={(e) => {
                setPdfScope(e.target.value as 'batch' | 'faculty' | 'room' | 'department');
                setPdfEntityId('');
              }}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="batch">Student Batch (Individual or All)</option>
              <option value="faculty">Faculty Member (Individual or All)</option>
              <option value="room">Classroom / Lab (Individual or All)</option>
              <option value="department">Complete Department</option>
            </select>
          </div>
          <div>
            <label htmlFor="pdf-entity" className="block text-sm font-medium text-slate-700 mb-1">
              Filter Entity (optional)
            </label>
            <select
              id="pdf-entity"
              value={pdfEntityId}
              onChange={(e) => setPdfEntityId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All in Scope</option>
              {pdfEntities.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <a
            href={
              selectedTimetableId
                ? schedulixApi.getPdfExportUrl(
                    selectedTimetableId,
                    pdfScope,
                    pdfEntityId ? Number(pdfEntityId) : undefined
                  )
                : '#'
            }
            target="_blank"
            rel="noreferrer"
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white ${
              selectedTimetableId
                ? 'bg-indigo-600 hover:bg-indigo-700'
                : 'bg-slate-300 pointer-events-none'
            }`}
          >
            <Download className="w-4 h-4" />
            Download PDF Schedule
          </a>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Calendar className="w-5 h-5 text-emerald-600" />
            ICS Calendar Export (RFC 5545)
          </div>
          <div>
            <label htmlFor="ics-scope" className="block text-sm font-medium text-slate-700 mb-1">
              Calendar Scope
            </label>
            <select
              id="ics-scope"
              value={icsScope}
              onChange={(e) => {
                const next = e.target.value as 'batch' | 'faculty';
                setIcsScope(next);
                setIcsEntityId(
                  next === 'batch'
                    ? String(batches[0]?.id || '')
                    : String(faculty[0]?.id || '')
                );
              }}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="batch">Batch Calendar</option>
              <option value="faculty">Faculty Calendar</option>
            </select>
          </div>
          <div>
            <label htmlFor="ics-entity" className="block text-sm font-medium text-slate-700 mb-1">
              Select {icsScope === 'batch' ? 'Batch' : 'Faculty'}
            </label>
            <select
              id="ics-entity"
              value={icsEntityId}
              onChange={(e) => setIcsEntityId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              {icsEntities.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <a
            href={
              selectedTimetableId
                ? schedulixApi.getIcsExportUrl(
                    selectedTimetableId,
                    icsScope,
                    icsEntityId ? Number(icsEntityId) : undefined
                  )
                : '#'
            }
            target="_blank"
            rel="noreferrer"
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white ${
              selectedTimetableId
                ? 'bg-emerald-600 hover:bg-emerald-700'
                : 'bg-slate-300 pointer-events-none'
            }`}
          >
            <Download className="w-4 h-4" />
            Download ICS Calendar
          </a>
        </div>
      </div>
    </div>
  );
}
