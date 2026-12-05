import type { Experiment, FailureTimelineEvent, SimulationRun } from './types';

export function formatWeatherLabel(weather: string): string {
  return weather.replace(/_/g, ' ');
}

export function formatTimestampNow(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

export function getNextExperimentCode(experiments: Experiment[]): { code: string; numericSuffix: number } {
  const maxNum = experiments.reduce((max, exp) => {
    const match = /^EXP-(\d+)$/i.exec(exp.code.trim());
    if (!match) return max;
    const val = Number.parseInt(match[1], 10);
    return Number.isFinite(val) && val > max ? val : max;
  }, 0);

  const next = maxNum + 1;
  return {
    code: `EXP-${String(next).padStart(3, '0')}`,
    numericSuffix: next,
  };
}

export function clampNumber(value: number, min: number, max: number, fallback: number): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.max(min, Math.min(max, value));
}

export function getRunEventTimeline(run: SimulationRun, sampleBrakePct: number): FailureTimelineEvent[] {
  if (run.failureTimeline && run.failureTimeline.length > 0) {
    return run.failureTimeline;
  }

  return [
    {
      timestampSec: 0.0,
      phase: 'NORMAL',
      title: 'Run Initialized',
      vehicleState: `Approach ${run.speedKmh} km/h`,
      environmentState: `μ=${run.friction.toFixed(2)}`,
      controlCmd: 'Nominal cruise',
    },
    {
      timestampSec: 0.75,
      phase: 'NORMAL',
      title: 'Emergency Braking Triggered',
      vehicleState: 'Deceleration ramp active',
      environmentState: 'Lead obstacle detected',
      controlCmd: `brake ${sampleBrakePct}%`,
    },
  ];
}
