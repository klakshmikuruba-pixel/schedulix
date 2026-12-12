import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  BookOpen,
  Building2,
  CalendarClock,
  CheckCircle2,
  Compass,
  Cpu,
  Database,
  FileDown,
  GraduationCap,
  Layers,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  Wrench,
} from 'lucide-react';
import '../styles/landing.css';
import { LandingNavbar } from '../components/landing/LandingNavbar';
import { Hero3DVisual } from '../components/landing/Hero3DVisual';

const MANUAL_PROBLEMS = [
  {
    icon: Users,
    title: 'Faculty Scheduling Clashes',
    description:
      'Spreadsheet scheduling routinely overlooks parallel lectures, qualification boundaries, and personal unavailability windows.',
    accent: 'from-rose-500/20 to-orange-500/10 border-rose-400/25 text-rose-300',
  },
  {
    icon: Building2,
    title: 'Classroom Availability Conflicts',
    description:
      'Double-booked rooms, undersized halls, and missing lab equipment disrupt classes across departments.',
    accent: 'from-amber-500/20 to-rose-500/10 border-amber-400/25 text-amber-300',
  },
  {
    icon: CalendarClock,
    title: 'Time-Consuming Manual Preparation',
    description:
      'Coordinating semesters 1 through 8 across multiple batches manually takes weeks of repetitive trial and error.',
    accent: 'from-violet-500/20 to-indigo-500/10 border-violet-400/25 text-violet-300',
  },
  {
    icon: RefreshCw,
    title: 'Difficult Timetable Updates',
    description:
      'One last-minute faculty absence or room maintenance outage triggers cascading conflicts across the entire week.',
    accent: 'from-cyan-500/20 to-blue-500/10 border-cyan-400/25 text-cyan-300',
  },
];

const PLATFORM_FEATURES = [
  {
    icon: Database,
    title: 'Institutional Data Management',
    description:
      'Manage departments, academic years, semesters 1–8, batches, subjects, and CSV bulk imports backed by persistent SQLite storage.',
    badge: 'Core Foundation',
    glow: 'from-blue-500/25 to-indigo-500/15 text-blue-300 border-blue-400/30',
  },
  {
    icon: Cpu,
    title: 'Constraint-Based Timetable Generation',
    description:
      'Synthesize zero-clash weekly schedules using the Google OR-Tools CP-SAT solver configured around your institution’s exact hard constraints.',
    badge: 'CP-SAT Solver',
    glow: 'from-violet-500/25 to-purple-500/15 text-violet-300 border-violet-400/30',
  },
  {
    icon: UserCheck,
    title: 'Faculty Management',
    description:
      'Track subject qualifications, weekly workload caps, availability windows, portal login provisioning, and safe deactivation or deletion.',
    badge: 'Staff Control',
    glow: 'from-cyan-500/25 to-blue-500/15 text-cyan-300 border-cyan-400/30',
  },
  {
    icon: Building2,
    title: 'Classroom and Room Management',
    description:
      'Configure classrooms, laboratories, seminar halls, student capacities, equipment lists, and operational maintenance windows.',
    badge: 'Space Sync',
    glow: 'from-indigo-500/25 to-cyan-500/15 text-indigo-300 border-indigo-400/30',
  },
  {
    icon: Wrench,
    title: 'Conflict Detection and Resolution',
    description:
      'Analyze faculty unavailability or room outages and generate validated, minimal-disruption swap and replacement options.',
    badge: 'Swap Assistant',
    glow: 'from-amber-500/25 to-violet-500/15 text-amber-300 border-amber-400/30',
  },
  {
    icon: Compass,
    title: 'Timetable Explorer',
    description:
      'Inspect synchronized batch-wise, faculty-wise, and room-wise weekly grids with drag-and-drop editing backed by live server validation.',
    badge: 'Multi-View Grid',
    glow: 'from-sky-500/25 to-indigo-500/15 text-sky-300 border-sky-400/30',
  },
  {
    icon: BookOpen,
    title: 'Faculty Portal',
    description:
      'Authenticated workspace for faculty to view personal weekly timetables, submit leave or schedule-change requests, and track remarks.',
    badge: 'Role Workspace',
    glow: 'from-emerald-500/25 to-cyan-500/15 text-emerald-300 border-emerald-400/30',
  },
  {
    icon: GraduationCap,
    title: 'Student Portal',
    description:
      'Public, login-free timetable viewer allowing students to filter by department, semester (1–8), and batch to read published schedules.',
    badge: 'Public Access',
    glow: 'from-cyan-500/25 to-teal-500/15 text-cyan-300 border-cyan-400/30',
  },
  {
    icon: BarChart3,
    title: 'Analytics and Reporting',
    description:
      'Monitor real database metrics including faculty workload utilization, room usage percentages, department session counts, and audit trails.',
    badge: 'Live Metrics',
    glow: 'from-purple-500/25 to-blue-500/15 text-purple-300 border-purple-400/30',
  },
  {
    icon: FileDown,
    title: 'PDF Timetable Export',
    description:
      'Export clean landscape ReportLab PDF timetables scoped by student batch, faculty member, room, or entire department.',
    badge: 'Print Ready',
    glow: 'from-indigo-500/25 to-violet-500/15 text-indigo-300 border-indigo-400/30',
  },
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    icon: Database,
    title: 'Institutional Data',
    description:
      'Departments, semesters 1–8, batches, subjects, room capacities, equipment, and faculty qualifications are persisted in SQLite.',
    tint: 'from-blue-500 to-cyan-400',
  },
  {
    step: '02',
    icon: Cpu,
    title: 'Intelligent Scheduling Engine',
    description:
      'Google OR-Tools CP-SAT models every lecture and consecutive lab slot while honoring faculty and room availability constraints.',
    tint: 'from-indigo-500 to-violet-500',
  },
  {
    step: '03',
    icon: ShieldCheck,
    title: 'Constraint Validation',
    description:
      'An independent hard-constraint validator checks zero clashes across batches, faculty, rooms, capacity, equipment, and lab continuity.',
    tint: 'from-violet-500 to-purple-400',
  },
  {
    step: '04',
    icon: Layers,
    title: 'Published Timetable',
    description:
      'Only validated timetables can be published—instantly syncing across Student, Faculty, and Administrator portals plus PDF exports.',
    tint: 'from-cyan-400 to-emerald-400',
  },
];

