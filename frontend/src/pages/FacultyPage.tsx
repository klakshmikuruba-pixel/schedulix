import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  KeyRound,
  Pencil,
  Plus,
  Search,
  Trash2,
  UserCheck,
  UserX,
  Users,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { Department, Faculty, Subject } from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

const facultySchema = z.object({
  name: z.string().min(2, 'Name is required').max(150),
  email: z.string().email('Valid email required'),
  department_id: z.coerce.number().min(1),
  designation: z.string().min(2),
  max_weekly_workload: z.coerce.number().min(1).max(45),
  preferred_time_window: z.string().optional(),
  status: z.enum(['active', 'inactive']),
});

type FacultyFormValues = z.infer<typeof facultySchema>;

export function FacultyPage(): React.ReactElement {
  const { notify } = useToast();
  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Faculty | null>(null);
  const [deleting, setDeleting] = useState<Faculty | null>(null);
  const [deactivating, setDeactivating] = useState<Faculty | null>(null);
  const [reactivating, setReactivating] = useState<Faculty | null>(null);
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<number[]>([]);
  const [unavailableDays, setUnavailableDays] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [accountTarget, setAccountTarget] = useState<Faculty | null>(null);
  const [accountPassword, setAccountPassword] = useState('');
  const [accountActive, setAccountActive] = useState(true);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FacultyFormValues>({
    resolver: zodResolver(facultySchema),
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [fData, dData, sData] = await Promise.all([
        schedulixApi.getFaculty({
          department_id: deptFilter ? Number(deptFilter) : undefined,
          status: statusFilter || undefined,
          search: search || undefined,
        }),
        schedulixApi.getDepartments(),
        schedulixApi.getSubjects(),
      ]);
      setFaculty(fData);
      setDepartments(dData);
      setSubjects(sData);
    } catch (err) {
      notify('error', 'Failed to load faculty', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [deptFilter, statusFilter, search, notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreate = () => {
    setEditing(null);
    setSelectedSubjectIds([]);
    setUnavailableDays([]);
    reset({
      name: '',
      email: '',
      department_id: departments[0]?.id ?? 0,
      designation: 'Assistant Professor',
      max_weekly_workload: 18,
      preferred_time_window: '',
      status: 'active',
    });
    setModalOpen(true);
  };

  const openEdit = (f: Faculty) => {
    setEditing(f);
    setSelectedSubjectIds(f.qualified_subject_ids);
    setUnavailableDays(f.unavailable_days);
    reset({
      name: f.name,
      email: f.email,
      department_id: f.department_id,
      designation: f.designation,
      max_weekly_workload: f.max_weekly_workload,
      preferred_time_window: f.preferred_time_window || '',
      status: f.status,
    });
    setModalOpen(true);
  };

  const toggleSubj = (sid: number) => {
    setSelectedSubjectIds((prev) =>
      prev.includes(sid) ? prev.filter((id) => id !== sid) : [...prev, sid]
    );
  };

  const toggleDay = (day: string) => {
    setUnavailableDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const onSubmit = async (values: FacultyFormValues) => {
    setSubmitting(true);
    const payload = {
      ...values,
      preferred_time_window: values.preferred_time_window || null,
      qualified_subject_ids: selectedSubjectIds,
      unavailable_days: unavailableDays,
    };
    try {
      if (editing) {
        await schedulixApi.updateFaculty(editing.id, payload);
        notify('success', 'Faculty updated', `${values.name} saved.`);
      } else {
        await schedulixApi.createFaculty(payload);
        notify('success', 'Faculty added', `${values.name} created.`);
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
      await schedulixApi.deleteFaculty(deleting.id);
      notify('success', 'Faculty deleted', `${deleting.name} permanently removed.`);
      setDeleting(null);
      await loadData();
    } catch (err) {
      notify('error', 'Delete blocked', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeactivate = async () => {
    if (!deactivating) return;
    setSubmitting(true);
    try {
      await schedulixApi.deactivateFaculty(deactivating.id);
      notify(
        'success',
        'Faculty deactivated',
        `${deactivating.name} is now inactive. Portal login is disabled and historical records remain preserved.`
      );
      setDeactivating(null);
      await loadData();
    } catch (err) {
      notify('error', 'Deactivation failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleReactivate = async () => {
    if (!reactivating) return;
    setSubmitting(true);
    try {
      await schedulixApi.reactivateFaculty(reactivating.id);
      notify(
        'success',
        'Faculty reactivated',
        `${reactivating.name} is active again and existing login credentials are restored.`
      );
      setReactivating(null);
      await loadData();
    } catch (err) {
      notify('error', 'Reactivation failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const openAccountModal = (f: Faculty) => {
    setAccountTarget(f);
    setAccountPassword('');
    setAccountActive(true);
  };

  const handleSaveAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accountTarget) return;
    if (accountPassword.length < 6) {
      notify('error', 'Invalid password', 'Password must be at least 6 characters.');
      return;
    }
    setSubmitting(true);
    try {
      await schedulixApi.provisionFacultyAccount(accountTarget.id, {
        password: accountPassword,
        is_active: accountActive,
      });
      notify(
        'success',
        'Faculty login saved',
        `${accountTarget.email} can now log in to the Faculty Portal.`
      );
      setAccountTarget(null);
      setAccountPassword('');
      await loadData();
    } catch (err) {
      notify('error', 'Account setup failed', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Faculty Directory</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Manage faculty qualifications, weekly workload caps, and availability constraints.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Faculty
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <label htmlFor="fac-search" className="sr-only">
            Search faculty
          </label>
          <input
            id="fac-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, email, or designation..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          aria-label="Filter by department"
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
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading faculty..." />
      ) : faculty.length === 0 ? (
        <EmptyState
          icon={<Users className="w-6 h-6" />}
          title="No faculty members found"
          description="Add faculty members or import faculty records via CSV."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">Faculty Directory</caption>
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th scope="col" className="px-5 py-3.5">Faculty</th>
                <th scope="col" className="px-5 py-3.5">Email</th>
                <th scope="col" className="px-5 py-3.5">Department</th>
                <th scope="col" className="px-5 py-3.5">Subjects &amp; Load</th>
                <th scope="col" className="px-5 py-3.5">Status</th>
                <th scope="col" className="px-5 py-3.5">Login Status</th>
                <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {faculty.map((f) => (
                <tr key={f.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5">
                    <div className="font-semibold text-slate-900">{f.name}</div>
                    <div className="text-xs text-slate-500">{f.designation}</div>
                  </td>
                  <td className="px-5 py-3.5 text-xs text-slate-700 font-mono">{f.email}</td>
                  <td className="px-5 py-3.5 text-slate-700">{f.department_name}</td>
                  <td className="px-5 py-3.5">
                    <div className="text-xs font-medium text-slate-800 mb-1">
                      {f.max_weekly_workload} hrs/wk
                      {f.unavailable_days.length > 0 && (
                        <span className="text-slate-500 font-normal">
                          {' '}• Off: {f.unavailable_days.join(', ')}
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {f.qualified_subjects.map((s) => (
                        <span
                          key={s.id}
                          className="rounded-md bg-indigo-50 text-indigo-700 px-2 py-0.5 text-xs font-medium"
                        >
                          {s.code}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-3.5">
                    <StatusBadge value={f.status} />
                  </td>
                  <td className="px-5 py-3.5">
                    {f.status !== 'active' ? (
                      <span className="inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200">
                        {f.has_account ? 'Blocked (Inactive)' : 'No Login'}
                      </span>
                    ) : (
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          f.has_account
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {f.has_account ? 'Login Enabled' : 'No Login'}
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-1 whitespace-nowrap">
                    {f.status === 'active' && !f.has_account ? (
                      <button
                        type="button"
                        onClick={() => openAccountModal(f)}
                        aria-label={`Create login for ${f.name}`}
                        title="Create Faculty Portal Login"
                        className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                      >
                        <KeyRound className="w-3.5 h-3.5" />
                        Create Login
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => openAccountModal(f)}
                        aria-label={`Manage login for ${f.name}`}
                        title="Manage Faculty Portal Login"
                        className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-emerald-600"
                      >
                        <KeyRound className="w-4 h-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => openEdit(f)}
                      aria-label={`Edit ${f.name}`}
                      title="Edit Faculty"
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    {f.status === 'active' ? (
                      <button
                        type="button"
                        onClick={() => setDeactivating(f)}
                        aria-label={`Deactivate ${f.name}`}
                        title="Deactivate Faculty"
                        className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                      >
                        <UserX className="w-3.5 h-3.5" />
                        Deactivate
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setReactivating(f)}
                        aria-label={`Reactivate ${f.name}`}
                        title="Reactivate Faculty"
                        className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                      >
                        <UserCheck className="w-3.5 h-3.5" />
                        Reactivate
                      </button>
                    )}
                    {f.can_delete !== false ? (
                      <button
                        type="button"
                        onClick={() => setDeleting(f)}
                        aria-label={`Delete ${f.name}`}
                        title="Permanently Delete Unused Faculty"
                        className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          notify(
                            'error',
                            'Permanent deletion blocked',
                            f.delete_block_reason ||
                              `${f.name} has historical records. Use Deactivate instead.`
                          )
                        }
                        aria-label={`Delete blocked for ${f.name}`}
                        title={
                          f.delete_block_reason ||
                          'Cannot delete because historical records exist. Deactivate instead.'
                        }
                        className="inline-flex items-center rounded-lg p-2 text-slate-300 hover:bg-slate-100 hover:text-slate-500 cursor-not-allowed"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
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
        title={editing ? `Edit Faculty: ${editing.name}` : 'Add Faculty Member'}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="f-name" className="block text-sm font-medium text-slate-700 mb-1">
                Full Name *
              </label>
              <input
                id="f-name"
                {...register('name')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name.message}</p>}
            </div>
            <div>
              <label htmlFor="f-email" className="block text-sm font-medium text-slate-700 mb-1">
                Email *
              </label>
              <input
                id="f-email"
                type="email"
                {...register('email')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.email && <p className="text-xs text-rose-600 mt-1">{errors.email.message}</p>}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="f-dept" className="block text-sm font-medium text-slate-700 mb-1">
                Department
              </label>
              <select
                id="f-dept"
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
              <label htmlFor="f-desig" className="block text-sm font-medium text-slate-700 mb-1">
                Designation
              </label>
              <input
                id="f-desig"
                {...register('designation')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="f-load" className="block text-sm font-medium text-slate-700 mb-1">
                Max Weekly Hrs
              </label>
              <input
                id="f-load"
                type="number"
                {...register('max_weekly_workload')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="f-pref" className="block text-sm font-medium text-slate-700 mb-1">
                Preferred Time Window
              </label>
              <select
                id="f-pref"
                {...register('preferred_time_window')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="">No Preference</option>
                <option value="morning">Morning (Before Lunch)</option>
                <option value="afternoon">Afternoon (After Lunch)</option>
              </select>
            </div>
            <div>
              <label htmlFor="f-status" className="block text-sm font-medium text-slate-700 mb-1">
                Status
              </label>
              <select
                id="f-status"
                {...register('status')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>

          <div>
            <p className="block text-sm font-medium text-slate-700 mb-1.5">Unavailable Days</p>
            <div className="flex flex-wrap gap-2">
              {DAYS.map((day) => (
                <label
                  key={day}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-xs cursor-pointer hover:bg-slate-50"
                >
                  <input
                    type="checkbox"
                    checked={unavailableDays.includes(day)}
                    onChange={() => toggleDay(day)}
                  />
                  {day}
                </label>
              ))}
            </div>
          </div>

          <div>
            <p className="block text-sm font-medium text-slate-700 mb-1.5">Qualified Subjects</p>
            <div className="max-h-36 overflow-y-auto rounded-xl border border-slate-200 p-2 grid grid-cols-1 sm:grid-cols-2 gap-1.5">
              {subjects.map((s) => (
                <label
                  key={s.id}
                  className="flex items-center gap-2 rounded-lg px-2 py-1 text-xs hover:bg-slate-50 cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={selectedSubjectIds.includes(s.id)}
                    onChange={() => toggleSubj(s.id)}
                  />
                  <span>
                    <strong>{s.code}</strong> — {s.name}
                  </span>
                </label>
              ))}
            </div>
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
              {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Faculty'}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deactivating)}
        onClose={() => setDeactivating(null)}
        onConfirm={handleDeactivate}
        destructive
        loading={submitting}
        title="Deactivate Faculty Member"
        message={`Deactivate "${deactivating?.name}"? Their portal login and active access tokens will be rejected, and they will be hidden from active assignment lists, while all past timetable sessions, requests, login credentials, and audit logs remain preserved.`}
        confirmLabel="Deactivate"
      />

      <ConfirmDialog
        open={Boolean(reactivating)}
        onClose={() => setReactivating(null)}
        onConfirm={handleReactivate}
        loading={submitting}
        title="Reactivate Faculty Member"
        message={`Reactivate "${reactivating?.name}"? This restores their active institutional status and portal login access without modifying historical records.`}
        confirmLabel="Reactivate"
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        destructive
        loading={submitting}
        title="Permanently Delete Faculty Member"
        message={`Permanently delete "${deleting?.name}"? This action removes the faculty record and any unused linked login account and cannot be undone. Faculty with historical sessions, requests, or activity cannot be deleted.`}
        confirmLabel="Delete Permanently"
      />

      <Modal
        open={Boolean(accountTarget)}
        onClose={() => setAccountTarget(null)}
        title={accountTarget ? `Faculty Portal Account: ${accountTarget.name}` : 'Faculty Account'}
        subtitle={accountTarget ? `Login Email: ${accountTarget.email}` : undefined}
      >
        <form onSubmit={handleSaveAccount} className="space-y-4">
          <div>
            <label htmlFor="fac-acc-pwd" className="block text-sm font-medium text-slate-700 mb-1">
              {accountTarget?.has_account ? 'New Password *' : 'Initial Password *'}
            </label>
            <input
              id="fac-acc-pwd"
              type="password"
              required
              minLength={6}
              value={accountPassword}
              onChange={(e) => setAccountPassword(e.target.value)}
              placeholder="Minimum 6 characters"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={accountActive}
              onChange={(e) => setAccountActive(e.target.checked)}
            />
            Account Active
          </label>
          {accountTarget?.status !== 'active' && (
            <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
              This faculty profile is currently Inactive. Saving credentials keeps their password stored,
              but login remains blocked until you click Reactivate.
            </p>
          )}
          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setAccountTarget(null)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              {submitting ? 'Saving...' : 'Save Faculty Credentials'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
