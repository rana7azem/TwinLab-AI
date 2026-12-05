import React from 'react';
import type { ExperimentLifecycleState } from '../../lib/types';

interface ExperimentLifecycleDiagramProps {
  currentStatus: ExperimentLifecycleState;
  compact?: boolean;
}

const MAIN_STATES: Array<{ id: ExperimentLifecycleState; label: string }> = [
  { id: 'DRAFT', label: 'Draft' },
  { id: 'VALIDATED', label: 'Validated' },
  { id: 'QUEUED', label: 'Queued' },
  { id: 'RUNNING', label: 'Running' },
  { id: 'EVALUATING', label: 'Evaluating' },
  { id: 'ANALYZING', label: 'Analyzing' },
  { id: 'COMPLETED', label: 'Completed' },
];

export const ExperimentLifecycleDiagram: React.FC<ExperimentLifecycleDiagramProps> = ({
  currentStatus,
  compact = false,
}) => {
  const activeIdx = MAIN_STATES.findIndex((s) => s.id === currentStatus);
  const isFailed = currentStatus === 'FAILED';

  return (
    <div className="w-full overflow-x-auto">
      <svg
        viewBox={compact ? '0 0 760 88' : '0 0 760 124'}
        className="w-full min-w-[600px] h-auto select-none"
        role="img"
        aria-label={`Experiment lifecycle state machine, currently ${currentStatus}`}
      >
        {MAIN_STATES.map((st, idx) => {
          const x = 14 + idx * 106;
          const y = 16;
          const w = 90;
          const h = 34;
          const isCurrent = st.id === currentStatus;
          const isPassed = activeIdx > idx || (isFailed && idx <= 3);

          const stroke = isCurrent
            ? st.id === 'VALIDATED'
              ? '#F59E0B'
              : '#06B6D4'
            : isPassed
              ? '#10B981'
              : '#1E293B';

          const fill = isCurrent
            ? st.id === 'VALIDATED'
              ? '#1F1A10'
              : '#0C2230'
            : isPassed
              ? '#0B1D19'
              : '#0D121B';

          const textColor = isCurrent
            ? st.id === 'VALIDATED'
              ? '#FCD34D'
              : '#67E8F9'
            : isPassed
              ? '#6EE7B7'
              : '#64748B';

          return (
            <g key={st.id}>
              {idx > 0 && (
                <line
                  x1={x - 16}
                  y1={y + h / 2}
                  x2={x}
                  y2={y + h / 2}
                  stroke={isPassed || isCurrent ? '#0891B2' : '#1E293B'}
                  strokeWidth="1.5"
                />
              )}
              <rect
                x={x}
                y={y}
                width={w}
                height={h}
                rx="5"
                fill={fill}
                stroke={stroke}
                strokeWidth={isCurrent ? '1.75' : '1'}
              />
              <text
                x={x + w / 2}
                y={y + 21}
                textAnchor="middle"
                fill={textColor}
                className="text-[11px] font-mono font-medium"
              >
                {st.label}
              </text>
              {st.id === 'VALIDATED' && !compact && (
                <text
                  x={x + w / 2}
                  y={y - 5}
                  textAnchor="middle"
                  className="fill-amber-400 text-[9px] font-mono"
                >
                  Approval Gate
                </text>
              )}
            </g>
          );
        })}

        {!compact && (
          <g>
            <path
              d="M 377 50 L 377 74 L 315 74"
              fill="none"
              stroke={isFailed ? '#F43F5E' : '#1E293B'}
              strokeWidth="1.4"
              strokeDasharray={isFailed ? undefined : '3 3'}
            />
            <rect
              x="220"
              y="62"
              width="95"
              height="28"
              rx="5"
              fill={isFailed ? '#2A0F18' : '#0D121B'}
              stroke={isFailed ? '#F43F5E' : '#1E293B'}
              strokeWidth={isFailed ? '1.5' : '1'}
            />
            <text
              x="267"
              y="80"
              textAnchor="middle"
              fill={isFailed ? '#FDA4AF' : '#64748B'}
              className="text-[10px] font-mono"
            >
              Failed
            </text>

            <line
              x1="315"
              y1="76"
              x2="345"
              y2="76"
              stroke={isFailed ? '#F43F5E' : '#1E293B'}
              strokeWidth="1.2"
            />

            <rect
              x="345"
              y="62"
              width="126"
              height="28"
              rx="5"
              fill={isFailed ? '#1A1320' : '#0D121B'}
              stroke={isFailed ? '#FB7185' : '#1E293B'}
              strokeWidth="1"
            />
            <text
              x="408"
              y="80"
              textAnchor="middle"
              fill={isFailed ? '#FECDD3' : '#64748B'}
              className="text-[10px] font-mono"
            >
              Failure Analysis
            </text>

            <line
              x1="471"
              y1="76"
              x2="500"
              y2="76"
              stroke={isFailed ? '#06B6D4' : '#1E293B'}
              strokeWidth="1.2"
            />

            <rect
              x="500"
              y="62"
              width="156"
              height="28"
              rx="5"
              fill={isFailed ? '#0C2230' : '#0D121B'}
              stroke={isFailed ? '#06B6D4' : '#1E293B'}
              strokeWidth="1"
            />
            <text
              x="578"
              y="80"
              textAnchor="middle"
              fill={isFailed ? '#67E8F9' : '#64748B'}
              className="text-[10px] font-mono"
            >
              Recommended Draft
            </text>

            <path
              d="M 578 90 L 578 106 L 59 106 L 59 50"
              fill="none"
              stroke={isFailed ? '#0891B2' : '#1E293B'}
              strokeWidth="1.2"
              strokeDasharray="4 3"
            />
          </g>
        )}
      </svg>
    </div>
  );
};
