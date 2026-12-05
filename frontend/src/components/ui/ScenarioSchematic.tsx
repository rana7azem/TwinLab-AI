import React, { useId } from 'react';
import { formatWeatherLabel } from '../../lib/format';
import type { ScenarioDefinition } from '../../lib/types';

interface ScenarioSchematicProps {
  scenario: ScenarioDefinition;
  compact?: boolean;
}

export const ScenarioSchematic: React.FC<ScenarioSchematicProps> = ({
  scenario,
  compact = false,
}) => {
  const uid = useId().replace(/:/g, '');
  const patternId = `grid-${scenario.id}-${uid}`;

  const isWet =
    scenario.weather === 'wet_rain' || scenario.weather === 'heavy_rain' || scenario.weather === 'night_wet';
  const isFog = scenario.weather === 'fog';
  const isIntersection =
    scenario.category === 'urban_intersection' || scenario.category === 'pedestrian_crossing';
  const isLowFriction = scenario.category === 'low_friction';
  const isHighway = scenario.category === 'highway_cut_in';

  return (
    <svg
      viewBox="0 0 320 120"
      className={`w-full ${compact ? 'h-24' : 'h-32'} bg-[#06090F] rounded border border-slate-800/80 select-none`}
      role="img"
      aria-label={`Technical schematic of ${scenario.title}`}
    >
      <defs>
        <pattern id={patternId} width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M 20 0 L 0 0 0 20" fill="none" stroke="rgba(148,163,184,0.06)" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="320" height="120" fill={`url(#${patternId})`} />

      <rect x="0" y="34" width="320" height="52" fill="#0F172A" />
      <line x1="0" y1="34" x2="320" y2="34" stroke="#334155" strokeWidth="1.5" />
      <line x1="0" y1="86" x2="320" y2="86" stroke="#334155" strokeWidth="1.5" />

      {isIntersection && (
        <>
          <rect x="175" y="0" width="54" height="120" fill="#0F172A" />
          <line x1="175" y1="0" x2="175" y2="34" stroke="#334155" strokeWidth="1.5" />
          <line x1="229" y1="0" x2="229" y2="34" stroke="#334155" strokeWidth="1.5" />
          <line x1="175" y1="86" x2="175" y2="120" stroke="#334155" strokeWidth="1.5" />
          <line x1="229" y1="86" x2="229" y2="120" stroke="#334155" strokeWidth="1.5" />
          {[40, 48, 56, 64, 72, 80].map((cy) => (
            <rect key={cy} x="180" y={cy} width="12" height="4" fill="#475569" />
          ))}
        </>
      )}

      <line
        x1="0"
        y1="60"
        x2="320"
        y2="60"
        stroke="#475569"
        strokeWidth="1.2"
        strokeDasharray="10 8"
      />

      {(isWet || isLowFriction) && (
        <ellipse
          cx="185"
          cy="68"
          rx={isLowFriction ? 56 : 44}
          ry="14"
          fill="#0EA5E9"
          fillOpacity={isLowFriction ? '0.18' : '0.1'}
          stroke="#38BDF8"
          strokeOpacity="0.35"
          strokeDasharray="3 3"
        />
      )}

      {isFog && (
        <rect x="130" y="20" width="190" height="80" fill="rgba(148, 163, 184, 0.14)" />
      )}

      <polygon
        points="82,73 185,53 185,93"
        fill={scenario.category === 'sensor_disturbance' ? '#F59E0B' : '#06B6D4'}
        fillOpacity="0.16"
      />

      <g transform="translate(52, 65)">
        <rect x="0" y="0" width="32" height="15" rx="3" fill="#0891B2" stroke="#67E8F9" strokeWidth="1.2" />
        <text x="16" y="-4" textAnchor="middle" className="fill-cyan-300 text-[8px] font-mono">
          EGO {scenario.defaultSpeedKmh}
        </text>
      </g>

      {scenario.category === 'pedestrian_crossing' && (
        <>
          <rect x="135" y="76" width="34" height="14" rx="2" fill="#475569" stroke="#94A3B8" strokeWidth="1" />
          <circle cx="186" cy="74" r="4" fill="#F59E0B" />
          <line x1="186" y1="74" x2="186" y2="54" stroke="#F59E0B" strokeWidth="1.2" strokeDasharray="2 2" />
        </>
      )}

      {isHighway && (
        <>
          <rect x="168" y="42" width="30" height="14" rx="2" fill="#64748B" stroke="#CBD5E1" strokeWidth="1" />
          <path d="M 183 56 Q 202 68 220 71" fill="none" stroke="#F59E0B" strokeWidth="1.4" strokeDasharray="3 2" />
        </>
      )}

      {(scenario.category === 'emergency_braking' ||
        scenario.category === 'low_friction' ||
        scenario.category === 'sensor_disturbance') && (
        <>
          <rect x="218" y="65" width="30" height="15" rx="3" fill="#475569" stroke="#CBD5E1" strokeWidth="1" />
          <rect x="215" y="67" width="3" height="11" fill="#EF4444" />
        </>
      )}

      {scenario.category === 'urban_intersection' && (
        <path d="M 84 72 Q 175 72 202 24" fill="none" stroke="#06B6D4" strokeWidth="1.5" strokeDasharray="4 3" />
      )}

      <text x="8" y="14" className="fill-slate-400 text-[8.5px] font-mono">
        {scenario.mapName} · μ={scenario.defaultFriction.toFixed(2)}
      </text>
      <text x="312" y="14" textAnchor="end" className="fill-slate-400 text-[8.5px] font-mono">
        {formatWeatherLabel(scenario.weather)}
      </text>
    </svg>
  );
};
