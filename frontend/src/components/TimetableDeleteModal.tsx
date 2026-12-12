import React from 'react';
import { AlertTriangle, Trash2 } from 'lucide-react';
import type { AcademicYear, Department, Semester, Timetable } from '../types';
import { Modal } from './Modal';
import { StatusBadge } from './StatusBadge';

interface TimetableDeleteModalProps {
  timetable: Timetable | null;
  years?: AcademicYear[];
  semesters?: Semester[];
  departments?: Department[];
  deleting: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export function TimetableDeleteModal({
  timetable,
  years = [],
  semesters = [],
  departments = [],
  deleting,
  onClose,
  onConfirm,
}: TimetableDeleteModalProps): React.ReactElement {
  if (!timetable) {
    return (
      <Modal open={false} onClose={onClose} title="Delete Timetable">
        <div />
      </Modal>
    );
  }

  const yearLabel =
    timetable.academic_year_name ||
    years.find((y) => y.id === timetable.academic_year_id)?.name ||
    'Not specified';

  const semObj = semesters.find((s) => s.id === timetable.semester_id);
  const semLabel =
    timetable.semester_name ||
    (semObj ? `Sem ${semObj.semester_number} — ${semObj.name}` : 'All / Unspecified');

  const deptObj = departments.find((d) => d.id === timetable.department_id);
  const deptLabel =
    timetable.department_name ||
    (deptObj ? `${deptObj.code} — ${deptObj.name}` : 'All Active Departments');

  const batchLabel =
    timetable.batch_names && timetable.batch_names.length > 0
      ? timetable.batch_names.join(', ')
      : 'None / All scoped batches';

  return (
    <Modal open={Boolean(timetable)} onClose={onClose} title="Confirm Timetable Deletion">
      <div className="space-y-4">
        <div className="flex items-start gap-3 rounded-xl border border-rose-400/35 bg-rose-500/15 p-3.5 text-sm text-rose-200">
          <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold text-white">
              This will permanently remove the selected timetable and its scheduled sessions.
            </p>
            <p className="text-xs text-rose-200/90">
              Departments, batches, subjects, faculty, rooms, and historical audit logs will be preserved.
              {timetable.status === 'published' &&
                ' This timetable is currently Published and will immediately disappear from the Student Portal and Faculty timetables.'}
            </p>
          </div>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-indigo-400/20 bg-slate-900/60 p-4 text-xs">
          <div>
            <dt className="text-slate-400 font-medium">Timetable Name</dt>
            <dd className="text-white font-semibold mt-0.5">
              {timetable.name} (v{timetable.version})
            </dd>
          </div>
          <div>
            <dt className="text-slate-400 font-medium">Current Status</dt>
            <dd className="mt-0.5">
              <StatusBadge value={timetable.status} />
            </dd>
          </div>
          <div>
            <dt className="text-slate-400 font-medium">Academic Year</dt>
            <dd className="text-slate-100 font-medium mt-0.5">{yearLabel}</dd>
          </div>
          <div>
            <dt className="text-slate-400 font-medium">Semester</dt>
            <dd className="text-slate-100 font-medium mt-0.5">
              {timetable.semester_number ? `Sem ${timetable.semester_number} — ${semLabel}` : semLabel}
            </dd>
          </div>
          <div>
            <dt className="text-slate-400 font-medium">Department</dt>
            <dd className="text-slate-100 font-medium mt-0.5">{deptLabel}</dd>
          </div>
          <div>
            <dt className="text-slate-400 font-medium">Batch(es)</dt>
            <dd className="text-slate-100 font-medium mt-0.5">{batchLabel}</dd>
          </div>
        </dl>

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            disabled={deleting}
            onClick={onClose}
            className="rounded-xl border border-indigo-400/25 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-white/10 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={deleting}
            onClick={onConfirm}
            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-500 disabled:opacity-60"
          >
            <Trash2 className="w-4 h-4" />
            {deleting ? 'Deleting...' : 'Delete Timetable'}
          </button>
        </div>
      </div>
    </Modal>
  );
}
