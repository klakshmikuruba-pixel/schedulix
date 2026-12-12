import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  BookOpen,
  Building2,
  CalendarDays,
  ClipboardCheck,
  Cpu,
  DoorOpen,
  Download,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

const NAV_ITEMS = [
  { to: '/admin/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/admin/departments', label: 'Departments', icon: Building2 },
  { to: '/admin/batches', label: 'Batches', icon: GraduationCap },
  { to: '/admin/subjects', label: 'Subjects', icon: BookOpen },
  { to: '/admin/faculty', label: 'Faculty', icon: Users },
  { to: '/admin/rooms', label: 'Classrooms & Labs', icon: DoorOpen },
  { to: '/admin/import', label: 'Data Import', icon: Upload },
  { to: '/admin/generator', label: 'Timetable Generator', icon: Cpu },
  { to: '/admin/explorer', label: 'Timetable Explorer', icon: CalendarDays },
  { to: '/admin/conflicts', label: 'Conflict Assistant', icon: AlertTriangle },
  { to: '/admin/faculty-requests', label: 'Faculty Requests', icon: ClipboardCheck },
  { to: '/admin/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/admin/exports', label: 'Export Center', icon: Download },
  { to: '/admin/settings', label: 'Settings', icon: Settings },
];

export function AppLayout(): React.ReactElement {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/admin/login', { replace: true });
  };

  return (
    <div className="sx-app min-h-screen flex">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/75 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#070b1e]/95 border-r border-indigo-400/20 backdrop-blur-xl text-slate-100 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-indigo-400/15">
          <div className="flex items-center gap-2.5">
            <div className="relative h-9 w-9 rounded-xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-indigo-600/30 ring-1 ring-white/25">
              <span>S</span>
              <Sparkles aria-hidden="true" className="w-2.5 h-2.5 text-cyan-200 absolute -top-1 -right-1" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-wider text-white">SCHEDULIX</div>
              <div className="text-[11px] text-cyan-300/80 leading-tight">
                Scheduling &amp; Conflict Engine
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav aria-label="Primary" className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/admin/dashboard'}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-gradient-to-r from-blue-500/25 via-indigo-500/25 to-violet-500/20 border border-cyan-400/35 text-white shadow-lg shadow-indigo-950/60'
                      : 'text-slate-300 border border-transparent hover:bg-white/[0.06] hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0 text-cyan-300/85" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="px-4 py-3 border-t border-indigo-400/15 text-xs text-slate-400">
          <div className="font-medium text-slate-300">OR-Tools CP-SAT Powered</div>
          <div className="text-[11px] text-slate-500">Zero-Clash Academic Engine</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 bg-[#070b1e]/80 backdrop-blur-xl border-b border-indigo-400/20 px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden rounded-xl border border-white/10 bg-white/5 p-2 text-slate-200 hover:bg-white/10"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <p className="text-xs font-bold text-cyan-300 uppercase tracking-wider">
                Schedulix Administrator Console
              </p>
              <p className="text-xs text-slate-400 hidden sm:block">
                Intelligent Academic Scheduling &amp; Conflict Resolution
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-300">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/35 px-2.5 py-1 font-medium text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
              CP-SAT Engine Ready
            </span>
            {user && (
              <span className="hidden md:inline text-xs font-medium text-slate-200 bg-white/[0.05] border border-white/10 rounded-lg px-2.5 py-1">
                {user.email}
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/30 bg-white/[0.06] hover:bg-white/[0.12] px-3 py-1.5 text-xs font-semibold text-slate-100 transition-colors"
            >
              <LogOut className="w-3.5 h-3.5 text-cyan-300" />
              Sign Out
            </button>
          </div>
        </header>

        <main id="main-content" className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
