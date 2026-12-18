import React from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { isLiveRegistry } from '../../services/api';
import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Compass,
  FlaskConical,
  Layers,
  LayoutDashboard,
  ShieldAlert,
  X,
} from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import type { RoutePath } from '../../lib/types';
import { StatusLabel } from '../ui/Primitives';

interface NavGroup {
  label: string;
  items: Array<{
    to: RoutePath;
    label: string;
    Icon: React.FC<{ className?: string }>;
  }>;
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Command & Registry',
    items: [
      { to: '/', label: 'Command Center', Icon: LayoutDashboard },
      { to: '/experiments', label: 'Experiments & Studio', Icon: FlaskConical },
      { to: '/scenarios', label: 'Scenario Library', Icon: Layers },
    ],
  },
  {
    label: 'Design & Execution',
    items: [{ to: '/simulation', label: 'Simulation Workspace', Icon: Activity }],
  },
  {
    label: 'Agents & Verification',
    items: [
      { to: '/assistant', label: 'Engineering AI', Icon: Bot },
      { to: '/safety-boundaries', label: 'Safety Boundaries', Icon: ShieldAlert },
      { to: '/failure-analysis', label: 'Failure Analysis', Icon: Compass },
      { to: '/analytics', label: 'Analytics & Comparison', Icon: BarChart3 },
      { to: '/engineering-memory', label: 'Engineering Memory', Icon: BookOpen },
    ],
  },
];

interface SidebarProps {
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ onCloseMobile }) => {
  const navigate = useNavigate();
  const { pathname, search } = useLocation();
  const live = pathname === '/experiments' && isLiveRegistry(new URLSearchParams(search));
  const { isMockMode, loadError, experiments, activeExperiment, setActiveExperimentId, setStudioFocusMode } =
    useTwinLab();

  const pendingApprovalsCount = experiments.filter((e) => e.status === 'VALIDATED').length;

  return (
    <div className="flex flex-col h-full bg-[#090D15] border-r border-slate-800/90">
      <div className="px-5 h-14 border-b border-slate-800/90 flex items-center justify-between">
        <button
          type="button"
          onClick={() => {
            navigate('/');
            onCloseMobile?.();
          }}
          className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded cursor-pointer flex items-center gap-2.5"
        >
          <svg viewBox="0 0 24 24" className="w-5 h-5 shrink-0" aria-hidden="true">
            <rect x="2" y="4" width="12" height="12" rx="2" fill="none" stroke="#06B6D4" strokeWidth="1.75" />
            <rect x="10" y="8" width="12" height="12" rx="2" fill="#090D15" stroke="#67E8F9" strokeWidth="1.75" />
          </svg>
          <span className="text-base font-bold tracking-tight text-slate-100 whitespace-nowrap">
            TwinLab AI
          </span>
        </button>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-slate-400 hover:text-slate-100 rounded-md"
            aria-label="Close navigation menu"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Active Experiment Context Switcher */}
      {live ? <div className="p-4 text-xs text-cyan-300">Live drafts · Other tools use demo data</div> :
      <div className="px-4 py-3.5 border-b border-slate-800/80 bg-[#0C121D]">
        <label htmlFor="active-exp-select" className="block text-[11px] font-medium text-slate-400 mb-1.5">
          Active Experiment Context
        </label>
        <select
          id="active-exp-select"
          value={activeExperiment?.id ?? ''}
          onChange={(e) => setActiveExperimentId(e.target.value)}
          disabled={experiments.length === 0}
          className="w-full bg-[#121B2B] border border-slate-700/80 rounded-md px-2.5 py-1.5 text-xs text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 cursor-pointer disabled:opacity-50"
        >
          {experiments.length === 0 ? (
            <option value="">No experiments</option>
          ) : (
            experiments.map((exp) => (
              <option key={exp.id} value={exp.id}>
                {exp.code} · {exp.title}
              </option>
            ))
          )}
        </select>
        {activeExperiment && (
          <div className="mt-2.5 flex items-center justify-between gap-2">
            <StatusLabel status={activeExperiment.status} liveDot />
            <span className="text-[11px] font-mono tabular-nums text-slate-400">
              {activeExperiment.completedRuns}/{activeExperiment.targetRuns} runs
            </span>
          </div>
        )}
      </div>}

      {/* Navigation Groups */}
      <nav aria-label="Primary Engineering Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-2.5 mb-1.5 text-[11px] font-medium text-slate-500">{group.label}</div>
            <ul className="space-y-0.5">
              {group.items.map(({ to, label, Icon }) => {
                const showApprovalHint = !live && to === '/experiments' && pendingApprovalsCount > 0;
                return (
                  <li key={to}>
                    <NavLink
                      to={live && to === '/experiments' ? '/experiments?mode=live' : to}
                      end={to === '/'}
                      onClick={() => {
                        if (to === '/experiments') {
                          setStudioFocusMode(false);
                        }
                        onCloseMobile?.();
                      }}
                      className={({ isActive }) =>
                        `w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-md text-[13px] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
                          isActive
                            ? 'bg-[#142033] text-cyan-300 font-medium border border-cyan-900/50'
                            : 'text-slate-300 hover:bg-[#101827] hover:text-slate-100 border border-transparent'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <span className="flex items-center gap-2.5 min-w-0">
                            <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-cyan-400' : 'text-slate-400'}`} />
                            <span className="truncate">{label}</span>
                          </span>
                          {showApprovalHint && (
                            <span
                              title={`${pendingApprovalsCount} experiment(s) awaiting approval`}
                              className="text-[11px] font-mono tabular-nums text-amber-400 shrink-0"
                            >
                              {pendingApprovalsCount}
                            </span>
                          )}
                        </>
                      )}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Honest Boundary Footer */}
      <div className="px-4 py-3 border-t border-slate-800/90 text-[11px] text-slate-400 space-y-0.5">
        <div className="text-slate-300 font-medium">
          {live ? 'Live Experiment API' : loadError ? 'Backend Disconnected' : isMockMode ? 'Demo Service Mode' : 'Live FastAPI Backend'}
        </div>
        <div>CARLA / ROS2 / VSI runner offline</div>
      </div>
    </div>
  );
};
