import React, { useEffect, useRef } from 'react';
import {
  Building2,
  CalendarDays,
  CheckCircle2,
  Clock,
  Cpu,
  Pause,
  Play,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';

interface Hero3DVisualProps {
  motionPaused: boolean;
  onToggleMotion: () => void;
}

const TIMETABLE_PREVIEW_ROWS = [
  {
    time: '09:00',
    mon: { code: 'CS301', room: 'LH-101', tone: 'from-blue-500/30 to-indigo-500/20 border-blue-400/40' },
    tue: { code: 'EC302', room: 'LH-201', tone: 'from-violet-500/30 to-purple-500/20 border-violet-400/40' },
    wed: { code: 'CS303', room: 'LH-102', tone: 'from-cyan-500/25 to-blue-500/15 border-cyan-400/35' },
  },
  {
    time: '10:00',
    mon: { code: 'CS302', room: 'LH-102', tone: 'from-violet-500/30 to-indigo-500/20 border-violet-400/40' },
    tue: { code: 'CS301', room: 'LH-101', tone: 'from-blue-500/30 to-cyan-500/20 border-blue-400/40' },
    wed: { code: 'ME301', room: 'LH-202', tone: 'from-indigo-500/25 to-violet-500/20 border-indigo-400/35' },
  },
  {
    time: '14:00',
    mon: { code: 'CS304 Lab', room: 'CompLab-1', tone: 'from-cyan-500/30 to-emerald-500/20 border-cyan-400/45' },
    tue: { code: 'EC305 Lab', room: 'SciLab-1', tone: 'from-purple-500/25 to-pink-500/15 border-purple-400/35' },
    wed: { code: 'CS301', room: 'LH-101', tone: 'from-blue-500/25 to-indigo-500/20 border-blue-400/35' },
  },
];

export function Hero3DVisual({
  motionPaused,
  onToggleMotion,
}: Hero3DVisualProps): React.ReactElement {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    const el = stageRef.current;
    if (!el || motionPaused) return;
    const prefersReduced =
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) return;

    const handleMove = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return;
      const rect = el.getBoundingClientRect();
      const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => {
        el.style.setProperty('--px', nx.toFixed(3));
        el.style.setProperty('--py', ny.toFixed(3));
      });
    };

    const handleLeave = () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      el.style.setProperty('--px', '0');
      el.style.setProperty('--py', '0');
    };

    el.addEventListener('pointermove', handleMove);
    el.addEventListener('pointerleave', handleLeave);
    return () => {
      el.removeEventListener('pointermove', handleMove);
      el.removeEventListener('pointerleave', handleLeave);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [motionPaused]);

  return (
    <div
      ref={stageRef}
      className="sl-3d-stage relative w-full py-4 sm:py-8 lg:py-10 select-none"
    >
      {/* Ambient 3D Halo */}
      <div
        aria-hidden="true"
        className="sl-pulse-glow pointer-events-none absolute -inset-4 rounded-full bg-gradient-to-tr from-blue-600/25 via-violet-600/25 to-cyan-400/20 blur-3xl"
      />

      <div className="sl-3d-scene relative mx-auto max-w-[600px]">
        {/* Connected Scheduling Pathways SVG Layer */}
        <svg
          aria-hidden="true"
          viewBox="0 0 600 440"
          className="sl-3d-layer-mid pointer-events-none absolute inset-0 w-full h-full hidden sm:block z-10"
          fill="none"
        >
          <defs>
            <linearGradient id="sl-conn-a" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.9" />
              <stop offset="100%" stopColor="#8b5cf6" stopOpacity="0.3" />
            </linearGradient>
            <linearGradient id="sl-conn-b" x1="1" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.9" />
              <stop offset="100%" stopColor="#22d3ee" stopOpacity="0.35" />
            </linearGradient>
          </defs>
          {/* Node arcs linking Faculty, Classroom & Session cards into Timetable Grid */}
          <path
            d="M 110 82 C 185 82, 195 148, 252 152"
            stroke="url(#sl-conn-a)"
            strokeWidth="2"
            className="sl-flow-line"
          />
          <path
            d="M 495 92 C 440 130, 425 162, 388 188"
            stroke="url(#sl-conn-b)"
            strokeWidth="2"
            className="sl-flow-line"
          />
          <path
            d="M 132 342 C 195 342, 220 295, 272 285"
            stroke="url(#sl-conn-a)"
            strokeWidth="2"
            className="sl-flow-line"
          />
          <circle cx="110" cy="82" r="4.5" fill="#38bdf8" />
          <circle cx="495" cy="92" r="4.5" fill="#c4b5fd" />
          <circle cx="132" cy="342" r="4.5" fill="#22d3ee" />
        </svg>

        {/* Main Floating Weekly Timetable Panel */}
        <div className="sl-3d-layer-back sl-glass rounded-3xl p-4 sm:p-6 relative overflow-hidden">
          <div
            aria-hidden="true"
            className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-cyan-300/60 to-transparent"
          />

          <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-white/10">
            <div className="flex items-center gap-2.5">
              <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-blue-500/30 to-violet-500/30 border border-blue-400/30 flex items-center justify-center text-cyan-300">
                <CalendarDays aria-hidden="true" className="w-4 h-4" />
              </div>
              <div>
                <div className="text-xs sm:text-sm font-bold text-white">
                  Weekly Schedule Matrix • CSE-3A
                </div>
                <div className="text-[11px] text-slate-400">
                  3rd Semester – Odd • Published v4
                </div>
              </div>
            </div>

            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/35 px-2.5 py-1 text-[11px] font-semibold text-emerald-300">
              <CheckCircle2 aria-hidden="true" className="w-3.5 h-3.5" />
              0 Hard Conflicts
            </span>
          </div>

          {/* Timetable Columns */}
          <div className="mt-4 space-y-2.5">
            <div className="grid grid-cols-[52px_1fr_1fr_1fr] gap-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400 px-1">
              <span>Slot</span>
              <span>Monday</span>
              <span>Tuesday</span>
              <span>Wednesday</span>
            </div>

            {TIMETABLE_PREVIEW_ROWS.map((row) => (
              <div
                key={row.time}
                className="grid grid-cols-[52px_1fr_1fr_1fr] gap-2 items-stretch"
              >
                <div className="flex items-center text-[11px] font-mono text-cyan-300/90 pl-1">
                  {row.time}
                </div>
                {[row.mon, row.tue, row.wed].map((cell, idx) => (
                  <div
                    key={idx}
                    className={`rounded-xl border bg-gradient-to-br p-2 transition-transform duration-300 ${cell.tone}`}
                  >
                    <div className="text-[11px] font-bold text-white truncate">{cell.code}</div>
                    <div className="text-[10px] text-slate-300/90 truncate">{cell.room}</div>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>

        {/* Top-Left Floating Faculty Profile Card */}
        <div className="sl-3d-layer-front sl-float-a sm:absolute sm:-top-7 sm:-left-6 mt-3 sm:mt-0 w-full sm:w-56 sl-glass rounded-2xl p-3.5 border-cyan-400/30 z-20">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-cyan-400/25 to-blue-600/30 border border-cyan-300/40 flex items-center justify-center text-cyan-200 shrink-0">
              <UserCheck aria-hidden="true" className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-bold text-white truncate">Dr. Anita Sharma</div>
              <div className="text-[10px] text-slate-300 truncate">CSE • Workload 14/18 hrs</div>
            </div>
          </div>
          <div className="mt-2.5 flex items-center justify-between text-[10px]">
            <span className="rounded-md bg-blue-500/20 border border-blue-400/30 px-2 py-0.5 text-blue-200 font-medium">
              CS301 Qualified
            </span>
            <span className="text-emerald-300 font-semibold">Available</span>
          </div>
        </div>

        {/* Top-Right Floating CP-SAT Session Node Card */}
        <div className="sl-3d-layer-top sl-float-b sm:absolute sm:-top-5 sm:-right-5 mt-3 sm:mt-0 w-full sm:w-52 sl-glass rounded-2xl p-3.5 border-violet-400/35 z-20">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-violet-300">
              <Cpu aria-hidden="true" className="w-3.5 h-3.5" />
              Active Session
            </span>
            <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_8px_#22d3ee]" />
          </div>
          <div className="mt-1.5 text-xs font-bold text-white">CS301 — Data Structures</div>
          <div className="mt-1 flex items-center gap-2 text-[10px] text-slate-300">
            <Clock aria-hidden="true" className="w-3 h-3 text-cyan-300" />
            Mon 09:00–10:00 • Batch CSE-3A
          </div>
        </div>

        {/* Bottom-Left Floating Classroom Availability Card */}
        <div className="sl-3d-layer-front sl-float-c sm:absolute sm:-bottom-6 sm:-left-4 mt-3 sm:mt-0 w-full sm:w-60 sl-glass rounded-2xl p-3.5 border-indigo-400/30 z-20">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-violet-500/25 to-indigo-600/30 border border-violet-400/35 flex items-center justify-center text-violet-200 shrink-0">
              <Building2 aria-hidden="true" className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-bold text-white truncate">LH-101 • CompLab-1</div>
              <div className="text-[10px] text-slate-300 truncate">Capacity 70 / 60 • Projector Ready</div>
            </div>
          </div>
          <div className="mt-2 h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div className="h-full w-4/5 rounded-full bg-gradient-to-r from-cyan-400 via-blue-500 to-violet-500" />
          </div>
        </div>

        {/* Bottom-Right Floating Hard-Constraint Validation Card */}
        <div className="sl-3d-layer-top sl-float-a sm:absolute sm:-bottom-5 sm:-right-4 mt-3 sm:mt-0 w-full sm:w-52 sl-glass rounded-2xl p-3 border-emerald-400/35 z-20">
          <div className="flex items-center gap-2">
            <ShieldCheck aria-hidden="true" className="w-4 h-4 text-emerald-300 shrink-0" />
            <div className="text-xs font-bold text-white">Validator Passed</div>
          </div>
          <p className="mt-1 text-[10px] text-slate-300 leading-snug">
            Room capacity, lab continuity &amp; zero faculty clashes verified.
          </p>
        </div>
      </div>

      {/* Motion Pause/Resume Control (WCAG 2.2.2) */}
      <div className="mt-6 sm:mt-10 flex justify-center lg:justify-end">
        <button
          type="button"
          onClick={onToggleMotion}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-slate-900/75 hover:bg-slate-800/90 px-3 py-1.5 text-[11px] font-medium text-slate-300 hover:text-white transition-colors min-h-[32px]"
        >
          {motionPaused ? (
            <>
              <Play aria-hidden="true" className="w-3 h-3 text-cyan-300" />
              Resume 3D Motion
            </>
          ) : (
            <>
              <Pause aria-hidden="true" className="w-3 h-3 text-cyan-300" />
              Pause 3D Motion
            </>
          )}
        </button>
      </div>
    </div>
  );
}