const ROLE_BENEFITS = [
  {
    role: 'ADMINISTRATORS',
    subtitle: 'Complete institutional control & conflict recovery',
    icon: ShieldCheck,
    borderClass: 'border-violet-400/35',
    badgeClass: 'bg-violet-500/20 text-violet-200 border-violet-400/35',
    iconClass: 'from-indigo-500 to-violet-600 shadow-violet-500/30',
    items: [
      'Manage academic data',
      'Generate timetables',
      'Resolve scheduling conflicts',
      'Monitor institutional scheduling',
    ],
  },
  {
    role: 'FACULTY',
    subtitle: 'Personal teaching schedules & streamlined requests',
    icon: UserCheck,
    borderClass: 'border-blue-400/35',
    badgeClass: 'bg-blue-500/20 text-blue-200 border-blue-400/35',
    iconClass: 'from-blue-500 to-cyan-500 shadow-blue-500/30',
    items: [
      'View personal timetables',
      'Submit unavailability requests',
      'Track request status',
    ],
  },
  {
    role: 'STUDENTS',
    subtitle: 'Instant public access without login friction',
    icon: GraduationCap,
    borderClass: 'border-cyan-400/35',
    badgeClass: 'bg-cyan-500/20 text-cyan-200 border-cyan-400/35',
    iconClass: 'from-cyan-500 to-emerald-500 shadow-cyan-500/30',
    items: [
      'Select department, semester and batch',
      'View published timetables',
      'Access class and faculty information',
    ],
  },
];

