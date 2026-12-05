import React, { useState } from 'react';
import type { RedTeamBoundaryPoint } from '../../lib/types';

interface SafetyBoundaryPlotProps {
  points: RedTeamBoundaryPoint[];
  selectedPointId?: string;
  onSelectPoint?: (point: RedTeamBoundaryPoint) => void;
}

export const SafetyBoundaryPlot: React.FC<SafetyBoundaryPlotProps> = ({
  points,
  selectedPointId,
  onSelectPoint,
}) => {
  const [hovered, setHovered] = useState<RedTeamBoundaryPoint | null>(null);

  const width = 680;
  const height = 290;
  const padL = 56;
  const padR = 24;
  const padT = 20;
  const padB = 42;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const minSpeed = 35;
  const maxSpeed = 85;
  const minFriction = 0.2;
  const maxFriction = 0.65;

  const xOf = (speed: number) => padL + ((speed - minSpeed) / (maxSpeed - minSpeed)) * plotW;
  const yOf = (friction: number) =>
    padT + plotH - ((friction - minFriction) / (maxFriction - minFriction)) * plotH;

  const colorMap: Record<RedTeamBoundaryPoint['classification'], string> = {
    SAFE: '#10B981',
    WARNING: '#F59E0B',
    FAILURE: '#EF4444',
  };

  const active = hovered ?? points.find((p) => p.id === selectedPointId) ?? null;

  return (
    <div className="w-full">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3 text-xs">
        <div className="flex items-center gap-5 text-slate-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" aria-hidden="true" />
            Safe Region
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500" aria-hidden="true" />
            Warning Margin (TTC &lt; 1.5 s)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-rose-500" aria-hidden="true" />
            Failure / Collision
          </span>
        </div>
        <div className="font-mono tabular-nums text-slate-300">
          {active ? (
            <span>
              {active.runId} · {active.speedKmh} km/h · μ={active.friction.toFixed(2)} ·{' '}
              <span
                className={
                  active.classification === 'SAFE'
                    ? 'text-emerald-400'
                    : active.classification === 'WARNING'
                      ? 'text-amber-400'
                      : 'text-rose-400'
                }
              >
                {active.classification}
              </span>{' '}
              (Min Dist {active.minDistanceM} m)
            </span>
          ) : (
            <span className="text-slate-400">Hover or select any run sample to inspect boundary metrics</span>
          )}
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto bg-[#0C111B] border border-slate-800/80 rounded-md cursor-crosshair"
        role="img"
        aria-label="Safety boundary scatter map of speed versus road friction"
      >
        <polygon
          points={`${xOf(46)},${yOf(0.2)} ${xOf(76)},${yOf(0.49)} ${xOf(85)},${yOf(0.49)} ${xOf(85)},${yOf(0.36)} ${xOf(57)},${yOf(0.2)}`}
          fill="#F59E0B"
          fillOpacity="0.06"
        />
        <line
          x1={xOf(50)}
          y1={yOf(0.2)}
          x2={xOf(85)}
          y2={yOf(0.43)}
          stroke="#F59E0B"
          strokeOpacity="0.45"
          strokeWidth="1.2"
          strokeDasharray="5 4"
        />

        {[0.2, 0.3, 0.4, 0.5, 0.6, 0.65].map((f) => (
          <g key={f}>
            <line x1={padL} x2={width - padR} y1={yOf(f)} y2={yOf(f)} stroke="#1E293B" strokeWidth="1" />
            <text x={padL - 8} y={yOf(f) + 3} textAnchor="end" className="fill-slate-400 text-[10px] font-mono">
              {f.toFixed(2)}
            </text>
          </g>
        ))}

        {[35, 45, 55, 65, 75, 85].map((s) => (
          <g key={s}>
            <line x1={xOf(s)} x2={xOf(s)} y1={padT} y2={padT + plotH} stroke="#1E293B" strokeWidth="1" />
            <text x={xOf(s)} y={padT + plotH + 16} textAnchor="middle" className="fill-slate-400 text-[10px] font-mono">
              {s}
            </text>
          </g>
        ))}

        <text x={padL + plotW / 2} y={height - 8} textAnchor="middle" className="fill-slate-400 text-[11px]">
          Initial Ego Speed (km/h)
        </text>
        <text
          x={15}
          y={padT + plotH / 2}
          textAnchor="middle"
          transform={`rotate(-90 15 ${padT + plotH / 2})`}
          className="fill-slate-400 text-[11px]"
        >
          Tire-Road Friction (μ)
        </text>

        {points.map((pt) => {
          const isSelected = pt.id === selectedPointId || pt.id === hovered?.id;
          return (
            <circle
              key={pt.id}
              cx={xOf(pt.speedKmh)}
              cy={yOf(pt.friction)}
              r={isSelected ? 6 : 4.2}
              fill={colorMap[pt.classification]}
              fillOpacity={0.9}
              stroke={isSelected ? '#F8FAFC' : '#090D14'}
              strokeWidth={isSelected ? 2 : 1}
              className="cursor-pointer transition-transform duration-150"
              onMouseEnter={() => setHovered(pt)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => onSelectPoint?.(pt)}
            />
          );
        })}
      </svg>
    </div>
  );
};
