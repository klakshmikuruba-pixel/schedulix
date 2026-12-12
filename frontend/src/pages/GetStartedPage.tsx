import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  GraduationCap,
  Shield,
  Users,
} from 'lucide-react';

const ROLE_CARDS = [
  {
    id: 'student',
    title: 'Student Portal',
    badge: 'Public • No Login Required',
    description:
      'Select your department, semester, and batch or section to view your latest published weekly timetable across classrooms and laboratories.',
    cta: 'View Published Timetable',
    to: '/student',
    icon: GraduationCap,
    accent: 'border-cyan-400/30 hover:border-cyan-300/60',
    iconBg: 'bg-gradient-to-br from-cyan-500/25 to-blue-500/20 border border-cyan-400/35 text-cyan-300',
    btnBg: 'bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 shadow-cyan-950/50',
  },
  {
    id: 'faculty',
    title: 'Faculty Portal',
    badge: 'Authenticated Workspace',
    description:
      'Sign in with your faculty credentials to check your weekly teaching timetable, daily classes, teaching hours, and submit leave or schedule change requests.',
    cta: 'Faculty Login',
    to: '/faculty/login',
    icon: Users,
    accent: 'border-emerald-400/30 hover:border-emerald-300/60',
    iconBg: 'bg-gradient-to-br from-emerald-500/25 to-cyan-500/20 border border-emerald-400/35 text-emerald-300',
    btnBg: 'bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 shadow-emerald-950/50',
  },
  {
    id: 'admin',
    title: 'Administrator Portal',
    badge: 'Restricted Control Center',
    description:
      'Manage departments, batches, subjects, faculty, and rooms; import CSV datasets; run CP-SAT timetable generation; resolve conflicts; and review faculty requests.',
    cta: 'Administrator Login',
    to: '/admin/login',
    icon: Shield,
    accent: 'border-indigo-400/35 hover:border-violet-400/65',
    iconBg: 'bg-gradient-to-br from-blue-500/25 to-violet-500/25 border border-indigo-400/35 text-indigo-300',
    btnBg: 'sx-gradient-btn',
  },
];

export function GetStartedPage(): React.ReactElement {
  return (
    <div className="sx-app min-h-screen flex flex-col">
      <header className="sticky top-0 z-20 bg-[#070b1e]/80 backdrop-blur-xl border-b border-indigo-400/20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-indigo-600/30 ring-1 ring-white/25">
              S
            </div>
            <span className="text-base font-extrabold tracking-wider text-white">SCHEDULIX</span>
          </Link>
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/25 bg-white/5 hover:bg-white/10 px-3.5 py-1.5 text-sm font-medium text-slate-200 hover:text-white transition-colors"
          >
            <ArrowLeft className="w-4 h-4 text-cyan-300" />
            Back to Home
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-14 space-y-10">
        <div className="text-center max-w-2xl mx-auto space-y-3">
          <div className="inline-flex items-center rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3.5 py-1 text-xs font-bold uppercase tracking-widest text-cyan-300">
            Role Selection
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
            Select Your Role
          </h1>
          <p className="text-sm sm:text-base text-slate-300">
            Choose the portal that matches your role at the institution.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {ROLE_CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.id}
                className={`sx-glass-card rounded-3xl border ${card.accent} p-7 flex flex-col justify-between gap-6 hover:-translate-y-1`}
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className={`rounded-2xl p-3 ${card.iconBg}`}>
                      <Icon className="w-6 h-6" />
                    </div>
                    <span className="rounded-full border border-white/15 bg-white/[0.06] px-2.5 py-1 text-[11px] font-semibold text-slate-200">
                      {card.badge}
                    </span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-white">{card.title}</h2>
                    <p className="text-sm text-slate-300 mt-2 leading-relaxed">
                      {card.description}
                    </p>
                  </div>
                </div>

                <Link
                  to={card.to}
                  className={`w-full inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white shadow-lg transition-all ${card.btnBg}`}
                >
                  {card.cta}
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            );
          })}
        </div>
      </main>
    </div>
  );
}
