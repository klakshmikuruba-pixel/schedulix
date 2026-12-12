import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { AnalyticsOverview } from '../types';
import { useToast } from '../contexts/ToastContext';
import { LoadingSpinner } from '../components/StateFeedback';

interface FacultyUtilRow {
  faculty_id: number;
  name: string;
  department: string;
  assigned_hours: number;
  max_weekly_workload: number;
  utilization_pct: number;
  session_count: number;
}

interface RoomUtilRow {
  room_id: number;
  name: string;
  building: string;
  room_type: string;
  capacity: number;
  assigned_hours: number;
  available_hours: number;
  utilization_pct: number;
}

export function AnalyticsPage(): React.ReactElement {
  const { notify } = useToast();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [facultyUtil, setFacultyUtil] = useState<FacultyUtilRow[]>([]);
  const [roomUtil, setRoomUtil] = useState<RoomUtilRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      schedulixApi.getAnalyticsOverview(),
      schedulixApi.getFacultyUtilization(),
      schedulixApi.getRoomUtilization(),
    ])
      .then(([ov, fac, rms]) => {
        setOverview(ov);
        setFacultyUtil(fac);
        setRoomUtil(rms);
      })
      .catch((err) => notify('error', 'Failed to load analytics', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  if (loading || !overview) return <LoadingSpinner label="Loading institutional analytics..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <BarChart3 className="w-6 h-6 text-indigo-600" />
          Resource &amp; Quality Analytics
        </h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Real-time faculty workload distribution, room occupancy rates, and batch idle-gap telemetry.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Faculty Workload vs. Max Capacity (Hours)
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={facultyUtil}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(129, 140, 248, 0.16)" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} interval={0} angle={-20} textAnchor="end" height={60} />
                <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="assigned_hours" name="Assigned Hrs" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="max_weekly_workload" name="Max Cap Hrs" fill="#334155" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Room Utilization (%)
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={roomUtil}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(129, 140, 248, 0.16)" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip />
                <Bar dataKey="utilization_pct" name="Utilization %" fill="#34d399" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
        <h2 className="text-base font-semibold text-slate-900 mb-4">
          Student Batch Idle-Gap Analysis
        </h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={overview.charts.idle_gap_analysis}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(129, 140, 248, 0.16)" />
              <XAxis dataKey="batch" tick={{ fontSize: 12, fill: '#94a3b8' }} />
              <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="scheduled_hours" name="Scheduled Hours" fill="#818cf8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="idle_gaps" name="Weekly Idle Gaps" fill="#fbbf24" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
