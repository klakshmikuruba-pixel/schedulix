import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Eye,
  Info,
  XCircle,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type {
  FacultyRequestDetail,
  FacultyRequestItem,
  SessionAlternative,
} from '../types';
import { useToast } from '../contexts/ToastContext';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState, LoadingSpinner } from '../components/StateFeedback';

const STATUS_FILTERS = ['all', 'pending', 'approved', 'rejected', 'resolved'] as const;

export function AdminFacultyRequestsPage(): React.ReactElement {
  const { notify } = useToast();
  const [requests, setRequests] = useState<FacultyRequestItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [loading, setLoading] = useState(true);

  const [detail, setDetail] = useState<FacultyRequestDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [selectedAlt, setSelectedAlt] = useState<SessionAlternative | null>(null);
  const [adminRemarks, setAdminRemarks] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadRequests = useCallback(async () => {
    setLoading(true);
    try {
      const data = await schedulixApi.getAdminFacultyRequests(
        statusFilter === 'all' ? undefined : statusFilter
      );
      setRequests(data);
    } catch (err) {
      notify('error', 'Failed to load faculty requests', extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, notify]);

  useEffect(() => {
    loadRequests();
  }, [loadRequests]);

  const openDetail = async (reqId: number) => {
    setDetailLoading(true);
    setSelectedAlt(null);
    setAdminRemarks('');
    try {
      const res = await schedulixApi.getAdminFacultyRequestDetail(reqId);
      setDetail(res);
      if (res.feasible_alternatives.length > 0) {
        setSelectedAlt(res.feasible_alternatives[0]);
      }
      if (res.request.admin_remarks) {
        setAdminRemarks(res.request.admin_remarks);
      }
    } catch (err) {
      notify('error', 'Failed to inspect request', extractApiError(err).message);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleDecision = async (decision: 'approve' | 'reject' | 'resolve') => {
    if (!detail) return;
    const req = detail.request;

    if (decision === 'reject' && !adminRemarks.trim()) {
      notify('error', 'Remarks required', 'Please enter administrator remarks before rejecting.');
      return;
    }

    if (decision === 'approve' && req.session_id && !selectedAlt) {
      notify(
        'error',
        'Select a feasible alternative',
        'Choose one of the validated conflict-free alternatives before approving.'
      );
      return;
    }

    setSubmitting(true);
    try {
      await schedulixApi.decideAdminFacultyRequest(req.id, {
        decision,
        admin_remarks: adminRemarks.trim() || undefined,
        ...(decision === 'approve' && selectedAlt
          ? {
              target_day: selectedAlt.day_of_week,
              target_start_time: selectedAlt.start_time,
              target_room_id: selectedAlt.room_id,
              target_faculty_id: selectedAlt.faculty_id,
            }
          : {}),
      });
      notify(
        'success',
        `Request #${req.id} ${decision === 'approve' ? 'approved' : decision === 'reject' ? 'rejected' : 'resolved'}`,
        decision === 'approve' && selectedAlt
          ? 'Timetable validated, updated, and versioned.'
          : 'Faculty request status updated.'
      );
      setDetail(null);
      await loadRequests();
    } catch (err) {
      notify('error', 'Action rejected by backend', extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <ClipboardCheck className="w-6 h-6 text-indigo-600" />
          Faculty Requests
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Review faculty leave/unavailability and timetable change requests with automated hard-constraint checking and feasible alternatives.
        </p>
      </div>

      {/* Status Filters */}
      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold capitalize transition-all ${
              statusFilter === st
                ? 'sx-gradient-btn text-white shadow'
                : 'bg-white/[0.05] border border-indigo-400/20 text-slate-300 hover:bg-white/[0.1] hover:text-white'
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingSpinner label="Loading faculty requests..." />
      ) : requests.length === 0 ? (
        <EmptyState
          icon={<ClipboardCheck className="w-6 h-6" />}
          title="No faculty requests found"
          description="Requests submitted from the Faculty Portal will appear here for review."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
                <th scope="col" className="px-4 py-3">ID</th>
                <th scope="col" className="px-4 py-3">Faculty</th>
                <th scope="col" className="px-4 py-3">Request Type</th>
                <th scope="col" className="px-4 py-3">Affected Date / Session</th>
                <th scope="col" className="px-4 py-3">Reason</th>
                <th scope="col" className="px-4 py-3">Submitted</th>
                <th scope="col" className="px-4 py-3">Status</th>
                <th scope="col" className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {requests.map((r) => {
                const snap = r.session_snapshot as Record<string, string | undefined>;
                return (
                  <tr key={r.id} className="hover:bg-slate-50/70 align-top">
                    <td className="px-4 py-3 font-semibold text-slate-800">#{r.id}</td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{r.faculty_name}</div>
                      <div className="text-xs text-slate-500">{r.department_name || r.faculty_email}</div>
                    </td>
                    <td className="px-4 py-3 capitalize text-xs font-medium text-slate-700">
                      {r.request_type.replace(/_/g, ' ')}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {r.requested_date && (
                        <div className="font-medium text-slate-800">
                          {r.requested_date} ({r.day_of_week})
                        </div>
                      )}
                      {snap && snap.subject_code ? (
                        <div>
                          <span className="font-semibold text-indigo-700">
                            {snap.subject_code} ({snap.batch_name})
                          </span>
                          <div className="text-slate-500">
                            {snap.day_of_week} {snap.start_time}–{snap.end_time} • {snap.room_name}
                          </div>
                        </div>
                      ) : !r.requested_date ? (
                        <span>{r.day_of_week || '—'}</span>
                      ) : null}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 max-w-xs">{r.reason}</td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(r.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={r.status} />
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => openDetail(r.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        {r.status === 'pending' ? 'Review' : 'Details'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail & Review Modal */}
      <Modal
        open={Boolean(detail) || detailLoading}
        onClose={() => {
          setDetail(null);
          setDetailLoading(false);
        }}
        title={detail ? `Faculty Request #${detail.request.id}` : 'Loading Request...'}
        subtitle={
          detail
            ? `${detail.request.faculty_name} • ${detail.request.request_type.replace(/_/g, ' ')}`
            : undefined
        }
        maxWidthClass="max-w-2xl"
      >
        {detailLoading ? (
          <LoadingSpinner label="Evaluating constraints and feasible alternatives..." />
        ) : detail ? (
          <div className="space-y-5 text-sm">
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-700">Status</span>
                <StatusBadge value={detail.request.status} />
              </div>
              {detail.request.requested_date && (
                <div>
                  <strong>Affected Date:</strong> {detail.request.requested_date} (
                  {detail.request.day_of_week})
                </div>
              )}
              <div>
                <strong>Reason:</strong> {detail.request.reason}
              </div>
              {detail.request.requested_change && (
                <div>
                  <strong>Requested Change:</strong> {detail.request.requested_change}
                </div>
              )}
              {(detail.request.preferred_day ||
                detail.request.preferred_start_time ||
                detail.request.preferred_room_name ||
                detail.request.preferred_alternative) && (
                <div className="text-indigo-700">
                  <strong>Faculty Preference:</strong>{' '}
                  {[
                    detail.request.preferred_day,
                    detail.request.preferred_start_time,
                    detail.request.preferred_room_name,
                    detail.request.preferred_alternative,
                  ]
                    .filter(Boolean)
                    .join(' • ')}
                </div>
              )}
              {detail.request.faculty_remarks && (
                <div>
                  <strong>Faculty Remarks:</strong> {detail.request.faculty_remarks}
                </div>
              )}
            </div>

            {detail.current_session && (
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-4 text-xs space-y-1">
                <div className="font-bold text-indigo-900">Current Scheduled Session</div>
                <div className="text-indigo-800">
                  {detail.current_session.batch_name} • {detail.current_session.subject_code} (
                  {detail.current_session.subject_name})
                </div>
                <div className="text-indigo-700">
                  {detail.current_session.day_of_week} {detail.current_session.start_time}–
                  {detail.current_session.end_time} | Room {detail.current_session.room_name} |{' '}
                  {detail.current_session.faculty_name}
                </div>
              </div>
            )}

            {detail.evaluation_notes.length > 0 && (
              <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3.5 text-xs text-amber-900 space-y-1">
                <div className="font-semibold flex items-center gap-1.5">
                  <Info className="w-4 h-4 shrink-0" />
                  Constraint Evaluation Notes
                </div>
                <ul className="list-disc list-inside space-y-0.5">
                  {detail.evaluation_notes.map((n, i) => (
                    <li key={i}>{n}</li>
                  ))}
                </ul>
              </div>
            )}

            {detail.request.status === 'pending' && detail.request.session_id && (
              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Feasible Conflict-Free Alternatives ({detail.feasible_alternatives.length})
                </div>
                {detail.feasible_alternatives.length === 0 ? (
                  <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl p-3">
                    No valid conflict-free alternatives were found. You can reject this request with
                    an explanation.
                  </p>
                ) : (
                  <div className="max-h-52 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {detail.feasible_alternatives.map((alt, idx) => {
                      const active =
                        selectedAlt?.day_of_week === alt.day_of_week &&
                        selectedAlt?.start_time === alt.start_time &&
                        selectedAlt?.room_id === alt.room_id &&
                        selectedAlt?.faculty_id === alt.faculty_id;
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => setSelectedAlt(alt)}
                          className={`rounded-xl border p-3 text-left text-xs transition-all ${
                            active
                              ? 'border-indigo-600 bg-indigo-50 ring-2 ring-indigo-200'
                              : 'border-slate-200 bg-white hover:border-indigo-300'
                          }`}
                        >
                          <div className="font-bold text-slate-900">
                            {alt.day_of_week} {alt.start_time}–{alt.end_time}
                          </div>
                          <div className="text-slate-600 mt-0.5">
                            Room: {alt.room_name} • {alt.faculty_name}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            <div>
              <label
                htmlFor="adm-req-remarks"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Administrator Remarks {detail.request.status === 'pending' && '(required for rejection)'}
              </label>
              <textarea
                id="adm-req-remarks"
                rows={2}
                disabled={detail.request.status !== 'pending'}
                value={adminRemarks}
                onChange={(e) => setAdminRemarks(e.target.value)}
                placeholder="Provide clear decision remarks visible to the faculty member..."
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs disabled:bg-slate-50"
              />
            </div>

            {detail.request.status === 'pending' && (
              <div className="flex flex-wrap justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleDecision('reject')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                >
                  <XCircle className="w-4 h-4" />
                  Reject
                </button>
                {!detail.request.session_id && (
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleDecision('resolve')}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-700 disabled:opacity-50"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Mark Resolved
                  </button>
                )}
                {detail.request.session_id && (
                  <button
                    type="button"
                    disabled={submitting || !selectedAlt}
                    onClick={() => handleDecision('approve')}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Approve &amp; Apply Alternative
                  </button>
                )}
              </div>
            )}
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
