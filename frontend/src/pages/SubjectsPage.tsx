import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { BookOpen, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { Department, Faculty, Semester, Subject } from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const subjectSchema = z.object({
  code: z.string().min(2, 'Code is required').max(30),
  name: z.string().min(2, 'Name is required').max(180),
  department_id: z.coerce.number().min(1),
  semester_id: z.coerce.number().min(1, 'Semester is required'),
  subject_type: z.enum(['theory', 'lab', 'theory_and_lab']),
  weekly_lecture_hours: z.coerce.number().min(0).max(20),
  weekly_laboratory_hours: z.coerce.number().min(0).max(20),
  lecture_duration: z.coerce.number().min(30).max(180),
  laboratory_duration: z.coerce.number().min(60).max(240),
  required_room_type: z.string().min(1),
  required_lab_room_type: z.string().optional(),
  equipment_text: z.string().optional(),
  is_demanding: z.boolean().default(false),
});

type SubjectFormValues = z.infer<typeof subjectSchema>;

export function SubjectsPage(): React.ReactElement {
  const { notify } = useToast();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [facultyList, setFacultyList] = useState<Faculty[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [semFilter, setSemFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Subject | null>(null);
  const [deleting, setDeleting] = useState<Subject | null>(null);
  const [selectedFacultyIds, setSelectedFacultyIds] = useState<number[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SubjectFormValues>({
    resolver: zodResolver(subjectSchema),
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [sData, dData, fData, semData] = await Promise.all([
        schedulixApi.getSubjects({
          department_id: deptFilter ? Number(deptFilter) : undefined,
          semester_id: semFilter ? Number(semFilter) : undefined,
          search: search || undefined,
        }),
        schedulixApi.getDepartments(),
        schedulixApi.getFaculty({ status: 'active' }),
        schedulixApi.getSemesters(),
      ]);
      setSubjects(sData);
      setDepartments(dData);
      setFacultyList(fData);
      setSemesters(semData);
    } catch (err) {
      notify('error', 'Failed to load subjects', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [deptFilter, semFilter, search, notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreate = () => {
    setEditing(null);
    setSelectedFacultyIds([]);
    const defaultSem = semesters.find((s) => s.is_current) || semesters[0];
    reset({
      code: '',
      name: '',
      department_id: departments[0]?.id ?? 0,
      semester_id: defaultSem?.id ?? 0,
      subject_type: 'theory',
      weekly_lecture_hours: 3,
      weekly_laboratory_hours: 0,
      lecture_duration: 60,
      laboratory_duration: 120,
      required_room_type: 'Classroom',
      required_lab_room_type: 'Computer Laboratory',
      equipment_text: 'Projector',
      is_demanding: false,
    });
    setModalOpen(true);
  };

  const openEdit = (s: Subject) => {
    setEditing(s);
    setSelectedFacultyIds(s.qualified_faculty_ids);
    const matchedSem =
      semesters.find((sem) => sem.id === s.semester_id) ||
      semesters.find((sem) => sem.semester_number === s.semester_number) ||
      semesters[0];
    reset({
      code: s.code,
      name: s.name,
      department_id: s.department_id,
      semester_id: matchedSem?.id ?? 0,
      subject_type: s.subject_type,
      weekly_lecture_hours: s.weekly_lecture_hours,
      weekly_laboratory_hours: s.weekly_laboratory_hours,
      lecture_duration: s.lecture_duration,
      laboratory_duration: s.laboratory_duration,
      required_room_type: s.required_room_type,
      required_lab_room_type: s.required_lab_room_type || 'Computer Laboratory',
      equipment_text: s.equipment_requirements.join(', '),
      is_demanding: s.is_demanding,
    });
    setModalOpen(true);
  };

  const toggleFaculty = (fid: number) => {
    setSelectedFacultyIds((prev) =>
      prev.includes(fid) ? prev.filter((id) => id !== fid) : [...prev, fid]
    );
  };

  const onSubmit = async (values: SubjectFormValues) => {
    setSubmitting(true);
    const equipment_requirements = (values.equipment_text || '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    const selectedSem = semesters.find((sem) => sem.id === values.semester_id);
    const payload = {
      code: values.code,
      name: values.name,
      department_id: values.department_id,
      semester_id: values.semester_id,
      semester_number: selectedSem ? selectedSem.semester_number : 1,
      subject_type: values.subject_type,
      weekly_lecture_hours: values.weekly_lecture_hours,
      weekly_laboratory_hours: values.weekly_laboratory_hours,
      lecture_duration: values.lecture_duration,
      laboratory_duration: values.laboratory_duration,
      required_room_type: values.required_room_type,
      required_lab_room_type: values.required_lab_room_type || 'Computer Laboratory',
      equipment_requirements,
      is_demanding: values.is_demanding,
      qualified_faculty_ids: selectedFacultyIds,
    };

    try {
      if (editing) {
        await schedulixApi.updateSubject(editing.id, payload);
        notify('success', 'Subject updated', `${values.code.toUpperCase()} saved.`);
      } else {
        await schedulixApi.createSubject(payload);
        notify('success', 'Subject created', `${values.code.toUpperCase()} added.`);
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
      await schedulixApi.deleteSubject(deleting.id);
      notify('success', 'Subject deleted', `${deleting.code} removed.`);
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
          <h1 className="text-2xl font-bold text-slate-900">Subjects &amp; Curriculum</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Define weekly lecture/lab hours, room requirements, equipment, and qualified faculty.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Subject
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <label htmlFor="subj-search" className="sr-only">
            Search subjects
          </label>
          <input
            id="subj-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by code or name..."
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
          aria-label="Filter by semester"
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

      {loading ? (
        <LoadingSpinner label="Loading subjects..." />
      ) : subjects.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="w-6 h-6" />}
          title="No subjects found"
          description="Create subjects or import curriculum definitions via CSV."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">Academic Subjects</caption>
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th scope="col" className="px-5 py-3.5">Code</th>
                <th scope="col" className="px-5 py-3.5">Subject</th>
                <th scope="col" className="px-5 py-3.5">Dept / Sem</th>
                <th scope="col" className="px-5 py-3.5">Weekly Hrs (Lec/Lab)</th>
                <th scope="col" className="px-5 py-3.5">Room Needs</th>
                <th scope="col" className="px-5 py-3.5">Qualified Faculty</th>
                <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {subjects.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5 font-semibold text-indigo-700">{s.code}</td>
                  <td className="px-5 py-3.5">
                    <div className="font-medium text-slate-900">{s.name}</div>
                    <div className="text-xs text-slate-500 capitalize">
                      {s.subject_type.replace(/_/g, ' ')}
                      {s.is_demanding ? ' • High-focus' : ''}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-slate-600">
                    <div>{s.department_name}</div>
                    <div className="text-xs text-slate-500">
                      Sem {s.semester_number}
                      {s.semester_name ? ` — ${s.semester_name}` : ''}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-slate-900">
                    {s.weekly_lecture_hours}h lec / {s.weekly_laboratory_hours}h lab
                  </td>
                  <td className="px-5 py-3.5 text-xs text-slate-600">
                    <div>{s.required_room_type}</div>
                    {s.weekly_laboratory_hours > 0 && (
                      <div className="text-indigo-600">Lab: {s.required_lab_room_type}</div>
                    )}
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex flex-wrap gap-1">
                      {s.qualified_faculty.length === 0 ? (
                        <span className="text-xs text-rose-600 font-medium">None assigned</span>
                      ) : (
                        s.qualified_faculty.map((f) => (
                          <span
                            key={f.id}
                            className="rounded-md bg-indigo-50 text-indigo-700 px-2 py-0.5 text-xs font-medium"
                          >
                            {f.name}
                          </span>
                        ))
                      )}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-1 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => openEdit(s)}
                      aria-label={`Edit ${s.code}`}
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleting(s)}
                      aria-label={`Delete ${s.code}`}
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
        title={editing ? `Edit Subject: ${editing.code}` : 'Add Subject'}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="s-code" className="block text-sm font-medium text-slate-700 mb-1">
                Code *
              </label>
              <input
                id="s-code"
                {...register('code')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase"
                placeholder="CS301"
              />
              {errors.code && <p className="text-xs text-rose-600 mt-1">{errors.code.message}</p>}
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="s-name" className="block text-sm font-medium text-slate-700 mb-1">
                Subject Name *
              </label>
              <input
                id="s-name"
                {...register('name')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name.message}</p>}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="s-dept" className="block text-sm font-medium text-slate-700 mb-1">
                Department
              </label>
              <select
                id="s-dept"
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
              <label htmlFor="s-sem" className="block text-sm font-medium text-slate-700 mb-1">
                Semester *
              </label>
              <select
                id="s-sem"
                {...register('semester_id')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {semesters.map((sem) => (
                  <option key={sem.id} value={sem.id}>
                    Sem {sem.semester_number} — {sem.name}
                  </option>
                ))}
              </select>
              {errors.semester_id && (
                <p className="text-xs text-rose-600 mt-1">{errors.semester_id.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="s-type" className="block text-sm font-medium text-slate-700 mb-1">
                Subject Type
              </label>
              <select
                id="s-type"
                {...register('subject_type')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="theory">Theory</option>
                <option value="lab">Lab Only</option>
                <option value="theory_and_lab">Theory + Lab</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div>
              <label htmlFor="s-lec-h" className="block text-xs font-medium text-slate-700 mb-1">
                Lecture Hrs/Wk
              </label>
              <input
                id="s-lec-h"
                type="number"
                {...register('weekly_lecture_hours')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="s-lab-h" className="block text-xs font-medium text-slate-700 mb-1">
                Lab Hrs/Wk
              </label>
              <input
                id="s-lab-h"
                type="number"
                {...register('weekly_laboratory_hours')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="s-lec-d" className="block text-xs font-medium text-slate-700 mb-1">
                Lec Dur (min)
              </label>
              <input
                id="s-lec-d"
                type="number"
                {...register('lecture_duration')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="s-lab-d" className="block text-xs font-medium text-slate-700 mb-1">
                Lab Dur (min)
              </label>
              <input
                id="s-lab-d"
                type="number"
                {...register('laboratory_duration')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="s-rroom" className="block text-sm font-medium text-slate-700 mb-1">
                Lecture Room Type
              </label>
              <select
                id="s-rroom"
                {...register('required_room_type')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="Classroom">Classroom</option>
                <option value="Seminar Hall">Seminar Hall</option>
                <option value="Computer Laboratory">Computer Laboratory</option>
                <option value="Science Laboratory">Science Laboratory</option>
              </select>
            </div>
            <div>
              <label htmlFor="s-lroom" className="block text-sm font-medium text-slate-700 mb-1">
                Lab Room Type
              </label>
              <select
                id="s-lroom"
                {...register('required_lab_room_type')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="Computer Laboratory">Computer Laboratory</option>
                <option value="Science Laboratory">Science Laboratory</option>
                <option value="Classroom">Classroom</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
            <div>
              <label htmlFor="s-equip" className="block text-sm font-medium text-slate-700 mb-1">
                Equipment Requirements (comma-separated)
              </label>
              <input
                id="s-equip"
                {...register('equipment_text')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700 pt-5">
              <input type="checkbox" {...register('is_demanding')} className="rounded border-slate-300" />
              Demanding / High-Focus Subject
            </label>
          </div>

          <div>
            <p className="block text-sm font-medium text-slate-700 mb-1.5">Qualified Faculty</p>
            <div className="max-h-36 overflow-y-auto rounded-xl border border-slate-200 p-2 grid grid-cols-1 sm:grid-cols-2 gap-1.5">
              {facultyList.map((f) => (
                <label
                  key={f.id}
                  className="flex items-center gap-2 rounded-lg px-2 py-1 text-xs hover:bg-slate-50 cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={selectedFacultyIds.includes(f.id)}
                    onChange={() => toggleFaculty(f.id)}
                  />
                  <span>{f.name}</span>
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
              {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Subject'}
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
        title="Delete Subject"
        message={`Delete subject "${deleting?.code} - ${deleting?.name}"?`}
        confirmLabel="Delete"
      />
    </div>
  );
}
