import React, { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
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
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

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
      })
      .catch((err) => notify('error', 'Failed to load export data', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  if (loading) return <LoadingSpinner label="Loading export options..." />;

  const handleDownloadPdf = async () => {
    if (!selectedTimetableId) return;
    setDownloading(true);
    try {
      const blob = await schedulixApi.downloadPdfExport(
        selectedTimetableId,
        pdfScope,
        pdfEntityId ? Number(pdfEntityId) : undefined
      );
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `schedulix_timetable_${selectedTimetableId}_${pdfScope}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      notify('success', 'PDF downloaded', 'Timetable PDF generated successfully.');
    } catch (err) {
      notify('error', 'PDF export failed', extractApiError(err).message);
    } finally {
      setDownloading(false);
    }
  };

  const pdfEntities =
    pdfScope === 'batch'
      ? batches.map((b) => ({ id: b.id, label: b.name }))
      : pdfScope === 'faculty'
      ? faculty.map((f) => ({ id: f.id, label: f.name }))
      : pdfScope === 'room'
      ? rooms.map((r) => ({ id: r.id, label: `${r.name} (${r.building})` }))
      : departments.map((d) => ({ id: d.id, label: `${d.code} — ${d.name}` }));

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Download className="w-6 h-6 text-indigo-600" />
          Export Center
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Download formatted ReportLab PDF timetables for batches, faculty, rooms, or departments.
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

      <div className="max-w-xl">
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

          <button
            type="button"
            disabled={!selectedTimetableId || downloading}
            onClick={handleDownloadPdf}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:bg-slate-300"
          >
            <Download className="w-4 h-4" />
            {downloading ? 'Generating PDF...' : 'Download PDF Schedule'}
          </button>
        </div>
      </div>
    </div>
  );
}
