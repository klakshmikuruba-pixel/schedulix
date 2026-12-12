import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Building2,
  CalendarDays,
  Cpu,
  DoorOpen,
  GraduationCap,
  Upload,
  Users,
} from 'lucide-react';
import { extractApiError, schedulixApi } from '../services/api';
import type { AnalyticsOverview } from '../types';
import { useToast } from '../contexts/ToastContext';
import { StatusBadge } from '../components/StatusBadge';
import { LoadingSpinner } from '../components/StateFeedback';

const PIE_COLORS = ['#38bdf8', '#8b5cf6'];

export function DashboardPage(): React.ReactElement {
  const { notify } = useToast();
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    schedulixApi
      .getAnalyticsOverview()
      .then(setData)
      .catch((err) => notify('error', 'Failed to load dashboard', extractApiError(err).message))
      .finally(() => setLoading(false));
  }, [notify]);

  if (loading || !data) {
    return <LoadingSpinner label="Loading institutional dashboard..." />;
  }

  const c = data.counts;

  const statCards = [
    { label: 'Departments', value: c.departments, icon: Building2, color: 'text-indigo-300 bg-indigo-500/15 border border-indigo-400/30' },
    { label: 'Batches', value: c.batches, icon: GraduationCap, color: 'text-cyan-300 bg-cyan-500/15 border border-cyan-400/30' },
    { label: 'Subjects', value: c.subjects, icon: BookOpen, color: 'text-violet-300 bg-violet-500/15 border border-violet-400/30' },
    { label: 'Faculty', value: c.faculty, icon: Users, color: 'text-emerald-300 bg-emerald-500/15 border border-emerald-400/30' },
    { label: 'Rooms & Labs', value: c.rooms, icon: DoorOpen, color: 'text-amber-300 bg-amber-500/15 border border-amber-400/30' },
    {
      label: 'Scheduled Sessions',
      value: `${c.scheduled_sessions}/${c.required_sessions}`,
      icon: CalendarDays,
      color: 'text-blue-300 bg-blue-500/15 border border-blue-400/30',
    },
    {
      label: 'Active Conflicts',
      value: c.active_conflicts,
      icon: AlertTriangle,
      color:
        c.active_conflicts > 0
          ? 'text-rose-300 bg-rose-500/15 border border-rose-400/30'
          : 'text-emerald-300 bg-emerald-500/15 border border-emerald-400/30',
    },
    {
      label: 'Room / Faculty Util',
      value: `${c.room_utilization_pct}% / ${c.faculty_utilization_pct}%`,
      icon: Activity,
      color: 'text-cyan-200 bg-slate-800/80 border border-indigo-400/25',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="sx-glass relative overflow-hidden rounded-3xl border-indigo-400/35 p-6 sm:p-8 text-white flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-12 -top-12 h-56 w-56 rounded-full bg-indigo-500/20 blur-3xl"
        />
        <div className="relative space-y-2 max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full bg-cyan-500/15 border border-cyan-400/30 px-3 py-1 text-xs font-semibold text-cyan-200">
            HackIgnite 1.0 • PS03 Engine
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Schedulix Command Center
          </h1>
          <p className="text-sm text-slate-300">
            Constraint-verified academic timetable generation, minimal-disruption conflict resolution, and institutional resource analytics.
          </p>
        </div>

        <div className="relative flex flex-wrap gap-3">
          <Link
            to="/admin/import"
            className="inline-flex items-center gap-2 rounded-xl bg-white/[0.07] hover:bg-white/[0.14] border border-indigo-400/30 px-4 py-2.5 text-sm font-semibold text-white transition-colors"
          >
            <Upload className="w-4 h-4 text-cyan-300" />
            Import CSV
          </Link>
          <Link
            to="/admin/generator"
            className="sx-gradient-btn inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white"
          >
            <Cpu className="w-4 h-4" />
            Generate Timetable
          </Link>
          <Link
            to="/admin/conflicts"
            className="inline-flex items-center gap-2 rounded-xl bg-amber-500/90 hover:bg-amber-400 px-4 py-2.5 text-sm font-semibold text-slate-950 shadow-lg shadow-amber-950/40 transition-colors"
          >
            <AlertTriangle className="w-4 h-4" />
            Resolve Conflicts
          </Link>
        </div>
      </div>

      {/* Active Timetable Status */}
      {data.active_timetable && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm px-5 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Active Timetable
            </span>
            <span className="text-sm font-bold text-slate-900">
              {data.active_timetable.name} (v{data.active_timetable.version})
            </span>
            <StatusBadge value={data.active_timetable.status} />
            <StatusBadge value={data.active_timetable.solver_status} />
          </div>
          <div className="flex items-center gap-4 text-sm">
            <span className="text-slate-600">
              Quality Score:{' '}
              <strong className="text-indigo-700">
                {data.active_timetable.quality_score.toFixed(1)}/100
              </strong>
            </span>
            <Link
              to="/admin/explorer"
              className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
            >
              Open Explorer →
            </Link>
          </div>
        </div>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex items-center gap-3.5"
            >
              <div className={`rounded-xl p-2.5 shrink-0 ${card.color}`}>
                <Icon className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-medium text-slate-500 truncate">{card.label}</div>
                <div className="text-xl font-bold text-slate-900 mt-0.5">{card.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Daily Class Distribution (Lectures vs. Laboratories)
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.daily_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(129, 140, 248, 0.16)" />
                <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="lectures" name="Lectures" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                <Bar dataKey="laboratories" name="Laboratories" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Lecture vs. Laboratory Ratio
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.charts.session_type_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={48}
                  outerRadius={78}
                  paddingAngle={4}
                >
                  {data.charts.session_type_distribution.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Department Distribution + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Department-wise Scheduled Sessions
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.department_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(129, 140, 248, 0.16)" />
                <XAxis dataKey="department_code" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="scheduled_sessions" name="Sessions" fill="#6366f1" radius={[6, 6, 0, 0]} />
                <Bar dataKey="batches" name="Batches" fill="#22d3ee" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">Recent System Activity</h2>
          {data.recent_activity.length === 0 ? (
            <p className="text-sm text-slate-500 py-8 text-center">No recent activity logged yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 max-h-64 overflow-y-auto">
              {data.recent_activity.map((item) => (
                <li key={item.id} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                  <div>
                    <span className="font-semibold text-indigo-700 uppercase">
                      [{item.action}]
                    </span>{' '}
                    <span className="text-slate-800">{item.summary}</span>
                  </div>
                  <span className="text-slate-400 whitespace-nowrap">
                    {new Date(item.created_at).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