export function LandingPage(): React.ReactElement {
  const [motionPaused, setMotionPaused] = useState(false);

  // Fallback reveal observer when CSS scroll-driven animation-timeline is unavailable
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const prefersReduced =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const supportsNativeViewTimeline =
      typeof CSS !== 'undefined' &&
      typeof CSS.supports === 'function' &&
      CSS.supports('(animation-timeline: view()) and (animation-range: entry)');

    if (prefersReduced || supportsNativeViewTimeline || !('IntersectionObserver' in window)) {
      return;
    }

    const targets = Array.from(document.querySelectorAll<HTMLElement>('.sl-reveal'));
    targets.forEach((el) => el.setAttribute('data-reveal', 'pending'));

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.setAttribute('data-reveal', 'visible');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );

    targets.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  const scrollToSection = (id: string) => {
    const target = document.getElementById(id);
    if (target && typeof target.scrollIntoView === 'function') {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  return (
    <div
      className={`sl-landing min-h-screen flex flex-col ${
        motionPaused ? 'sl-motion-paused' : ''
      }`}
    >
      <a href="#main-content" className="sl-skip-link">
        Skip to main content
      </a>

      {/* Decorative Perspective Mesh */}
      <div
        aria-hidden="true"
        className="sl-grid-bg pointer-events-none fixed inset-0 z-0 opacity-70"
      />

      <LandingNavbar />

      <main id="main-content" tabIndex={-1} className="relative z-10 flex-1">
        {/* ================= HERO SECTION ================= */}
        <section
          id="home"
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-8 pb-16 sm:pt-14 sm:pb-24 lg:pt-16 lg:pb-28"
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
            {/* Hero Copy (Left) */}
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-4 py-1.5 text-xs font-bold tracking-[0.14em] uppercase text-cyan-300 shadow-sm">
                <Sparkles aria-hidden="true" className="w-3.5 h-3.5 text-cyan-300" />
                INTELLIGENT ACADEMIC SCHEDULING
              </div>

              <h1 className="text-4xl sm:text-5xl xl:text-6xl font-extrabold tracking-tight leading-[1.08]">
                <span className="sl-gradient-text block">Smarter Timetables.</span>
                <span className="text-white block mt-1">Seamless Campuses.</span>
              </h1>

              <p className="text-base sm:text-lg text-slate-300 leading-relaxed max-w-xl">
                Schedulix is an intelligent academic timetable and room conflict resolution engine.
                Automate constraint-verified weekly schedule generation, coordinate faculty
                availability across departments, and eliminate classroom clashes before publication.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link
                  to="/get-started"
                  className="inline-flex items-center gap-2.5 rounded-2xl bg-gradient-to-r from-blue-500 via-indigo-500 to-violet-600 hover:from-blue-400 hover:via-indigo-400 hover:to-violet-500 px-6 py-3.5 text-base font-semibold text-white shadow-xl shadow-indigo-600/35 ring-1 ring-white/25 transition-all duration-200 hover:-translate-y-0.5 min-h-[48px]"
                >
                  Get Started
                  <ArrowRight aria-hidden="true" className="w-5 h-5" />
                </Link>

                <a
                  href="#features"
                  onClick={(e) => {
                    e.preventDefault();
                    scrollToSection('features');
                  }}
                  className="inline-flex items-center gap-2 rounded-2xl border border-indigo-300/30 bg-white/5 hover:bg-white/10 hover:border-cyan-300/45 px-6 py-3.5 text-base font-semibold text-slate-100 backdrop-blur transition-all duration-200 hover:-translate-y-0.5 min-h-[48px]"
                >
                  Explore Features
                </a>
              </div>

              {/* Grounded System Signals */}
              <div className="pt-4 grid grid-cols-3 gap-3 max-w-lg">
                <div className="rounded-2xl border border-white/10 bg-white/[0.04] px-3.5 py-3">
                  <div className="text-xs font-bold text-cyan-300">CP-SAT Solver</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">OR-Tools Engine</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-white/[0.04] px-3.5 py-3">
                  <div className="text-xs font-bold text-violet-300">Semesters 1–8</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">Multi-Batch Scope</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-white/[0.04] px-3.5 py-3">
                  <div className="text-xs font-bold text-emerald-300">3 Portals</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">Role-Synchronized</div>
                </div>
              </div>
            </div>

            {/* Hero Custom 3D Academic Scheduling Scene (Right) */}
            <div className="lg:col-span-6">
              <Hero3DVisual
                motionPaused={motionPaused}
                onToggleMotion={() => setMotionPaused((prev) => !prev)}
              />
            </div>
          </div>
        </section>

        {/* ================= PROBLEM & SOLUTION SECTION ================= */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24">
          <div className="sl-reveal grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            <div className="lg:col-span-5 space-y-5">
              <div className="inline-flex items-center gap-2 rounded-full border border-rose-400/30 bg-rose-500/10 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-rose-300">
                <AlertTriangle aria-hidden="true" className="w-3.5 h-3.5" />
                The Scheduling Challenge
              </div>
              <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
                Manual timetable coordination breaks at campus scale.
              </h2>
              <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
                Spreadsheets cannot enforce dozens of interdependent academic rules simultaneously.
                When faculty availability or room conditions change mid-term, conflicts ripple
                across batches and laboratories.
              </p>

              {/* Solution Callout Card */}
              <div className="sl-glass rounded-3xl p-6 border-cyan-400/30 space-y-3 relative overflow-hidden">
                <div
                  aria-hidden="true"
                  className="absolute -right-8 -top-8 h-28 w-28 rounded-full bg-cyan-500/20 blur-2xl"
                />
                <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cyan-300">
                  <CheckCircle2 aria-hidden="true" className="w-4 h-4" />
                  The Schedulix Solution
                </div>
                <h3 className="text-lg font-bold text-white">
                  Automated Constraint Solving &amp; Minimal-Disruption Recovery
                </h3>
                <p className="text-sm text-slate-300 leading-relaxed">
                  Schedulix encodes faculty qualifications, availability windows, room capacities,
                  and lab equipment rules into an OR-Tools CP-SAT model—then validates every draft
                  independently and surfaces conflict-free alternatives whenever disruptions occur.
                </p>
              </div>
            </div>

            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
              {MANUAL_PROBLEMS.map((problem) => {
                const Icon = problem.icon;
                return (
                  <article
                    key={problem.title}
                    className="sl-glass-card rounded-3xl p-6 flex flex-col justify-between space-y-4"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div
                        className={`h-12 w-12 rounded-2xl border bg-gradient-to-br flex items-center justify-center shadow-lg ${problem.accent}`}
                      >
                        <Icon aria-hidden="true" className="w-5 h-5" />
                      </div>
                      <span className="text-[10px] font-mono uppercase tracking-widest text-slate-500">
                        Manual Bottleneck
                      </span>
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-white">{problem.title}</h3>
                      <p className="mt-2 text-sm text-slate-300 leading-relaxed">
                        {problem.description}
                      </p>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        {/* ================= FEATURES SECTION (10 ACTUAL CAPABILITIES) ================= */}
        <section
          id="features"
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 scroll-mt-24"
        >
          <div className="sl-reveal text-center max-w-3xl mx-auto mb-14 space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-indigo-300">
              Platform Capabilities
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
              Ten Integrated Engines Built for Real Academic Workflows
            </h2>
            <p className="text-sm sm:text-base text-slate-300">
              Every module on Schedulix runs against the persistent local SQLite database and
              strict role-based backend authorization.
            </p>
          </div>

          <div className="sl-reveal grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-5">
            {PLATFORM_FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <article
                  key={feat.title}
                  className="sl-glass-card rounded-3xl p-5 flex flex-col justify-between relative overflow-hidden group"
                >
                  {/* Mini 3D Decorative Layered Accent */}
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute -top-5 -right-5 h-20 w-20 rounded-2xl border border-white/10 bg-gradient-to-br from-indigo-500/15 to-cyan-500/5 rotate-12 transition-transform duration-300 group-hover:rotate-45 group-hover:scale-110"
                  />

                  <div className="relative space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <div
                        className={`h-11 w-11 rounded-2xl border bg-gradient-to-br flex items-center justify-center shadow-lg ${feat.glow}`}
                      >
                        <Icon aria-hidden="true" className="w-5 h-5" />
                      </div>
                      <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[10px] font-semibold text-slate-300">
                        {feat.badge}
                      </span>
                    </div>

                    <div>
                      <h3 className="text-base font-bold text-white leading-snug">{feat.title}</h3>
                      <p className="mt-2 text-xs sm:text-sm text-slate-300 leading-relaxed">
                        {feat.description}
                      </p>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        {/* ================= HOW IT WORKS PIPELINE ================= */}
        <section
          id="how-it-works"
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 scroll-mt-24"
        >
          <div className="sl-reveal sl-glass rounded-[2rem] p-6 sm:p-10 lg:p-12 relative overflow-hidden">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-10 top-0 h-px bg-gradient-to-r from-transparent via-violet-400/60 to-transparent"
            />

            <div className="text-center max-w-2xl mx-auto mb-12 space-y-3">
              <div className="inline-flex items-center gap-2 rounded-full border border-violet-400/30 bg-violet-500/10 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-violet-200">
                Automated Pipeline
              </div>
              <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
                How Schedulix Builds Every Verified Timetable
              </h2>
              <p className="text-sm sm:text-base text-slate-300">
                From raw institutional entities to a validated, published weekly schedule in four
                connected stages.
              </p>
            </div>

            <div className="relative grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              {/* Animated SVG Connection Track (Desktop) */}
              <svg
                aria-hidden="true"
                viewBox="0 0 1000 40"
                preserveAspectRatio="none"
                className="hidden lg:block pointer-events-none absolute top-11 left-[12%] w-[76%] h-8 z-0"
                fill="none"
              >
                <path
                  d="M 0 20 L 1000 20"
                  stroke="rgba(56, 189, 248, 0.22)"
                  strokeWidth="3"
                />
                <path
                  d="M 0 20 L 1000 20"
                  stroke="url(#sl-pipe-grad)"
                  strokeWidth="3"
                  className="sl-flow-line"
                />
                <defs>
                  <linearGradient id="sl-pipe-grad" x1="0" y1="0" x2="1" y2="0">
                    <stop offset="0%" stopColor="#38bdf8" />
                    <stop offset="50%" stopColor="#8b5cf6" />
                    <stop offset="100%" stopColor="#34d399" />
                  </linearGradient>
                </defs>
              </svg>

              {WORKFLOW_STEPS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.step}
                    className="relative z-10 flex flex-col items-start rounded-3xl border border-white/10 bg-slate-950/65 p-6 shadow-lg"
                  >
                    <div className="flex items-center justify-between w-full mb-5">
                      <div
                        className={`h-12 w-12 rounded-2xl bg-gradient-to-br ${item.tint} flex items-center justify-center text-white shadow-lg ring-1 ring-white/20`}
                      >
                        <Icon aria-hidden="true" className="w-5 h-5" />
                      </div>
                      <span className="text-xs font-mono font-bold text-cyan-300/90 bg-cyan-500/10 border border-cyan-400/25 rounded-full px-2.5 py-0.5">
                        STEP {item.step}
                      </span>
                    </div>

                    <h3 className="text-lg font-bold text-white">{item.title}</h3>
                    <p className="mt-2 text-sm text-slate-300 leading-relaxed">
                      {item.description}
                    </p>

                    {idx < WORKFLOW_STEPS.length - 1 && (
                      <div
                        aria-hidden="true"
                        className="lg:hidden mt-4 flex items-center gap-1.5 text-xs font-semibold text-cyan-300/80"
                      >
                        <span>Next Stage</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ================= ROLE-BASED BENEFITS ================= */}
        <section
          id="benefits"
          className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 scroll-mt-24"
        >
          <div className="sl-reveal text-center max-w-2xl mx-auto mb-12 space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-300">
              Three Synchronized Experiences
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
              Purpose-Built for Every Campus Role
            </h2>
            <p className="text-sm sm:text-base text-slate-300">
              Each user enters a dedicated workspace tailored to their responsibilities while
              reading from one authoritative schedule.
            </p>
          </div>

          <div className="sl-reveal grid grid-cols-1 lg:grid-cols-3 gap-6">
            {ROLE_BENEFITS.map((card) => {
              const Icon = card.icon;
              return (
                <article
                  key={card.role}
                  className={`sl-glass-card rounded-3xl p-7 flex flex-col justify-between space-y-6 ${card.borderClass}`}
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-3">
                      <div
                        className={`h-12 w-12 rounded-2xl bg-gradient-to-br ${card.iconClass} flex items-center justify-center text-white shadow-lg ring-1 ring-white/20`}
                      >
                        <Icon aria-hidden="true" className="w-6 h-6" />
                      </div>
                      <span
                        className={`rounded-full border px-3 py-1 text-[11px] font-bold tracking-wider ${card.badgeClass}`}
                      >
                        {card.role}
                      </span>
                    </div>

                    <p className="text-sm text-slate-300 font-medium">{card.subtitle}</p>

                    <ul className="space-y-3 pt-2">
                      {card.items.map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2.5 text-sm text-slate-100">
                          <CheckCircle2
                            aria-hidden="true"
                            className="w-4 h-4 text-cyan-300 shrink-0 mt-0.5"
                          />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="pt-4 border-t border-white/10">
                    <Link
                      to="/get-started"
                      className="inline-flex items-center gap-2 text-sm font-semibold text-cyan-300 hover:text-white transition-colors"
                    >
                      Open Role Selection
                      <ArrowRight aria-hidden="true" className="w-4 h-4" />
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        {/* ================= FINAL CALL TO ACTION ================= */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-20 sm:pb-24">
          <div className="sl-reveal relative rounded-[2rem] border border-indigo-400/35 bg-gradient-to-br from-blue-600/30 via-indigo-700/35 to-violet-700/35 p-8 sm:p-14 text-center overflow-hidden shadow-2xl shadow-indigo-950/80 backdrop-blur-xl">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-20 left-1/2 -translate-x-1/2 h-56 w-96 rounded-full bg-cyan-400/20 blur-3xl"
            />
            <div className="relative max-w-2xl mx-auto space-y-6">
              <h2 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-white">
                Make Academic Scheduling Effortless.
              </h2>
              <p className="text-base sm:text-lg text-slate-200 leading-relaxed">
                Launch Schedulix to explore published student schedules, manage faculty requests,
                and generate conflict-free institutional timetables with intelligent automation.
              </p>
              <div className="pt-2 flex justify-center">
                <Link
                  to="/get-started"
                  className="inline-flex items-center gap-2.5 rounded-2xl bg-white hover:bg-cyan-50 text-slate-950 px-8 py-4 text-base font-bold shadow-xl shadow-black/30 transition-all duration-200 hover:-translate-y-0.5 min-h-[52px]"
                >
                  Get Started
                  <ArrowRight aria-hidden="true" className="w-5 h-5" />
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* ================= FOOTER ================= */}
      <footer className="relative z-10 border-t border-white/10 bg-slate-950/85 backdrop-blur-lg">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-8 pb-10 border-b border-white/10">
            <div className="md:col-span-5 space-y-3">
              <div className="flex items-center gap-2.5">
                <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-blue-500 via-indigo-500 to-violet-600 flex items-center justify-center font-extrabold text-white">
                  S
                </div>
                <span className="text-base font-extrabold tracking-wider text-white">
                  SCHEDULIX
                </span>
              </div>
              <p className="text-sm text-slate-400 max-w-sm leading-relaxed">
                Intelligent Academic Timetable &amp; Room Conflict Resolution Engine powered by
                FastAPI, SQLite, and Google OR-Tools CP-SAT.
              </p>
            </div>

            <div className="md:col-span-3 space-y-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                Navigation
              </h2>
              <ul className="space-y-2 text-sm text-slate-400">
                <li>
                  <a
                    href="#home"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('home');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    Home
                  </a>
                </li>
                <li>
                  <a
                    href="#features"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('features');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    Features
                  </a>
                </li>
                <li>
                  <a
                    href="#how-it-works"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('how-it-works');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    How It Works
                  </a>
                </li>
                <li>
                  <a
                    href="#benefits"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('benefits');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    Benefits
                  </a>
                </li>
                <li>
                  <Link to="/get-started" className="hover:text-cyan-300 transition-colors">
                    Get Started
                  </Link>
                </li>
              </ul>
            </div>

            <div className="md:col-span-4 space-y-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                Core Capabilities
              </h2>
              <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm text-slate-400">
                <li>
                  <a
                    href="#features"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('features');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    CP-SAT Generation
                  </a>
                </li>
                <li>
                  <a
                    href="#features"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('features');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    Conflict Resolution
                  </a>
                </li>
                <li>
                  <a
                    href="#features"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('features');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    Timetable Explorer
                  </a>
                </li>
                <li>
                  <a
                    href="#features"
                    onClick={(e) => {
                      e.preventDefault();
                      scrollToSection('features');
                    }}
                    className="hover:text-cyan-300 transition-colors"
                  >
                    PDF Export
                  </a>
                </li>
                <li>
                  <Link to="/student" className="hover:text-cyan-300 transition-colors">
                    Student Portal
                  </Link>
                </li>
                <li>
                  <Link to="/get-started" className="hover:text-cyan-300 transition-colors">
                    Faculty &amp; Admin Portals
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
            <span>&copy; 2026 Schedulix. All rights reserved.</span>
            <span>Intelligent Academic Timetable &amp; Room Conflict Resolution Engine</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
