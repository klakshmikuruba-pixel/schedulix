import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { GraduationCap, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { AcademicYear, Batch, Department, Semester } from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const batchSchema = z.object({
  name: z.string().min(2, 'Batch name is required').max(120),
  department_id: z.coerce.number().min(1, 'Department is required'),
  academic_year_id: z.coerce.number().min(1, 'Academic year is required'),
  semester_id: z.coerce.number().min(1, 'Semester is required'),
  section: z.string().min(1, 'Section is required').max(20),
  student_count: z.coerce.number().min(1, 'Must be at least 1').max(500),
  status: z.enum(['active', 'inactive']),
});

type BatchFormValues = z.infer<typeof batchSchema>;

export function BatchesPage(): React.ReactElement {
  const { notify } = useToast();
  const [batches, setBatches] = useState<Batch[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState<string>('');
  const [semFilter, setSemFilter] = useState<string>('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Batch | null>(null);
  const [deleting, setDeleting] = useState<Batch | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<BatchFormValues>({
    resolver: zodResolver(batchSchema),
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [bData, dData, yData, sData] = await Promise.all([
        schedulixApi.getBatches({
          department_id: deptFilter ? Number(deptFilter) : undefined,
          semester_id: semFilter ? Number(semFilter) : undefined,
          search: search || undefined,
        }),
        schedulixApi.getDepartments(),
        schedulixApi.getAcademicYears(),
        schedulixApi.getSemesters(),
      ]);
      setBatches(bData);
      setDepartments(dData);
      setYears(yData);
      setSemesters(sData);
    } catch (err) {
      notify('error', 'Failed to load batches', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [deptFilter, semFilter, search, notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreate = () => {
    setEditing(null);
    const defaultSem = semesters.find((s) => s.is_current) || semesters[0];
    const defaultYear = years.find((y) => y.is_current) || years[0];
    reset({
      name: '',
      department_id: departments[0]?.id ?? 0,
      academic_year_id: defaultYear?.id ?? 0,
      semester_id: defaultSem?.id ?? 0,
      section: 'A',
      student_count: 55,
      status: 'active',
    });
    setModalOpen(true);
  };

  const openEdit = (b: Batch) => {
    setEditing(b);
    reset({
      name: b.name,
      department_id: b.department_id,
      academic_year_id: b.academic_year_id,
      semester_id: b.semester_id,
      section: b.section,
      student_count: b.student_count,
      status: b.status,
    });
    setModalOpen(true);
  };

  const onSubmit = async (values: BatchFormValues) => {
    setSubmitting(true);
    try {
      if (editing) {
        await schedulixApi.updateBatch(editing.id, values);
        notify('success', 'Batch updated', `${values.name} saved.`);
      } else {
        await schedulixApi.createBatch(values);
        notify('success', 'Batch created', `${values.name} added.`);
      }
      setModalOpen(false);
      await loadData();
    } catch (err) {
      notify('error', 'Save failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!deleting) return;
    setSubmitting(true);
    try {
      await schedulixApi.deleteBatch(deleting.id);
      notify('success', 'Batch deleted', `${deleting.name} removed.`);
      setDeleting(null);
      await loadData();
    } catch (err) {
      notify('error', 'Delete blocked', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student Batches</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Configure academic cohorts, sections, semesters, and batch strengths.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Batch
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <label htmlFor="batch-search" className="sr-only">
            Search batches
          </label>
          <input
            id="batch-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search batch or section..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="batch-dept-filter" className="sr-only">
            Filter by department
          </label>
          <select
            id="batch-dept-filter"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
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
          <label htmlFor="batch-sem-filter" className="sr-only">
            Filter by semester
          </label>
          <select
            id="batch-sem-filter"
            value={semFilter}
            onChange={(e) => setSemFilter(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Semesters (1–8)</option>
            {semesters.map((s) => (
              <option key={s.id} value={s.id}>
                Sem {s.semester_number} — {s.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading batches..." />
      ) : batches.length === 0 ? (
        <EmptyState
          icon={<GraduationCap className="w-6 h-6" />}
          title="No batches found"
          description="Add a student batch or import batches via CSV."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">Student Batches</caption>
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th scope="col" className="px-5 py-3.5">Batch Name</th>
                <th scope="col" className="px-5 py-3.5">Department</th>
                <th scope="col" className="px-5 py-3.5">Academic Year</th>
                <th scope="col" className="px-5 py-3.5">Semester</th>
                <th scope="col" className="px-5 py-3.5">Section</th>
                <th scope="col" className="px-5 py-3.5">Strength</th>
                <th scope="col" className="px-5 py-3.5">Status</th>
                <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5 font-semibold text-slate-900">{b.name}</td>
                  <td className="px-5 py-3.5 text-slate-700">{b.department_code || b.department_name}</td>
                  <td className="px-5 py-3.5 text-slate-600">{b.academic_year_name}</td>
                  <td className="px-5 py-3.5 text-slate-600">
                    {b.semester_name} (Sem {b.semester_number})
                  </td>
                  <td className="px-5 py-3.5 text-slate-700">{b.section}</td>
                  <td className="px-5 py-3.5 font-medium text-slate-900">{b.student_count}</td>
                  <td className="px-5 py-3.5">
                    <StatusBadge value={b.status} />
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-1 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => openEdit(b)}
                      aria-label={`Edit ${b.name}`}
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleting(b)}
                      aria-label={`Delete ${b.name}`}
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit Batch: ${editing.name}` : 'Add Student Batch'}
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="b-name" className="block text-sm font-medium text-slate-700 mb-1">
              Batch Name *
            </label>
            <input
              id="b-name"
              {...register('name')}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              placeholder="CSE-3A"
            />
            {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name.message}</p>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="b-dept" className="block text-sm font-medium text-slate-700 mb-1">
                Department *
              </label>
              <select
                id="b-dept"
                {...register('department_id')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="b-year" className="block text-sm font-medium text-slate-700 mb-1">
                Academic Year *
              </label>
              <select
                id="b-year"
                {...register('academic_year_id')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {years.map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="b-sem" className="block text-sm font-medium text-slate-700 mb-1">
                Semester *
              </label>
              <select
                id="b-sem"
                {...register('semester_id')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {semesters.map((s) => (
                  <option key={s.id} value={s.id}>
                    Sem {s.semester_number} — {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="b-sec" className="block text-sm font-medium text-slate-700 mb-1">
                Section *
              </label>
              <input
                id="b-sec"
                {...register('section')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase"
              />
            </div>
            <div>
              <label htmlFor="b-count" className="block text-sm font-medium text-slate-700 mb-1">
                Student Count *
              </label>
              <input
                id="b-count"
                type="number"
                {...register('student_count')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.student_count && (
                <p className="text-xs text-rose-600 mt-1">{errors.student_count.message}</p>
              )}
            </div>
          </div>

          <div>
            <label htmlFor="b-status" className="block text-sm font-medium text-slate-700 mb-1">
              Status
            </label>
            <select
              id="b-status"
              {...register('status')}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Batch'}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        destructive
        loading={submitting}
        title="Delete Batch"
        message={`Delete batch "${deleting?.name}"? Batches referenced by existing timetable sessions cannot be deleted.`}
        confirmLabel="Delete"
      />
    </div>
  );
}
