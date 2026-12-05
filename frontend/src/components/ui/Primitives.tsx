import React from 'react';
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  Clock,
  FileEdit,
  HelpCircle,
  Info,
  Loader2,
  Play,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import type { ExperimentLifecycleState } from '../../lib/types';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'success';
  size?: 'sm' | 'md';
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'secondary',
  size = 'md',
  className = '',
  children,
  ...props
}) => {
  const base =
    'inline-flex items-center justify-center gap-2 font-medium rounded-md transition-colors duration-150 whitespace-nowrap shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#090D14] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer';

  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
  }[size];

  const variants = {
    primary: 'bg-cyan-600 text-white hover:bg-cyan-500 border border-cyan-500/40',
    secondary: 'bg-[#151D2C] text-slate-200 hover:bg-[#1C2638] border border-slate-700/80',
    ghost: 'bg-transparent text-slate-300 hover:text-white hover:bg-slate-800/60 border border-transparent',
    danger: 'bg-rose-950/60 text-rose-200 hover:bg-rose-900/70 border border-rose-800/70',
    success: 'bg-emerald-700 text-white hover:bg-emerald-600 border border-emerald-600/50',
  }[variant];

  return (
    <button className={`${base} ${sizes} ${variants} ${className}`} {...props}>
      {children}
    </button>
  );
};

export const SurfacePanel: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div className={`bg-[#101622] border border-slate-800/90 rounded-lg ${className}`}>{children}</div>
);

export const SectionHeader: React.FC<{
  title: string;
  description?: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-800/80">
    <div className="min-w-0">
      <h2 className="text-lg font-semibold text-slate-100 tracking-tight text-balance">{title}</h2>
      {description && <p className="text-sm text-slate-400 mt-0.5 max-w-3xl">{description}</p>}
    </div>
    {action && <div className="flex items-center gap-2 shrink-0">{action}</div>}
  </div>
);

export const StatusLabel: React.FC<{
  status: ExperimentLifecycleState | 'PASS' | 'WARNING' | 'FAIL' | 'SAFE' | 'FAILURE';
  liveDot?: boolean;
}> = ({ status, liveDot = false }) => {
  const map: Record<string, { label: string; color: string; Icon: React.FC<{ className?: string }> }> = {
    DRAFT: { label: 'Draft', color: 'text-slate-300', Icon: FileEdit },
    VALIDATED: { label: 'Validated (Awaiting Approval)', color: 'text-amber-400', Icon: ShieldCheck },
    QUEUED: { label: 'Queued', color: 'text-cyan-400', Icon: Clock },
    RUNNING: { label: 'Running', color: 'text-cyan-300', Icon: Play },
    EVALUATING: { label: 'Evaluating', color: 'text-cyan-400', Icon: Loader2 },
    ANALYZING: { label: 'Analyzing', color: 'text-cyan-400', Icon: Loader2 },
    COMPLETED: { label: 'Completed', color: 'text-emerald-400', Icon: CheckCircle2 },
    FAILED: { label: 'Failed', color: 'text-rose-400', Icon: XCircle },
    ARCHIVED: { label: 'Archived', color: 'text-slate-400', Icon: Archive },
    PASS: { label: 'Pass', color: 'text-emerald-400', Icon: CheckCircle2 },
    SAFE: { label: 'Safe', color: 'text-emerald-400', Icon: CheckCircle2 },
    WARNING: { label: 'Warning', color: 'text-amber-400', Icon: AlertTriangle },
    FAIL: { label: 'Fail', color: 'text-rose-400', Icon: XCircle },
    FAILURE: { label: 'Failure', color: 'text-rose-400', Icon: XCircle },
  };

  const entry = map[status] ?? { label: status, color: 'text-slate-300', Icon: Info };
  const { label, color, Icon } = entry;

  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium whitespace-nowrap ${color}`}>
      {liveDot && status === 'RUNNING' ? (
        <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" aria-hidden="true" />
      ) : (
        <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      )}
      <span>{label}</span>
    </span>
  );
};

export const TooltipHint: React.FC<{ text: string }> = ({ text }) => (
  <span className="group relative inline-flex items-center ml-1 align-middle">
    <HelpCircle className="w-3.5 h-3.5 text-slate-500 hover:text-slate-300 cursor-help" aria-label={text} />
    <span
      role="tooltip"
      className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity duration-150 absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-64 px-3 py-2 text-xs text-slate-200 bg-[#151D2C] border border-slate-700 rounded-md shadow-lg z-40 leading-relaxed"
    >
      {text}
    </span>
  </span>
);

export const MetricCell: React.FC<{
  label: string;
  value: string | number;
  unit?: string;
  note?: string;
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'accent';
}> = ({ label, value, unit, note, tone = 'neutral' }) => {
  const toneClass = {
    neutral: 'text-slate-100',
    success: 'text-emerald-400',
    warning: 'text-amber-400',
    danger: 'text-rose-400',
    accent: 'text-cyan-300',
  }[tone];

  return (
    <div className="px-4 py-3">
      <div className="text-xs text-slate-400 font-medium">{label}</div>
      <div className="mt-1 flex items-baseline gap-1.5">
        <span className={`text-2xl font-mono font-semibold tabular-nums ${toneClass}`}>{value}</span>
        {unit && <span className="text-xs font-mono text-slate-400">{unit}</span>}
      </div>
      {note && <div className="mt-1 text-xs text-slate-400 truncate">{note}</div>}
    </div>
  );
};

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ title, description, actionLabel, onAction }) => (
  <div className="flex flex-col items-center justify-center text-center py-12 px-6 border border-dashed border-slate-800 rounded-lg bg-[#0C111B]">
    <p className="text-sm font-medium text-slate-200">{title}</p>
    <p className="text-xs text-slate-400 mt-1.5 max-w-md leading-relaxed">{description}</p>
    {actionLabel && onAction && (
      <Button variant="primary" size="sm" onClick={onAction} className="mt-4">
        {actionLabel}
      </Button>
    )}
  </div>
);

export const DemoOriginNotice: React.FC<{
  label?: string;
  detail: string;
}> = ({ label = 'Demonstration Dataset', detail }) => (
  <div className="flex items-start gap-2.5 px-3.5 py-2.5 rounded-md bg-[#131B29] border border-slate-700/80 text-xs text-slate-300">
    <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" aria-hidden="true" />
    <div>
      <span className="font-semibold text-slate-100">{label}: </span>
      <span className="text-slate-300">{detail}</span>
    </div>
  </div>
);
