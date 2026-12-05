import React, { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, Cpu, Pause, Play, RotateCcw, Square, WifiOff } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { formatWeatherLabel, getRunEventTimeline } from '../../lib/format';
import type { TelemetryPoint } from '../../lib/types';
import { Button, EmptyState, MetricCell, SectionHeader, StatusLabel, SurfacePanel } from '../../components/ui/Primitives';
import { SimulationViewportCanvas } from '../../components/ui/SimulationViewportCanvas';
import { TelemetryLineChart } from '../../components/ui/TelemetryLineChart';

const FALLBACK_TELEMETRY_SAMPLE: TelemetryPoint = {
  timeSec: 0,
  speedKmh: 0,
  brakePct: 0,
  throttlePct: 0,
  ttcSec: 9.9,
  distanceToObstacleM: 42,
  laneDeviationM: 0,
  decelerationMs2: 0,
};

export const SimulationPage: React.FC = () => {
  const { activeExperiment, experiments, runs, activeRun, selectRun, scenarios, isMockMode } = useTwinLab();
  const { openRunInFailureAnalysis } = useTwinLabNavigation();

  const expRuns = activeExperiment ? runs.filter((r) => r.experimentId === activeExperiment.id) : [];
  const currentRun = runs.find((r) => r.id === activeRun?.id) ?? expRuns[0] ?? runs[0] ?? null;
  const runExperiment =
    (currentRun ? experiments.find((e) => e.id === currentRun.experimentId) : undefined) ?? activeExperiment;
  const scenario = currentRun ? scenarios.find((s) => s.id === currentRun.scenarioId) ?? scenarios[0] : scenarios[0];
  const telemetry = currentRun?.telemetry ?? [];

  const [replayIndex, setReplayIndex] = useState<number>(Math.max(0, telemetry.length - 1));
  const [isReplaying, setIsReplaying] = useState(false);
  const [telemetryDrawerOpen, setTelemetryDrawerOpen] = useState(true);

  useEffect(() => {
    setReplayIndex(Math.max(0, telemetry.length - 1));
    setIsReplaying(false);
  }, [currentRun?.id, telemetry.length]);

  useEffect(() => {
    if (!isReplaying || telemetry.length === 0) return;
    const timer = window.setInterval(() => {
      setReplayIndex((idx) => {
        if (idx >= telemetry.length - 1) {
          setIsReplaying(false);
          return idx;
        }
        return idx + 1;
      });
    }, 240);
    return () => window.clearInterval(timer);
  }, [isReplaying, telemetry.length]);

  if (!currentRun || !runExperiment) {
    return (
      <EmptyState
        title="No simulation runs available"
        description="Create and queue an experiment in the Registry or connect the Simulation Hub backend to view telemetry."
      />
    );
  }

  const clampedIndex = Math.min(replayIndex, Math.max(0, telemetry.length - 1));
  const sample = telemetry[clampedIndex] ?? telemetry[telemetry.length - 1] ?? FALLBACK_TELEMETRY_SAMPLE;
  const eventTimeline = getRunEventTimeline(currentRun, sample.brakePct);

  return (
    <div className="space-y-6">
      <SectionHeader
        title={`Simulation Workspace · ${runExperiment.code}`}
        description="Dedicated Digital Twin testing workstation: CARLA viewport, Simulation Hub controls, VSI time-advancer state, and synchronized telemetry."
        action={
          <div className="flex items-center gap-2">
            <label htmlFor="run-selector" className="text-xs text-slate-400">
              Recorded Run:
            </label>
            <select
              id="run-selector"
              value={currentRun.id}
              onChange={(e) => selectRun(e.target.value)}
              className="bg-[#0B101A] border border-slate-700 rounded-md px-2.5 py-1.5 text-xs font-mono text-slate-100"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} ({r.speedKmh} km/h · μ={r.friction.toFixed(2)})
                </option>
              ))}
            </select>
          </div>
        }
      />

      <SurfacePanel className="p-3.5 bg-[#0B101A] flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <StatusLabel status={currentRun.status} liveDot />
          <span className="text-slate-700" aria-hidden="true">
            |
          </span>
          <span className="font-mono tabular-nums text-slate-300">
            t = <strong className="text-slate-100">{sample?.timeSec.toFixed(2)}s</strong> /{' '}
            {currentRun.durationSec.toFixed(1)}s
          </span>
          <span className="text-slate-700" aria-hidden="true">
            |
          </span>
          <span className="font-mono tabular-nums text-slate-300">
            Progress: {runExperiment.completedRuns}/{runExperiment.targetRuns} runs
          </span>
          <span className="text-slate-700" aria-hidden="true">
            |
          </span>
          <span className="inline-flex items-center gap-1.5 text-amber-300">
            <WifiOff className="w-3.5 h-3.5" />
            <span>
              {isMockMode || currentRun.isDemoData
                ? 'Live CARLA Stream Offline (Demo Replay)'
                : 'Live CARLA Stream Offline (Recorded Telemetry)'}
            </span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" disabled title="Live CARLA / Simulation Hub backend is not connected">
            <Play className="w-3.5 h-3.5" />
            <span>Live Start (Offline)</span>
          </Button>
          <Button variant="secondary" size="sm" disabled title="Requires active Simulation Hub connection">
            <Square className="w-3.5 h-3.5" />
            <span>Stop</span>
          </Button>

          <span className="text-slate-700 mx-1" aria-hidden="true">
            |
          </span>

          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              if (clampedIndex >= telemetry.length - 1) setReplayIndex(0);
              setIsReplaying((v) => !v);
            }}
          >
            {isReplaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            <span>{isReplaying ? 'Pause Replay' : 'Replay Telemetry'}</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setIsReplaying(false);
              setReplayIndex(0);
            }}
            aria-label="Reset telemetry replay to t=0"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </Button>
        </div>
      </SurfacePanel>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-8 space-y-4">
          <SimulationViewportCanvas run={currentRun} scenario={scenario} sample={sample} />

          <SurfacePanel className="px-4 py-2.5 bg-[#0B101A] flex items-center gap-4 text-xs">
            <span className="font-mono text-slate-400 whitespace-nowrap">Telemetry Scrubber</span>
            <input
              type="range"
              min={0}
              max={Math.max(0, telemetry.length - 1)}
              value={clampedIndex}
              onChange={(e) => {
                setIsReplaying(false);
                setReplayIndex(Number(e.target.value));
              }}
              aria-label="Telemetry replay time scrubber"
              className="flex-1 accent-cyan-500 cursor-pointer"
            />
            <span className="font-mono tabular-nums text-cyan-300 whitespace-nowrap">{sample.timeSec.toFixed(2)} s</span>
          </SurfacePanel>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <TelemetryLineChart
              data={currentRun.telemetry}
              metricKey="speedKmh"
              title="Ego Speed Profile"
              unit="km/h"
              strokeColor="#06B6D4"
              yMax={100}
              currentTimeSec={sample.timeSec}
            />
            <TelemetryLineChart
              data={currentRun.telemetry}
              metricKey="brakePct"
              title="Brake Command Response"
              unit="%"
              strokeColor="#F59E0B"
              yMax={100}
              currentTimeSec={sample.timeSec}
            />
          </div>
        </div>

        <div className="xl:col-span-4 space-y-5">
          <SurfacePanel className="grid grid-cols-2 divide-x divide-y divide-slate-800/80 bg-[#0B101A]">
            <MetricCell
              label="Safety Score"
              value={currentRun.kpis.safetyScorePct}
              unit="%"
              tone={
                currentRun.kpis.outcome === 'FAIL'
                  ? 'danger'
                  : currentRun.kpis.outcome === 'WARNING'
                    ? 'warning'
                    : 'success'
              }
            />
            <MetricCell
              label="Time to Collision"
              value={sample.ttcSec.toFixed(2)}
              unit="s"
              tone={sample.ttcSec < 1.25 ? 'danger' : sample.ttcSec < 1.6 ? 'warning' : 'neutral'}
            />
            <MetricCell label="Ego Speed" value={sample.speedKmh.toFixed(1)} unit="km/h" tone="accent" />
            <MetricCell label="Lane Deviation" value={sample.laneDeviationM.toFixed(2)} unit="m" />
          </SurfacePanel>

          <SurfacePanel className="overflow-hidden bg-[#0B101A]">
            <button
              type="button"
              onClick={() => setTelemetryDrawerOpen((v) => !v)}
              className="w-full px-4 py-3 flex items-center justify-between text-xs font-semibold text-slate-200 bg-[#101724] hover:bg-[#141D2E] cursor-pointer"
            >
              <span className="inline-flex items-center gap-2">
                <Cpu className="w-4 h-4 text-cyan-400" />
                <span>Vehicle, Environment & VSI Sync</span>
              </span>
              {telemetryDrawerOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {telemetryDrawerOpen && (
              <div className="p-4 space-y-3.5 text-xs">
                <div>
                  <div className="text-slate-500">Driving Agent Interface</div>
                  <div className="text-slate-200 mt-0.5">{runExperiment.drivingAgentConfig.modelLabel}</div>
                  <div className="font-mono tabular-nums text-slate-400 mt-0.5">
                    Decel {sample.decelerationMs2} m/s² · Brake {sample.brakePct}% · Throttle {sample.throttlePct}%
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-800/80">
                  <div className="text-slate-500">Environment & Surface</div>
                  <div className="text-slate-200 mt-0.5">
                    {scenario?.roadType ?? 'Urban Road'} · {formatWeatherLabel(currentRun.weather)}
                  </div>
                  <div className="font-mono tabular-nums text-slate-400 mt-0.5">
                    Friction μ={currentRun.friction.toFixed(2)} · Traffic {scenario?.trafficDensity ?? 'nominal'}
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-800/80">
                  <div className="text-slate-500">Innexis VSI Fabric Server</div>
                  <div className="text-slate-200 mt-0.5">
                    {runExperiment.vsiConfig.enabled
                      ? `Lockstep Time Advancer (${runExperiment.vsiConfig.stepSizeMs} ms)`
                      : 'Direct CARLA + ROS2 Loop'}
                  </div>
                  <div className="font-mono text-slate-400 mt-0.5">vehicleStatus · videoFrame · controlCmd</div>
                </div>
              </div>
            )}
          </SurfacePanel>

          <SurfacePanel className="p-4 space-y-3 bg-[#0B101A]">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-slate-200">Simulation Event Timeline</h3>
              <Button variant="ghost" size="sm" onClick={() => openRunInFailureAnalysis(currentRun.id)}>
                Full Evaluation
              </Button>
            </div>
            <div className="space-y-2 text-xs">
              {eventTimeline.map((ev, i) => (
                <div key={i} className="p-2.5 rounded bg-[#070A10] border border-slate-800/80">
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <span
                      className={
                        ev.phase === 'FAILURE'
                          ? 'text-rose-400'
                          : ev.phase === 'ABNORMAL'
                            ? 'text-amber-400'
                            : 'text-emerald-400'
                      }
                    >
                      {ev.phase}
                    </span>
                    <span className="text-slate-400">t={ev.timestampSec.toFixed(2)}s</span>
                  </div>
                  <div className="text-slate-100 font-medium mt-0.5">{ev.title}</div>
                  <div className="text-slate-400 mt-0.5">{ev.vehicleState}</div>
                </div>
              ))}
            </div>
          </SurfacePanel>
        </div>
      </div>
    </div>
  );
};
