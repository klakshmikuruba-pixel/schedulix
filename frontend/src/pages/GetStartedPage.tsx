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
    accent: 'border-sky-200 hover:border-sky-400',
    iconBg: 'bg-sky-50 text-sky-600',
    btnBg: 'bg-sky-600 hover:bg-sky-700',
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
    accent: 'border-emerald-200 hover:border-emerald-400',
    iconBg: 'bg-emerald-50 text-emerald-600',
    btnBg: 'bg-emerald-600 hover:bg-emerald-700',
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
    accent: 'border-indigo-200 hover:border-indigo-400',
    iconBg: 'bg-indigo-50 text-indigo-600',
    btnBg: 'bg-indigo-600 hover:bg-indigo-700',
  },
];

export function GetStartedPage(): React.ReactElement {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-indigo-600 flex items-center justify-center font-bold text-white shadow-sm">
              S
            </div>
            <span className="text-base font-bold tracking-tight text-slate-900">Schedulix</span>
          </Link>
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Home
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-14 space-y-10">
        <div className="text-center max-w-2xl mx-auto space-y-3">
          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
            Select Your Role
          </h1>
          <p className="text-sm sm:text-base text-slate-600">
            Choose the portal that matches your role at the institution.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {ROLE_CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.id}
                className={`bg-white rounded-2xl border-2 ${card.accent} p-6 shadow-sm hover:shadow-md transition-all flex flex-col justify-between gap-6`}
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className={`rounded-xl p-3 ${card.iconBg}`}>
                      <Icon className="w-6 h-6" />
                    </div>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600">
                      {card.badge}
                    </span>
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">{card.title}</h2>
                    <p className="text-sm text-slate-600 mt-2 leading-relaxed">
                      {card.description}
                    </p>
                  </div>
                </div>

                <Link
                  to={card.to}
                  className={`w-full inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white shadow-sm transition-colors ${card.btnBg}`}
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
