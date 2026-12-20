import React, { useState } from 'react';
import type { TelemetryPoint } from '../../lib/types';

interface TelemetryLineChartProps {
  data: TelemetryPoint[];
  metricKey: 'speedKmh' | 'leadSpeedKmh' | 'brakePct' | 'throttlePct' | 'ttcSec' | 'laneDeviationM' | 'distanceToLeadM';
  title: string;
  unit: string;
  strokeColor: string;
  yMax: number;
  secondaryMetricKey?: TelemetryLineChartProps['metricKey'];
  secondaryStrokeColor?: string;
  secondaryLabel?: string;
  thresholdValue?: number;
  thresholdLabel?: string;
  currentTimeSec?: number;
}

export const TelemetryLineChart: React.FC<TelemetryLineChartProps> = ({
  data,
  metricKey,
  title,
  unit,
  strokeColor,
  yMax,
  secondaryMetricKey,
  secondaryStrokeColor = '#F59E0B',
  secondaryLabel,
  thresholdValue,
  thresholdLabel,
  currentTimeSec,
}) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const width = 480;
  const height = 160;
  const padL = 38;
  const padR = 14;
  const padT = 14;
  const padB = 26;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const maxT = data.length > 0 ? data[data.length - 1].timeSec : 5;
  const getX = (t: number) => padL + (t / Math.max(0.1, maxT)) * plotW;
  const getY = (val: number | null | undefined) => {
    const safeValue = val ?? 0;
    return padT + plotH - (Math.min(yMax, Math.max(0, safeValue)) / yMax) * plotH;
  };

  const pathD = data
    .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${getX(pt.timeSec).toFixed(1)} ${getY(pt[metricKey]).toFixed(1)}`)
    .join(' ');

  const areaD =
    data.length > 0
      ? `${pathD} L ${getX(data[data.length - 1].timeSec).toFixed(1)} ${(padT + plotH).toFixed(1)} L ${getX(
          data[0].timeSec
        ).toFixed(1)} ${(padT + plotH).toFixed(1)} Z`
      : '';

  const activeIdx = hoverIdx !== null ? hoverIdx : data.length - 1;
  const activePoint = data[activeIdx];

  return (
    <div className="bg-[#101622] border border-slate-800/90 rounded-lg p-4">
      <div className="flex items-baseline justify-between gap-2 mb-2">
        <span className="text-xs font-medium text-slate-300">{title}</span>
        {activePoint && (
          <span className="text-xs font-mono tabular-nums text-slate-200">
            t={activePoint.timeSec.toFixed(2)}s ·{' '}
            <strong style={{ color: strokeColor }}>
              {activePoint[metricKey] ?? 'N/A'} {unit}
            </strong>
            {secondaryMetricKey && (
              <span style={{ color: secondaryStrokeColor }}>
                {' · '}{activePoint[secondaryMetricKey] ?? 'N/A'} {secondaryLabel ?? unit}
              </span>
            )}
          </span>
        )}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-36 select-none overflow-visible"
        role="img"
        aria-label={`${title} telemetry curve`}
        onMouseLeave={() => setHoverIdx(null)}
      >
        {[0, 0.5, 1].map((frac) => {
          const y = padT + plotH * (1 - frac);
          const labelVal = Math.round(yMax * frac * 10) / 10;
          return (
            <g key={frac}>
              <line x1={padL} x2={width - padR} y1={y} y2={y} stroke="#1E293B" strokeWidth="1" />
              <text x={padL - 6} y={y + 3} textAnchor="end" className="fill-slate-500 text-[10px] font-mono">
                {labelVal}
              </text>
            </g>
          );
        })}

        {thresholdValue !== undefined && (
          <g>
            <line
              x1={padL}
              x2={width - padR}
              y1={getY(thresholdValue)}
              y2={getY(thresholdValue)}
              stroke="#F59E0B"
              strokeWidth="1"
              strokeDasharray="4 3"
            />
            {thresholdLabel && (
              <text
                x={width - padR}
                y={getY(thresholdValue) - 4}
                textAnchor="end"
                className="fill-amber-400 text-[9px] font-mono"
              >
                {thresholdLabel}
              </text>
            )}
          </g>
        )}

        {areaD && <path d={areaD} fill={strokeColor} fillOpacity="0.09" />}
        {pathD && <path d={pathD} fill="none" stroke={strokeColor} strokeWidth="2" strokeLinejoin="round" />}

        {secondaryMetricKey && (
          <path
            d={data
              .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${getX(pt.timeSec).toFixed(1)} ${getY(pt[secondaryMetricKey]).toFixed(1)}`)
              .join(' ')}
            fill="none"
            stroke={secondaryStrokeColor}
            strokeWidth="2"
            strokeLinejoin="round"
            strokeDasharray="5 3"
          />
        )}

        {currentTimeSec !== undefined && (
          <line
            x1={getX(currentTimeSec)}
            x2={getX(currentTimeSec)}
            y1={padT}
            y2={padT + plotH}
            stroke="#38BDF8"
            strokeWidth="1.25"
          />
        )}

        {hoverIdx !== null && activePoint && (
          <g>
            <line
              x1={getX(activePoint.timeSec)}
              x2={getX(activePoint.timeSec)}
              y1={padT}
              y2={padT + plotH}
              stroke="#475569"
              strokeWidth="1"
              strokeDasharray="2 2"
            />
            <circle
              cx={getX(activePoint.timeSec)}
              cy={getY(activePoint[metricKey])}
              r="3.5"
              fill={strokeColor}
              stroke="#090D14"
              strokeWidth="1.5"
            />
          </g>
        )}

        {data.map((pt, idx) => {
          const colW = plotW / Math.max(1, data.length);
          return (
            <rect
              key={`${idx}-${pt.timeSec}`}
              x={getX(pt.timeSec) - colW / 2}
              y={padT}
              width={colW}
              height={plotH}
              fill="transparent"
              onMouseEnter={() => setHoverIdx(idx)}
            />
          );
        })}

        {[0, 0.2, 0.4, 0.6, 0.8, 1].map((frac) => {
          const sec = Number((maxT * frac).toFixed(1));
          return (
            <text
              key={frac}
              x={getX(sec)}
              y={height - 6}
              textAnchor="middle"
              className="fill-slate-500 text-[10px] font-mono"
            >
              {sec}s
            </text>
          );
        })}
      </svg>
    </div>
  );
};
