import React, { useState } from 'react';
import { Eye, Grid, Radar, ShieldAlert } from 'lucide-react';
import { formatWeatherLabel } from '../../lib/format';
import type { ScenarioDefinition, SimulationRun, TelemetryPoint } from '../../lib/types';

interface SimulationViewportCanvasProps {
  run: SimulationRun;
  scenario?: ScenarioDefinition;
  sample?: TelemetryPoint;
}

const FALLBACK_SAMPLE: TelemetryPoint = {
  timeSec: 0,
  speedKmh: 0,
  brakePct: 0,
  throttlePct: 0,
  ttcSec: 9.9,
  distanceToObstacleM: 42,
  laneDeviationM: 0,
  decelerationMs2: 0,
};

export const SimulationViewportCanvas: React.FC<SimulationViewportCanvasProps> = ({
  run,
  scenario,
  sample: providedSample,
}) => {
  const sample = providedSample ?? FALLBACK_SAMPLE;
  const [cameraMode, setCameraMode] = useState<'topdown' | 'chase'>('topdown');
  const [showGrid, setShowGrid] = useState(true);
  const [showSensors, setShowSensors] = useState(true);
  const [showBrakingEnvelope, setShowBrakingEnvelope] = useState(true);

  const egoX = 150;
  const leadX = Math.min(670, Math.max(egoX + 84, egoX + 84 + sample.distanceToObstacleM * 11.2));
  const vMs = sample.speedKmh / 3.6;
  const estStopM = (vMs * vMs) / Math.max(1.5, 2 * run.friction * 9.81);
  const stopPx = Math.min(460, estStopM * 11.2);
  const criticalTtc = sample.ttcSec !== null && sample.ttcSec < 1.25;
  const ttcLabel = sample.ttcSec === null ? 'N/A' : `${sample.ttcSec.toFixed(2)}s`;
  const isWet = run.weather !== 'clear';

  return (
    <div className="bg-[#05080E] border border-slate-800/90 rounded-lg overflow-hidden">
      <div className="px-4 py-2.5 bg-[#0B101A] border-b border-slate-800/90 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-3 min-w-0">
          <span className="font-mono font-semibold text-cyan-300 whitespace-nowrap">
            CARLA Simulation Viewport
          </span>
          <span className="text-slate-600" aria-hidden="true">
            /
          </span>
          <span className="text-slate-300 truncate">
            {scenario?.mapName ?? 'CARLA Map'} · {scenario?.roadType ?? 'Urban Road'}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex items-center p-0.5 bg-[#070A10] border border-slate-800 rounded-md mr-2">
            <button
              type="button"
              onClick={() => setCameraMode('topdown')}
              className={`px-2.5 py-1 text-[11px] font-medium rounded transition-colors cursor-pointer ${
                cameraMode === 'topdown' ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Top-Down Spatial
            </button>
            <button
              type="button"
              onClick={() => setCameraMode('chase')}
              className={`px-2.5 py-1 text-[11px] font-medium rounded transition-colors cursor-pointer ${
                cameraMode === 'chase' ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Perspective Chase
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowGrid((v) => !v)}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] border cursor-pointer ${
              showGrid
                ? 'bg-[#131C2B] border-cyan-800/70 text-cyan-200'
                : 'bg-transparent border-slate-800 text-slate-400'
            }`}
          >
            <Grid className="w-3 h-3" />
            <span>Grid</span>
          </button>

          <button
            type="button"
            onClick={() => setShowSensors((v) => !v)}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] border cursor-pointer ${
              showSensors
                ? 'bg-[#131C2B] border-cyan-800/70 text-cyan-200'
                : 'bg-transparent border-slate-800 text-slate-400'
            }`}
          >
            <Radar className="w-3 h-3" />
            <span>Sensors</span>
          </button>

          <button
            type="button"
            onClick={() => setShowBrakingEnvelope((v) => !v)}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] border cursor-pointer ${
              showBrakingEnvelope
                ? 'bg-[#131C2B] border-amber-800/70 text-amber-200'
                : 'bg-transparent border-slate-800 text-slate-400'
            }`}
          >
            <ShieldAlert className="w-3 h-3" />
            <span>Braking Envelope</span>
          </button>
        </div>
      </div>

      <div className="relative bg-viewport-grid">
        {cameraMode === 'topdown' ? (
          <svg
            viewBox="0 0 800 340"
            className="w-full h-auto select-none block"
            role="img"
            aria-label="Top-down autonomous vehicle spatial telemetry replay"
          >
            {showGrid && (
              <g opacity="0.55">
                {[0, 10, 20, 30, 40, 50].map((m) => {
                  const rx = egoX + 74 + m * 11.2;
                  if (rx > 780) return null;
                  return (
                    <g key={m}>
                      <line x1={rx} y1="68" x2={rx} y2="272" stroke="#1E293B" strokeWidth="1" strokeDasharray="2 4" />
                      <text x={rx} y="60" textAnchor="middle" className="fill-slate-500 text-[9.5px] font-mono">
                        +{m}m
                      </text>
                    </g>
                  );
                })}
              </g>
            )}

            <rect x="0" y="92" width="800" height="156" fill="#0B111C" />
            <line x1="0" y1="92" x2="800" y2="92" stroke="#334155" strokeWidth="2" />
            <line x1="0" y1="248" x2="800" y2="248" stroke="#334155" strokeWidth="2" />
            <line x1="0" y1="170" x2="800" y2="170" stroke="#475569" strokeWidth="1.5" strokeDasharray="22 16" />

            {isWet && <rect x="0" y="92" width="800" height="156" fill="#0EA5E9" fillOpacity="0.04" />}

            {showBrakingEnvelope && (
              <g>
                <rect
                  x={egoX + 74}
                  y="192"
                  width={Math.max(12, stopPx)}
                  height="32"
                  rx="2"
                  fill={criticalTtc ? '#F43F5E' : '#F59E0B'}
                  fillOpacity="0.16"
                  stroke={criticalTtc ? '#FB7185' : '#FBBF24'}
                  strokeWidth="1"
                  strokeDasharray="4 3"
                />
                <text
                  x={egoX + 74 + Math.min(stopPx, 240)}
                  y="240"
                  textAnchor="end"
                  className={`text-[9.5px] font-mono ${criticalTtc ? 'fill-rose-300' : 'fill-amber-300'}`}
                >
                  Est. Stop Envelope: {estStopM.toFixed(1)} m (μ={run.friction.toFixed(2)})
                </text>
              </g>
            )}

            {showSensors && (
              <g>
                <polygon
                  points={`${egoX + 72},208 ${egoX + 340},135 ${egoX + 340},281`}
                  fill="#06B6D4"
                  fillOpacity="0.09"
                />
                <polygon
                  points={`${egoX + 72},208 ${egoX + 240},166 ${egoX + 240},250`}
                  fill="#06B6D4"
                  fillOpacity="0.11"
                />
              </g>
            )}

            <line
              x1={egoX + 74}
              y1="208"
              x2={leadX}
              y2="208"
              stroke={criticalTtc ? '#F43F5E' : '#38BDF8'}
              strokeWidth="1.5"
              strokeDasharray="5 4"
            />
            <rect
              x={(egoX + 74 + leadX) / 2 - 58}
              y="174"
              width="116"
              height="20"
              rx="3"
              fill="#070B12"
              stroke="#1E293B"
              strokeWidth="1"
            />
            <text
              x={(egoX + 74 + leadX) / 2}
              y="188"
              textAnchor="middle"
              className="fill-slate-100 text-[10px] font-mono"
            >
              {sample.distanceToObstacleM.toFixed(1)}m · TTC {ttcLabel}
            </text>

            <g transform={`translate(${egoX}, ${190 + sample.laneDeviationM * 26})`}>
              <rect
                x="0"
                y="0"
                width="74"
                height="36"
                rx="6"
                fill="#0E7490"
                stroke="#67E8F9"
                strokeWidth="1.5"
              />
              <rect x="44" y="6" width="16" height="24" rx="2" fill="#082F49" />
              <rect x="14" y="6" width="10" height="24" rx="2" fill="#082F49" />
              {sample.brakePct > 10 && <rect x="-3" y="4" width="3" height="28" fill="#F43F5E" />}
              <text x="37" y="-8" textAnchor="middle" className="fill-cyan-300 text-[10px] font-mono font-semibold">
                EGO · {sample.speedKmh.toFixed(1)} km/h
              </text>
            </g>

            <g transform={`translate(${leadX}, 190)`}>
              <rect
                x="0"
                y="0"
                width="72"
                height="36"
                rx="6"
                fill="#334155"
                stroke="#94A3B8"
                strokeWidth="1.5"
              />
              <rect x="10" y="6" width="14" height="24" rx="2" fill="#0F172A" />
              <rect x="-3" y="4" width="3" height="28" fill="#EF4444" />
              <text x="36" y="-8" textAnchor="middle" className="fill-slate-300 text-[10px] font-mono">
                LEAD TARGET
              </text>
            </g>

            {scenario?.pedestrianPresence && (
              <g transform="translate(530, 74)">
                <circle cx="0" cy="0" r="7" fill="#F59E0B" />
                <line x1="0" y1="8" x2="0" y2="95" stroke="#F59E0B" strokeWidth="1.2" strokeDasharray="3 3" />
                <text x="12" y="4" className="fill-amber-300 text-[10px] font-mono">
                  PEDESTRIAN CROSSING
                </text>
              </g>
            )}

            <text x="16" y="24" className="fill-slate-400 text-[10px] font-mono">
              CARLA STREAM OFFLINE · SPATIAL TELEMETRY REPLAY
            </text>
            <text x="784" y="24" textAnchor="end" className="fill-amber-300 text-[10px] font-mono">
              {run.isDemoData ? 'DEMO TELEMETRY PLAYBACK' : 'RECORDED TELEMETRY PLAYBACK'}
            </text>
            <text x="16" y="324" className="fill-slate-400 text-[10px] font-mono">
              Brake: {sample.brakePct}% · Decel: {sample.decelerationMs2} m/s² · Lane Offset:{' '}
              {sample.laneDeviationM.toFixed(2)} m
            </text>
          </svg>
        ) : (
          <svg
            viewBox="0 0 800 340"
            className="w-full h-auto select-none block"
            role="img"
            aria-label="Perspective chase view autonomous vehicle telemetry replay"
          >
            <rect x="0" y="0" width="800" height="145" fill="#080D16" />
            <line x1="0" y1="145" x2="800" y2="145" stroke="#1E293B" strokeWidth="1" />

            <polygon points="340,145 460,145 760,340 40,340" fill="#0E1420" stroke="#334155" strokeWidth="1.5" />
            <line x1="400" y1="145" x2="400" y2="340" stroke="#475569" strokeWidth="2" strokeDasharray="16 14" />

            {showBrakingEnvelope && (
              <polygon
                points="360,215 440,215 495,295 305,295"
                fill={criticalTtc ? '#F43F5E' : '#06B6D4'}
                fillOpacity="0.14"
                stroke={criticalTtc ? '#FB7185' : '#38BDF8'}
                strokeWidth="1"
              />
            )}

            {(() => {
              const scale = Math.max(0.4, Math.min(1.3, 28 / Math.max(8, sample.distanceToObstacleM + 10)));
              const w = 68 * scale;
              const h = 36 * scale;
              const y = 162 + scale * 32;
              return (
                <g transform={`translate(${400 - w / 2}, ${y})`}>
                  <rect width={w} height={h} rx="4" fill="#334155" stroke="#CBD5E1" strokeWidth="1.2" />
                  <rect x="4" y={h - 9} width="12" height="5" fill="#EF4444" />
                  <rect x={w - 16} y={h - 9} width="12" height="5" fill="#EF4444" />
                  <text x={w / 2} y="-8" textAnchor="middle" className="fill-slate-200 text-[10px] font-mono">
                    {sample.distanceToObstacleM.toFixed(1)} m · TTC {ttcLabel}
                  </text>
                </g>
              );
            })()}

            <path d="M 270 340 L 315 296 L 485 296 L 530 340 Z" fill="#0E7490" stroke="#67E8F9" strokeWidth="1.5" />
            <text x="400" y="324" textAnchor="middle" className="fill-slate-100 text-[11px] font-mono font-semibold">
              EGO · {sample.speedKmh.toFixed(1)} km/h
            </text>

            <text x="16" y="24" className="fill-slate-400 text-[10px] font-mono">
              PERSPECTIVE CHASE REPLAY · LIVE CARLA STREAM OFFLINE
            </text>
          </svg>
        )}

        <div className="px-4 py-2 bg-[#090D14]/95 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <Eye className="w-3.5 h-3.5 text-cyan-400" />
            <span>Live CARLA video stream offline — displaying synchronized telemetry replay.</span>
          </span>
          <span className="font-mono tabular-nums text-slate-300">
            Weather: {formatWeatherLabel(run.weather)} · Friction: μ={run.friction.toFixed(2)}
          </span>
        </div>
      </div>
    </div>
  );
};
