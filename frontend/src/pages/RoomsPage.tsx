import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { DoorOpen, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { Room } from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const roomSchema = z.object({
  name: z.string().min(1, 'Room name is required').max(100),
  building: z.string().min(1, 'Building is required').max(100),
  room_type: z.enum(['Classroom', 'Computer Laboratory', 'Science Laboratory', 'Seminar Hall']),
  capacity: z.coerce.number().min(1, 'Capacity must be >= 1').max(1000),
  equipment_text: z.string().optional(),
  operational_status: z.enum(['active', 'maintenance', 'inactive']),
});

type RoomFormValues = z.infer<typeof roomSchema>;

export function RoomsPage(): React.ReactElement {
  const { notify } = useToast();
  const [rooms, setRooms] = useState<Room[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Room | null>(null);
  const [deleting, setDeleting] = useState<Room | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<RoomFormValues>({
    resolver: zodResolver(roomSchema),
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await schedulixApi.getRooms({
        room_type: typeFilter || undefined,
        operational_status: statusFilter || undefined,
        search: search || undefined,
      });
      setRooms(data);
    } catch (err) {
      notify('error', 'Failed to load rooms', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [typeFilter, statusFilter, search, notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreate = () => {
    setEditing(null);
    reset({
      name: '',
      building: 'Academic Block A',
      room_type: 'Classroom',
      capacity: 65,
      equipment_text: 'Projector, Smart Board',
      operational_status: 'active',
    });
    setModalOpen(true);
  };

  const openEdit = (r: Room) => {
    setEditing(r);
    reset({
      name: r.name,
      building: r.building,
      room_type: r.room_type,
      capacity: r.capacity,
      equipment_text: r.equipment.join(', '),
      operational_status: r.operational_status,
    });
    setModalOpen(true);
  };

  const onSubmit = async (values: RoomFormValues) => {
    setSubmitting(true);
    const equipment = (values.equipment_text || '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const payload = {
      name: values.name,
      building: values.building,
      room_type: values.room_type,
      capacity: values.capacity,
      equipment,
      operational_status: values.operational_status,
    };

    try {
      if (editing) {
        await schedulixApi.updateRoom(editing.id, payload);
        notify('success', 'Room updated', `${values.name} saved.`);
      } else {
        await schedulixApi.createRoom(payload);
        notify('success', 'Room created', `${values.name} added.`);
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
      await schedulixApi.deleteRoom(deleting.id);
      notify('success', 'Room deleted', `${deleting.name} removed.`);
      setDeleting(null);
      await loadData();
    } catch (err) {
      notify('error', 'Cannot delete room', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Classrooms &amp; Laboratories</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Manage room capacities, equipment inventories, and operational availability.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Room
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <label htmlFor="room-search" className="sr-only">
            Search rooms
          </label>
          <input
            id="room-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search room or building..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          aria-label="Filter by room type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Room Types</option>
          <option value="Classroom">Classroom</option>
          <option value="Computer Laboratory">Computer Laboratory</option>
          <option value="Science Laboratory">Science Laboratory</option>
          <option value="Seminar Hall">Seminar Hall</option>
        </select>
        <select
          aria-label="Filter by operational status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="maintenance">Maintenance</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading rooms..." />
      ) : rooms.length === 0 ? (
        <EmptyState
          icon={<DoorOpen className="w-6 h-6" />}
          title="No rooms found"
          description="Add classrooms and laboratories or import them via CSV."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <caption className="sr-only">Classrooms and Laboratories</caption>
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th scope="col" className="px-5 py-3.5">Room</th>
                <th scope="col" className="px-5 py-3.5">Building</th>
                <th scope="col" className="px-5 py-3.5">Type</th>
                <th scope="col" className="px-5 py-3.5">Capacity</th>
                <th scope="col" className="px-5 py-3.5">Equipment</th>
                <th scope="col" className="px-5 py-3.5">Status</th>
                <th scope="col" className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {rooms.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5 font-semibold text-slate-900">{r.name}</td>
                  <td className="px-5 py-3.5 text-slate-600">{r.building}</td>
                  <td className="px-5 py-3.5 text-slate-700">{r.room_type}</td>
                  <td className="px-5 py-3.5 font-medium text-slate-900">{r.capacity} seats</td>
                  <td className="px-5 py-3.5">
                    <div className="flex flex-wrap gap-1">
                      {r.equipment.map((eq) => (
                        <span
                          key={eq}
                          className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700"
                        >
                          {eq}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-3.5">
                    <StatusBadge value={r.operational_status} />
                  </td>
                  <td className="px-5 py-3.5 text-right space-x-1 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => openEdit(r)}
                      aria-label={`Edit ${r.name}`}
                      className="inline-flex items-center rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                    >
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleting(r)}
                      aria-label={`Delete ${r.name}`}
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
        title={editing ? `Edit Room: ${editing.name}` : 'Add Classroom / Laboratory'}
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="r-name" className="block text-sm font-medium text-slate-700 mb-1">
                Room Name *
              </label>
              <input
                id="r-name"
                {...register('name')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                placeholder="LH-101"
              />
              {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name.message}</p>}
            </div>
            <div>
              <label htmlFor="r-building" className="block text-sm font-medium text-slate-700 mb-1">
                Building *
              </label>
              <input
                id="r-building"
                {...register('building')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="r-type" className="block text-sm font-medium text-slate-700 mb-1">
                Room Type
              </label>
              <select
                id="r-type"
                {...register('room_type')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="Classroom">Classroom</option>
                <option value="Computer Laboratory">Computer Laboratory</option>
                <option value="Science Laboratory">Science Laboratory</option>
                <option value="Seminar Hall">Seminar Hall</option>
              </select>
            </div>
            <div>
              <label htmlFor="r-cap" className="block text-sm font-medium text-slate-700 mb-1">
                Capacity *
              </label>
              <input
                id="r-cap"
                type="number"
                {...register('capacity')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="r-status" className="block text-sm font-medium text-slate-700 mb-1">
                Operational Status
              </label>
              <select
                id="r-status"
                {...register('operational_status')}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="active">Active</option>
                <option value="maintenance">Maintenance</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="r-equip" className="block text-sm font-medium text-slate-700 mb-1">
              Equipment (comma-separated)
            </label>
            <input
              id="r-equip"
              {...register('equipment_text')}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              placeholder="Projector, Smart Board, PC Workstations"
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
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Room'}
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
        title="Delete Room"
        message={`Delete room "${deleting?.name}"? Rooms assigned to scheduled sessions cannot be deleted.`}
        confirmLabel="Delete"
      />
    </div>
  );
}
