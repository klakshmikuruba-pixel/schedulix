import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Building2, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { schedulixApi, extractApiError } from '../services/api';
import type { Department } from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const deptSchema = z.object({
  code: z.string().min(2, 'Code must be at least 2 characters').max(20),
  name: z.string().min(2, 'Name is required').max(150),
  description: z.string().optional(),
  status: z.enum(['active', 'inactive']),
});

type DeptFormValues = z.infer<typeof deptSchema>;

export function DepartmentsPage(): React.ReactElement {
  const { notify } = useToast();
  const [items, setItems] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Department | null>(null);
  const [deleting, setDeleting] = useState<Department | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<DeptFormValues>({
    resolver: zodResolver(deptSchema),
    defaultValues: { code: '', name: '', description: '', status: 'active' },
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await schedulixApi.getDepartments(search || undefined);
      setItems(data);
    } catch (err) {
      notify('error', 'Failed to load departments', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [search, notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreate = () => {
    setEditing(null);
    reset({ code: '', name: '', description: '', status: 'active' });
    setModalOpen(true);
  };

  const openEdit = (dept: Department) => {
    setEditing(dept);
    reset({
      code: dept.code,
      name: dept.name,
      description: dept.description ?? '',
      status: dept.status,
    });
    setModalOpen(true);
  };

  const onSubmit = async (values: DeptFormValues) => {
    setSubmitting(true);
    try {
      if (editing) {
        await schedulixApi.updateDepartment(editing.id, values);
        notify('success', 'Department updated', `${values.code.toUpperCase()} saved.`);
      } else {
        await schedulixApi.createDepartment({
          ...values,
          description: values.description || null,
        });
        notify('success', 'Department created', `${values.code.toUpperCase()} added.`);
      }
      setModalOpen(false);
      await loadData();
    } catch (err) {
      notify('error', 'Operation failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!deleting) return;
    setSubmitting(true);
    try {
      await schedulixApi.deleteDepartment(deleting.id);
      notify('success', 'Department deleted', `${deleting.code} removed.`);
      setDeleting(null);
      await loadData();
    } catch (err) {
      notify('error', 'Cannot delete department', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Departments</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Manage academic departments, codes, and operational statuses.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Department
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4">
        <div className="relative max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <label htmlFor="dept-search" className="sr-only">
            Search departments
          </label>
          <input
            id="dept-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by code or name..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading departments..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Building2 className="w-6 h-6" />}
          title="No departments found"
          description="Create your first academic department or import departments via CSV."
          action={
            <button
              type="button"
              onClick={openCreate}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Add Department
            </button>
          }
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">Academic Departments</caption>
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th scope="col" className="px-5 py-3.5">Code</th>
                <th scope="col" className="px-5 py-3.5">Name</th>
                <th scope="col" className="px-5 py-3.5">Description</th>
                <th scope="col" className="px-5 py-3.5">Status</th>
                <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {items.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5 font-semibold text-indigo-700">{d.code}</td>
                  <td className="px-5 py-3.5 font-medium text-slate-900">{d.name}</td>
                  <td className="px-5 py-3.5 text-slate-600 max-w-md truncate">
                    {d.description || '—'}
                  </td>
                  <td className="px-5 py-3.5">
                    <StatusBadge value={d.status} />
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-1 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => openEdit(d)}
                      aria-label={`Edit ${d.name}`}
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleting(d)}
                      aria-label={`Delete ${d.name}`}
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
        title={editing ? `Edit Department: ${editing.code}` : 'Add Department'}
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="dept-code" className="block text-sm font-medium text-slate-700 mb-1">
                Department Code *
              </label>
              <input
                id="dept-code"
                {...register('code')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase"
                placeholder="CSE"
              />
              {errors.code && <p className="text-xs text-rose-600 mt-1">{errors.code.message}</p>}
            </div>
            <div>
              <label htmlFor="dept-status" className="block text-sm font-medium text-slate-700 mb-1">
                Status
              </label>
              <select
                id="dept-status"
                {...register('status')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="dept-name" className="block text-sm font-medium text-slate-700 mb-1">
              Department Name *
            </label>
            <input
              id="dept-name"
              {...register('name')}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              placeholder="Computer Science & Engineering"
            />
            {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name.message}</p>}
          </div>

          <div>
            <label htmlFor="dept-desc" className="block text-sm font-medium text-slate-700 mb-1">
              Description
            </label>
            <textarea
              id="dept-desc"
              rows={3}
              {...register('description')}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              placeholder="Core computing, algorithms, and systems engineering"
            />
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
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Department'}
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
        title="Delete Department"
        message={`Are you sure you want to delete "${deleting?.name}" (${deleting?.code})? Departments with linked batches, subjects, or faculty cannot be deleted.`}
        confirmLabel="Delete"
      />
    </div>
  );
}
