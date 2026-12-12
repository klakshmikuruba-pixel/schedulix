import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarCheck2,
  Cpu,
  FileText,
  Layers,
  ShieldCheck,
  Zap,
} from 'lucide-react';

const HIGHLIGHTS = [
  {
    icon: Cpu,
    title: 'Automated CP-SAT Generation',
    description:
      'Constructs conflict-free academic timetables using Google OR-Tools constraint programming across batches, faculty, and laboratories.',
    color: 'bg-indigo-50 text-indigo-600',
  },
  {
    icon: ShieldCheck,
    title: 'Independent Hard-Constraint Validation',
    description:
      'Every generated or edited schedule is independently verified against room capacity, faculty qualifications, availability, and zero-clash rules.',
    color: 'bg-emerald-50 text-emerald-600',
  },
  {
    icon: Zap,
    title: 'Dynamic Conflict Resolution',
    description:
      'Handles faculty absences and room outages with minimal-disruption recovery plans and ripple-effect verification.',
    color: 'bg-amber-50 text-amber-600',
  },
  {
    icon: Layers,
    title: 'Three Role-Based Portals',
    description:
      'Dedicated experiences for Students (instant read-only published schedules), Faculty (personal schedules & change requests), and Administrators.',
    color: 'bg-sky-50 text-sky-600',
  },
  {
    icon: CalendarCheck2,
    title: 'Versioned Publication Lifecycle',
    description:
      'Draft, validate, publish, and archive immutable timetable versions with full audit logging so students only see approved schedules.',
    color: 'bg-violet-50 text-violet-600',
  },
  {
    icon: FileText,
    title: 'Official PDF Timetable Exports',
    description:
      'Generate structured landscape PDF timetables scoped by student batch, faculty member, room, or entire department.',
    color: 'bg-rose-50 text-rose-600',
  },
];

export function LandingPage(): React.ReactElement {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 bg-white/90 backdrop-blur border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-indigo-600 flex items-center justify-center font-bold text-white shadow-sm">
              S
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">Schedulix</span>
              <span className="hidden sm:inline-block ml-2 text-xs font-medium text-slate-500">
                Academic Timetable Engine
              </span>
            </div>
          </Link>

          <nav aria-label="Public navigation" className="flex items-center gap-3">
            <Link
              to="/student"
              className="hidden sm:inline-flex text-sm font-medium text-slate-600 hover:text-indigo-600 px-3 py-1.5"
            >
              Student Timetables
            </Link>
            <Link
              to="/get-started"
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 transition-colors"
            >
              Get Started
              <ArrowRight className="w-4 h-4" />
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1">
        <section className="relative overflow-hidden bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 lg:py-28">
            <div className="max-w-3xl space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 border border-indigo-400/30 px-3.5 py-1 text-xs font-semibold text-indigo-200">
                Intelligent Academic Timetable &amp; Room Conflict Resolution Engine
              </div>

              <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
                Zero-Clash Academic Scheduling Built for Universities &amp; Colleges
              </h1>

              <p className="text-base sm:text-lg text-slate-300 leading-relaxed">
                Schedulix combines Google OR-Tools CP-SAT constraint solving with independent
                hard-constraint validation and minimal-disruption conflict resolution. Generate
                verified weekly timetables, adapt seamlessly to faculty absences or room outages,
                and publish accurate schedules across Student, Faculty, and Administrator portals.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link
                  to="/get-started"
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 hover:bg-indigo-400 px-6 py-3.5 text-base font-semibold text-white shadow-lg shadow-indigo-900/30 transition-all"
                >
                  Get Started
                  <ArrowRight className="w-5 h-5" />
                </Link>
                <Link
                  to="/student"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 hover:bg-white/15 px-5 py-3.5 text-sm font-semibold text-white transition-colors"
                >
                  View Student Timetable
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
          <div className="text-center max-w-2xl mx-auto mb-12 space-y-2">
            <h2 className="text-2xl sm:text-3xl font-bold text-slate-900">
              Automated Generation &amp; Conflict Recovery
            </h2>
            <p className="text-sm sm:text-base text-slate-600">
              Every timetable is synthesized from real institutional constraints and verified before
              publication.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {HIGHLIGHTS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm hover:shadow-md transition-shadow space-y-3"
                >
                  <div className={`inline-flex rounded-xl p-3 ${item.color}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-semibold text-slate-900">{item.title}</h3>
                  <p className="text-sm text-slate-600 leading-relaxed">{item.description}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* CTA Banner */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16">
          <div className="rounded-2xl bg-indigo-600 text-white p-8 sm:p-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6 shadow-md">
            <div className="space-y-1.5 max-w-xl">
              <h2 className="text-xl sm:text-2xl font-bold">
                Choose your Schedulix portal to continue
              </h2>
              <p className="text-sm text-indigo-100">
                Students can inspect published class schedules immediately without signing in.
                Faculty and Administrators can sign in to their dedicated workspaces.
              </p>
            </div>
            <Link
              to="/get-started"
              className="inline-flex items-center gap-2 rounded-xl bg-white text-indigo-700 hover:bg-indigo-50 px-5 py-3 text-sm font-semibold shadow-sm shrink-0"
            >
              Get Started
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-6">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
          <span>Schedulix — Intelligent Academic Timetable &amp; Room Conflict Resolution Engine</span>
          <span>Powered by FastAPI, SQLite &amp; Google OR-Tools CP-SAT</span>
        </div>
      </footer>
    </div>
  );
}
