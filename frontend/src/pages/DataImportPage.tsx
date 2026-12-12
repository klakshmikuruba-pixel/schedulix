import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Upload,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { CsvImportPreview } from '../types';
import { useToast } from '../contexts/ToastContext';

const ENTITY_OPTIONS = [
  { value: 'departments', label: '1. Departments' },
  { value: 'rooms', label: '2. Classrooms & Labs' },
  { value: 'batches', label: '3. Student Batches' },
  { value: 'subjects', label: '4. Subjects' },
  { value: 'faculty', label: '5. Faculty' },
  { value: 'faculty_availability', label: '6. Faculty Availability' },
];

export function DataImportPage(): React.ReactElement {
  const { notify } = useToast();
  const [entityType, setEntityType] = useState('departments');
  const [file, setFile] = useState<File | null>(null);
  const [templates, setTemplates] = useState<
    Array<{ entity_type: string; headers: string[]; download_url: string }>
  >([]);
  const [preview, setPreview] = useState<CsvImportPreview | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [importSummary, setImportSummary] = useState<{
    imported_count: number;
    rejected_count: number;
    message: string;
    error_csv: string;
  } | null>(null);

  useEffect(() => {
    schedulixApi
      .getImportTemplates()
      .then((res) => setTemplates(res.templates))
      .catch(() => {});
  }, []);

  const handlePreview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      notify('error', 'No CSV selected', 'Please choose a .csv file to preview.');
      return;
    }
    setLoading(true);
    setImportSummary(null);
    try {
      const data = await schedulixApi.previewCsvImport(entityType, file);
      setPreview(data);
      notify(
        'info',
        'CSV validated',
        `${data.valid_count} valid row(s), ${data.invalid_count} rejected row(s).`
      );
    } catch (err) {
      setPreview(null);
      notify('error', 'Preview failed', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async () => {
    if (!preview) return;
    setConfirming(true);
    try {
      const res = await schedulixApi.confirmCsvImport(preview.preview_id);
      setImportSummary(res);
      setPreview(null);
      setFile(null);
      notify('success', 'Import complete', res.message);
    } catch (err) {
      notify('error', 'Import failed', extractApiError(err).message);
    } finally {
      setConfirming(false);
    }
  };

  const downloadTemplate = async () => {
    try {
      const blob = await schedulixApi.downloadImportTemplate(entityType);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${entityType}_template.csv`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      notify('error', 'Template download failed', extractApiError(err).message);
    }
  };

  const downloadErrorCsv = (csvText: string) => {
    const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${entityType}_import_errors.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const activeTemplate = templates.find((t) => t.entity_type === entityType);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">CSV Data Import</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Upload institutional CSV files, inspect row-level validation, and confirm clean imports.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handlePreview}
          className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="csv-entity" className="block text-sm font-medium text-slate-700 mb-1">
                Target Entity Type
              </label>
              <select
                id="csv-entity"
                value={entityType}
                onChange={(e) => {
                  setEntityType(e.target.value);
                  setPreview(null);
                  setImportSummary(null);
                }}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {ENTITY_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="csv-file" className="block text-sm font-medium text-slate-700 mb-1">
                Select CSV File
              </label>
              <input
                id="csv-file"
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="w-full rounded-xl border border-indigo-400/30 bg-[#080d21] text-slate-200 px-3 py-1.5 text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-500/25 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-indigo-200"
              />
            </div>
          </div>

          {activeTemplate && (
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 text-xs text-slate-600">
              <span className="font-semibold text-slate-800">Expected Headers: </span>
              <code className="font-mono">{activeTemplate.headers.join(', ')}</code>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={loading || !file}
              className="sx-gradient-btn inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
            >
              <Upload className="w-4 h-4" />
              {loading ? 'Validating CSV...' : 'Upload & Preview'}
            </button>
            <button
              type="button"
              onClick={downloadTemplate}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <Download className="w-4 h-4" />
              Download {entityType} Template
            </button>
          </div>
        </form>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-slate-900">
            <FileSpreadsheet className="w-5 h-5 text-indigo-600" />
            Import Sequence Guide
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">
            Import records in dependency order so foreign-key references resolve cleanly:
          </p>
          <ol className="text-xs text-slate-700 space-y-1.5 list-decimal list-inside">
            <li>Departments</li>
            <li>Classrooms &amp; Labs</li>
            <li>Student Batches</li>
            <li>Subjects</li>
            <li>Faculty (links qualified subject codes)</li>
            <li>Faculty Availability</li>
          </ol>
        </div>
      </div>

      {importSummary && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 mt-0.5 shrink-0" />
            <div>
              <h2 className="text-sm font-semibold text-emerald-900">{importSummary.message}</h2>
              <p className="text-xs text-emerald-800 mt-0.5">
                Imported: {importSummary.imported_count} • Rejected: {importSummary.rejected_count}
              </p>
            </div>
          </div>
          {importSummary.error_csv && (
            <button
              type="button"
              onClick={() => downloadErrorCsv(importSummary.error_csv)}
              className="inline-flex items-center gap-2 rounded-xl bg-white border border-emerald-300 px-3.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
            >
              <Download className="w-3.5 h-3.5" />
              Download Error CSV
            </button>
          )}
        </div>
      )}

      {preview && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                Import Preview — {preview.entity_type}
              </h2>
              <p className="text-sm text-slate-600 mt-0.5">
                Total rows: <strong>{preview.total_rows}</strong> • Valid:{' '}
                <strong className="text-emerald-700">{preview.valid_count}</strong> • Rejected:{' '}
                <strong className="text-rose-700">{preview.invalid_count}</strong>
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {preview.error_csv && (
                <button
                  type="button"
                  onClick={() => downloadErrorCsv(preview.error_csv)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download Error CSV
                </button>
              )}
              <button
                type="button"
                disabled={!preview.can_confirm || confirming}
                onClick={handleConfirm}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CheckCircle2 className="w-4 h-4" />
                {confirming ? 'Importing...' : `Confirm Import (${preview.valid_count} valid)`}
              </button>
            </div>
          </div>

          {preview.invalid_rows.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-rose-700 flex items-center gap-1.5">
                <AlertCircle className="w-4 h-4" />
                Row-Level Validation Errors ({preview.invalid_rows.length})
              </h3>
              <div className="max-h-56 overflow-y-auto rounded-xl border border-rose-200 bg-rose-50/50 divide-y divide-rose-100">
                {preview.invalid_rows.map((err) => (
                  <div key={err.row_number} className="px-4 py-2.5 text-xs">
                    <span className="font-semibold text-rose-800">Row {err.row_number}:</span>{' '}
                    <span className="text-rose-700">{err.errors.join(' | ')}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {preview.valid_rows.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-800">
                Valid Records Ready for Import ({preview.valid_count})
              </h3>
              <div className="overflow-x-auto rounded-xl border border-slate-200 max-h-64">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="bg-slate-50 border-b border-slate-200">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-semibold text-slate-600">Row</th>
                      {Object.keys(preview.valid_rows[0].raw).map((h) => (
                        <th key={h} scope="col" className="px-3 py-2 font-semibold text-slate-600">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {preview.valid_rows.map((r) => (
                      <tr key={r.row_number}>
                        <td className="px-3 py-2 font-medium text-slate-500">{r.row_number}</td>
                        {Object.values(r.raw).map((val, i) => (
                          <td key={i} className="px-3 py-2 text-slate-800 whitespace-nowrap">
                            {val || '—'}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
