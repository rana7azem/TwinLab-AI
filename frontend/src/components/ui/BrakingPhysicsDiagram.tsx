import React from 'react';

interface BrakingPhysicsDiagramProps {
  speedKmh: number;
  friction: number;
  brakeResponseMs: number;
  stoppingDistanceM: number;
  targetClearanceM: number;
  collisionDetected: boolean;
}

export const BrakingPhysicsDiagram: React.FC<BrakingPhysicsDiagramProps> = ({
  speedKmh,
  friction,
  brakeResponseMs,
  stoppingDistanceM,
  targetClearanceM,
  collisionDetected,
}) => {
  const speedMs = speedKmh / 3.6;
  const reactionDist = Number((speedMs * (brakeResponseMs / 1000)).toFixed(1));
  const brakingDist = Number(Math.max(1, stoppingDistanceM - reactionDist).toFixed(1));
  const maxScaleM = Math.max(60, stoppingDistanceM + 8, targetClearanceM + 8);
  const toX = (m: number) => 28 + (m / maxScaleM) * 580;

  return (
    <div className="bg-[#0B0F17] border border-slate-800/90 rounded-lg p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-semibold text-slate-200">
          Stopping Distance Breakdown vs. Target Obstacle Clearance
        </span>
        <span className="font-mono tabular-nums text-slate-400">
          {speedKmh} km/h ({speedMs.toFixed(1)} m/s) · μ = {friction.toFixed(2)} · Latency {brakeResponseMs} ms
        </span>
      </div>

      <svg
        viewBox="0 0 640 105"
        className="w-full h-auto select-none"
        role="img"
        aria-label="Stopping distance physics breakdown diagram"
      >
        <line x1="28" y1="68" x2="612" y2="68" stroke="#334155" strokeWidth="1" />
        {[0, 15, 30, 45, 60].map((m) => (
          <g key={m}>
            <line x1={toX(m)} y1="65" x2={toX(m)} y2="71" stroke="#475569" strokeWidth="1" />
            <text x={toX(m)} y="84" textAnchor="middle" className="fill-slate-500 text-[10px] font-mono">
              {m}m
            </text>
          </g>
        ))}

        <rect
          x={toX(0)}
          y="30"
          width={Math.max(6, toX(reactionDist) - toX(0))}
          height="24"
          fill="#F59E0B"
          fillOpacity="0.85"
          rx="2"
        />
        <text x={toX(reactionDist / 2)} y="22" textAnchor="middle" className="fill-amber-300 text-[9.5px] font-mono">
          Delay {reactionDist}m
        </text>

        <rect
          x={toX(reactionDist)}
          y="30"
          width={Math.max(10, toX(stoppingDistanceM) - toX(reactionDist))}
          height="24"
          fill={collisionDetected ? '#F43F5E' : '#06B6D4'}
          fillOpacity="0.85"
          rx="2"
        />
        <text
          x={toX(reactionDist + brakingDist / 2)}
          y="46"
          textAnchor="middle"
          className="fill-slate-950 text-[10px] font-mono font-semibold"
        >
          Braking {brakingDist}m (Total {stoppingDistanceM.toFixed(1)}m)
        </text>

        <line
          x1={toX(targetClearanceM)}
          y1="14"
          x2={toX(targetClearanceM)}
          y2="72"
          stroke="#10B981"
          strokeWidth="2"
          strokeDasharray="4 3"
        />
        <text
          x={toX(targetClearanceM)}
          y="11"
          textAnchor="middle"
          className="fill-emerald-400 text-[10px] font-mono font-semibold"
        >
          Clearance {targetClearanceM}m
        </text>
      </svg>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
        <span>
          Margin:{' '}
          <strong
            className={`font-mono tabular-nums ${
              collisionDetected ? 'text-rose-400' : 'text-emerald-400'
            }`}
          >
            {targetClearanceM - stoppingDistanceM >= 0 ? '+' : ''}
            {(targetClearanceM - stoppingDistanceM).toFixed(1)} m
          </strong>
        </span>
        <span>
          {collisionDetected
            ? 'Stopping distance exceeded available obstacle clearance.'
            : 'Vehicle halted within available obstacle clearance.'}
        </span>
      </div>
    </div>
  );
};
