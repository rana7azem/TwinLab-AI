import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Play,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { useTwinLab } from '../../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../../hooks/useTwinLabNavigation';
import { clampNumber } from '../../../lib/format';
import type {
  DrivingAgentMethodology,
  Experiment,
  TrafficDensity,
  WeatherCondition,
} from '../../../lib/types';
import { evaluateValidationChecks } from '../../../lib/validation';
import { ExperimentLifecycleDiagram } from '../../../components/ui/ExperimentLifecycleDiagram';
import {
  Button,
  DemoOriginNotice,
  EmptyState,
  SectionHeader,
  StatusLabel,
  SurfacePanel,
  TooltipHint,
} from '../../../components/ui/Primitives';
import { ScenarioSchematic } from '../../../components/ui/ScenarioSchematic';

const STEPS = [
  { id: 1, title: 'Objective' },
  { id: 2, title: 'Scenario' },
  { id: 3, title: 'Parameters' },
  { id: 4, title: 'Spec Review' },
  { id: 5, title: 'Validate' },
  { id: 6, title: 'Approval Gate' },
  { id: 7, title: 'Queue & Launch' },
];

const SAVE_DEBOUNCE_MS = 700;

function getInitialStepForExperiment(exp: Experiment | null): number {
  if (!exp) return 1;
  if (exp.status === 'VALIDATED') return 6;
  if (exp.status === 'QUEUED' || exp.status === 'RUNNING') return 7;
  return 1;
}

export const ExperimentStudioView: React.FC = () => {
  const {
    isMockMode,
    activeExperiment,
    scenarios,
    updateLocalDraftExperiment,
    createOrUpdateExperiment,
    startLocalUnsavedDraft,
    validateExperiment,
    approveAndQueueExperiment,
  } = useTwinLab();
  const { openExperimentInSimulation } = useTwinLabNavigation();

  const [step, setStep] = useState<number>(() => getInitialStepForExperiment(activeExperiment));
  const [draft, setDraft] = useState<Experiment | null>(activeExperiment);
  const [showAdvancedConfig, setShowAdvancedConfig] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  const lastSyncedIdRef = useRef<string | null>(activeExperiment?.id ?? null);
  const debounceTimerRef = useRef<number | null>(null);
  const draftRef = useRef<Experiment | null>(draft);
  draftRef.current = draft;

  const clearPendingSave = useCallback(() => {
    if (debounceTimerRef.current !== null) {
      window.clearTimeout(debounceTimerRef.current);
      debounceTimerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      clearPendingSave();
    };
  }, [clearPendingSave]);

  useEffect(() => {
    if (!activeExperiment) {
      clearPendingSave();
      lastSyncedIdRef.current = null;
      setDraft(null);
      return;
    }

    const currentDraft = draftRef.current;
    const isFirstServerPersistForSameDraft =
      currentDraft !== null &&
      currentDraft.isPersisted === false &&
      activeExperiment.isPersisted === true &&
      currentDraft.code === activeExperiment.code;

    if (isFirstServerPersistForSameDraft) {
      lastSyncedIdRef.current = activeExperiment.id;
      setDraft((prev) =>
        prev
          ? {
              ...prev,
              id: activeExperiment.id,
              status: activeExperiment.status,
              validationChecks: activeExperiment.validationChecks,
              approvedBy: activeExperiment.approvedBy,
              approvedAt: activeExperiment.approvedAt,
              updatedAt: activeExperiment.updatedAt,
              isPersisted: true,
            }
          : activeExperiment
      );
      return;
    }

    if (activeExperiment.id !== lastSyncedIdRef.current) {
      clearPendingSave();
      lastSyncedIdRef.current = activeExperiment.id;
      setDraft(activeExperiment);
      setStep(getInitialStepForExperiment(activeExperiment));
      return;
    }

    setDraft((prev) =>
      prev
        ? {
            ...prev,
            status: activeExperiment.status,
            validationChecks: activeExperiment.validationChecks,
            approvedBy: activeExperiment.approvedBy,
            approvedAt: activeExperiment.approvedAt,
            updatedAt: activeExperiment.updatedAt,
            isPersisted: activeExperiment.isPersisted,
          }
        : activeExperiment
    );
  }, [activeExperiment, clearPendingSave]);

  const persistDraft = useCallback(
    (next: Experiment) => {
      const checked: Experiment = {
        ...next,
        validationChecks: evaluateValidationChecks(next),
      };
      setDraft(checked);
      updateLocalDraftExperiment(checked);

      clearPendingSave();
      debounceTimerRef.current = window.setTimeout(() => {
        debounceTimerRef.current = null;
        void createOrUpdateExperiment(checked, { silentSuccess: true });
      }, SAVE_DEBOUNCE_MS);
    },
    [clearPendingSave, createOrUpdateExperiment, updateLocalDraftExperiment]
  );

  const handleExplicitSave = async () => {
    const current = draftRef.current;
    if (!current) return;
    clearPendingSave();
    setIsSaving(true);
    try {
      await createOrUpdateExperiment(current);
    } finally {
      setIsSaving(false);
    }
  };

  if (!draft) {
    return (
      <EmptyState
        title="No experiment selected in Studio"
        description="Start a new experiment draft to configure objectives, scenarios, parameter sweeps, and approval gates."
        actionLabel="Create First Experiment Draft"
        onAction={() => startLocalUnsavedDraft()}
      />
    );
  }

  const studioScenario = scenarios.find((s) => s.id === draft.scenarioId) ?? scenarios[0];
  const allChecksPassed = draft.validationChecks.every((c) => c.passed);

  const toggleAdapter = (adapter: 'CARLA' | 'ROS2' | 'VSI' | 'Autoware*' | 'Amesim*') => {
    const exists = draft.simulationConfig.adapters.includes(adapter);
    const adapters = exists
      ? draft.simulationConfig.adapters.filter((a) => a !== adapter)
      : [...draft.simulationConfig.adapters, adapter];
    persistDraft({
      ...draft,
      simulationConfig: { ...draft.simulationConfig, adapters },
      vsiConfig: {
        ...draft.vsiConfig,
        enabled: adapters.includes('VSI'),
      },
    });
  };

  const envX = (spd: number) => 36 + ((Math.min(110, Math.max(20, spd)) - 20) / 90) * 260;
  const envY = (fric: number) => 122 - ((Math.min(0.85, Math.max(0.15, fric)) - 0.15) / 0.7) * 98;

  return (
    <>
      <SectionHeader
        title={`Experiment Studio · ${draft.code}`}
        description="Split-screen experimentation workbench: configure parameters on the left while observing the live Experiment Blueprint, parameter envelope, and lifecycle state on the right."
        action={<StatusLabel status={draft.status} liveDot />}
      />

      <SurfacePanel className="p-2.5 overflow-x-auto bg-[#0B101A]">
        <ol className="flex items-center justify-between gap-1.5 min-w-[680px]">
          {STEPS.map((s) => {
            const isCurrent = step === s.id;
            const isDone = step > s.id || (s.id === 5 && allChecksPassed && draft.status !== 'DRAFT');
            return (
              <li key={s.id} className="flex-1">
                <button
                  type="button"
                  onClick={() => setStep(s.id)}
                  className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer ${
                    isCurrent
                      ? 'bg-[#142033] text-cyan-300 border border-cyan-700/60'
                      : isDone
                        ? 'text-emerald-400 hover:bg-[#111927]'
                        : 'text-slate-400 hover:bg-[#111927] hover:text-slate-200'
                  }`}
                >
                  <span className="font-mono text-[11px] opacity-80">0{s.id}</span>
                  <span className="truncate">{s.title}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </SurfacePanel>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <SurfacePanel className="xl:col-span-7 p-6 bg-[#0B101A]">
          {step === 1 && (
            <div className="space-y-5">
              <div>
                <h3 className="text-base font-semibold text-slate-100">01. Define the Engineering Objective</h3>
                <p className="text-xs text-slate-400 mt-1">
                  Formulate the testable engineering question and planned run budget.
                </p>
              </div>

              <div className="space-y-4">
                <div>
                  <label htmlFor="studio-title" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Experiment Title
                  </label>
                  <input
                    id="studio-title"
                    type="text"
                    value={draft.title}
                    onChange={(e) => persistDraft({ ...draft, title: e.target.value })}
                    className="w-full bg-[#070A10] border border-slate-700 rounded-md px-3.5 py-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                  />
                </div>

                <div>
                  <label htmlFor="studio-objective" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Engineering Question / Objective
                  </label>
                  <textarea
                    id="studio-objective"
                    rows={3}
                    value={draft.objective}
                    onChange={(e) => persistDraft({ ...draft, objective: e.target.value })}
                    className="w-full bg-[#070A10] border border-slate-700 rounded-md px-3.5 py-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                  />
                </div>

                <div>
                  <label htmlFor="studio-runs" className="block text-xs font-medium text-slate-300 mb-1.5">
                    Planned Simulation Runs
                  </label>
                  <input
                    id="studio-runs"
                    type="number"
                    min={1}
                    max={200}
                    value={draft.targetRuns}
                    onChange={(e) =>
                      persistDraft({
                        ...draft,
                        targetRuns: clampNumber(Number(e.target.value), 1, 200, draft.targetRuns),
                      })
                    }
                    className="w-40 bg-[#070A10] border border-slate-700 rounded-md px-3.5 py-2 text-sm font-mono tabular-nums text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                  />
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <div>
                <h3 className="text-base font-semibold text-slate-100">02. Bind Simulation Scenario</h3>
                <p className="text-xs text-slate-400 mt-1">
                  Select a CARLA road, traffic, and sensor scenario. The schematic blueprint updates immediately.
                </p>
              </div>

              {scenarios.length === 0 ? (
                <EmptyState
                  title="No scenarios available in library"
                  description="You can still configure speed, friction, weather, and simulator targets in Step 3 without a pre-built scenario."
                />
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {scenarios.map((scen) => {
                    const selected = draft.scenarioId === scen.id;
                    return (
                      <button
                        key={scen.id}
                        type="button"
                        onClick={() =>
                          persistDraft({
                            ...draft,
                            scenarioId: scen.id,
                            parameters: {
                              ...draft.parameters,
                              weather: scen.weather,
                              trafficDensity: scen.trafficDensity,
                              pedestrianCrossing: scen.pedestrianPresence,
                            },
                            simulationConfig: {
                              ...draft.simulationConfig,
                              carlaMap: scen.mapName.replace('CARLA ', ''),
                            },
                          })
                        }
                        className={`text-left p-3.5 rounded-md border transition-colors cursor-pointer space-y-2 ${
                          selected
                            ? 'bg-[#121F33] border-cyan-500/70'
                            : 'bg-[#070A10] border-slate-800 hover:border-slate-700'
                        }`}
                      >
                        <ScenarioSchematic scenario={scen} compact />
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-mono text-cyan-400 font-semibold">{scen.code}</span>
                          <span className="text-slate-400 font-mono">{scen.mapName}</span>
                        </div>
                        <div className="text-xs font-medium text-slate-100 line-clamp-1">{scen.title}</div>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <div>
                <h3 className="text-base font-semibold text-slate-100">
                  03. Configure Parameter Sweep & Autonomy Stack
                </h3>
                <p className="text-xs text-slate-400 mt-1">
                  Adjust speed and friction sweep boundaries; watch the operating envelope update live on the right.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-3 p-4 rounded-md bg-[#070A10] border border-slate-800">
                  <div className="text-xs font-semibold text-slate-200">Approach Speed Range (km/h)</div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="speed-min" className="block text-[11px] text-slate-400 mb-1">
                        Min Speed
                      </label>
                      <input
                        id="speed-min"
                        type="number"
                        value={draft.parameters.speedKmh.min}
                        onChange={(e) =>
                          persistDraft({
                            ...draft,
                            parameters: {
                              ...draft.parameters,
                              speedKmh: {
                                ...draft.parameters.speedKmh,
                                min: clampNumber(Number(e.target.value), 0, 200, draft.parameters.speedKmh.min),
                              },
                            },
                          })
                        }
                        className="w-full bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-sm font-mono tabular-nums text-slate-100"
                      />
                    </div>
                    <div>
                      <label htmlFor="speed-max" className="block text-[11px] text-slate-400 mb-1">
                        Max Speed
                      </label>
                      <input
                        id="speed-max"
                        type="number"
                        value={draft.parameters.speedKmh.max}
                        onChange={(e) =>
                          persistDraft({
                            ...draft,
                            parameters: {
                              ...draft.parameters,
                              speedKmh: {
                                ...draft.parameters.speedKmh,
                                max: clampNumber(Number(e.target.value), 0, 200, draft.parameters.speedKmh.max),
                              },
                            },
                          })
                        }
                        className="w-full bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-sm font-mono tabular-nums text-slate-100"
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-3 p-4 rounded-md bg-[#070A10] border border-slate-800">
                  <div className="text-xs font-semibold text-slate-200">
                    Tire-Road Friction (μ)
                    <TooltipHint text="Dry asphalt is 0.70–0.85 μ; wet asphalt 0.25–0.55 μ; standing water below 0.25 μ." />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="fric-min" className="block text-[11px] text-slate-400 mb-1">
                        Min μ
                      </label>
                      <input
                        id="fric-min"
                        type="number"
                        step="0.02"
                        value={draft.parameters.friction.min}
                        onChange={(e) =>
                          persistDraft({
                            ...draft,
                            parameters: {
                              ...draft.parameters,
                              friction: {
                                ...draft.parameters.friction,
                                min: clampNumber(Number(e.target.value), 0.05, 1.2, draft.parameters.friction.min),
                              },
                            },
                          })
                        }
                        className="w-full bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-sm font-mono tabular-nums text-slate-100"
                      />
                    </div>
                    <div>
                      <label htmlFor="fric-max" className="block text-[11px] text-slate-400 mb-1">
                        Max μ
                      </label>
                      <input
                        id="fric-max"
                        type="number"
                        step="0.02"
                        value={draft.parameters.friction.max}
                        onChange={(e) =>
                          persistDraft({
                            ...draft,
                            parameters: {
                              ...draft.parameters,
                              friction: {
                                ...draft.parameters.friction,
                                max: clampNumber(Number(e.target.value), 0.05, 1.2, draft.parameters.friction.max),
                              },
                            },
                          })
                        }
                        className="w-full bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-sm font-mono tabular-nums text-slate-100"
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-2.5 p-4 rounded-md bg-[#070A10] border border-slate-800">
                  <label htmlFor="studio-weather" className="block text-xs font-semibold text-slate-200">
                    Weather & Traffic
                  </label>
                  <div className="grid grid-cols-2 gap-2.5">
                    <select
                      id="studio-weather"
                      value={draft.parameters.weather}
                      onChange={(e) =>
                        persistDraft({
                          ...draft,
                          parameters: { ...draft.parameters, weather: e.target.value as WeatherCondition },
                        })
                      }
                      className="bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-xs text-slate-100"
                    >
                      <option value="clear">Clear</option>
                      <option value="wet_rain">Wet Rain</option>
                      <option value="heavy_rain">Heavy Rain</option>
                      <option value="fog">Morning Fog</option>
                      <option value="night_wet">Night Wet</option>
                    </select>
                    <select
                      aria-label="Traffic Density"
                      value={draft.parameters.trafficDensity}
                      onChange={(e) =>
                        persistDraft({
                          ...draft,
                          parameters: { ...draft.parameters, trafficDensity: e.target.value as TrafficDensity },
                        })
                      }
                      className="bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-xs text-slate-100"
                    >
                      <option value="none">No Traffic</option>
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                    </select>
                  </div>
                </div>

                <div className="space-y-2.5 p-4 rounded-md bg-[#070A10] border border-slate-800">
                  <label htmlFor="studio-agent" className="block text-xs font-semibold text-slate-200">
                    Replaceable Driving Agent
                    <TooltipHint text="Swap driving policies under identical scenarios and evaluation metrics." />
                  </label>
                  <select
                    id="studio-agent"
                    value={draft.drivingAgentConfig.methodology}
                    onChange={(e) => {
                      const meth = e.target.value as DrivingAgentMethodology;
                      const labelMap: Record<DrivingAgentMethodology, string> = {
                        baseline_rule: 'Baseline Rule-Based TTC Controller',
                        vision_action: 'VA-BrakingPolicy (Feasibility Candidate)',
                        vla_candidate: 'VLA-ReasoningDriver (Feasibility Study)',
                      };
                      persistDraft({
                        ...draft,
                        drivingAgentConfig: {
                          ...draft.drivingAgentConfig,
                          methodology: meth,
                          modelLabel: labelMap[meth],
                        },
                      });
                    }}
                    className="w-full bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-xs text-slate-100"
                  >
                    <option value="baseline_rule">Baseline AI Driver (Rule-Based TTC)</option>
                    <option value="vision_action">VA-Based Driver (Vision-Action)</option>
                    <option value="vla_candidate">VLA-Based Driver (Candidate)</option>
                  </select>
                </div>
              </div>

              <div className="border-t border-slate-800/80 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAdvancedConfig((v) => !v)}
                  className="inline-flex items-center gap-2 text-xs font-medium text-cyan-400 hover:text-cyan-300 cursor-pointer"
                >
                  {showAdvancedConfig ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  <span>Advanced Co-Simulation Targets & VSI Step</span>
                </button>

                {showAdvancedConfig && (
                  <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 rounded-md bg-[#070A10] border border-slate-800">
                    <div>
                      <div className="text-xs font-medium text-slate-300 mb-2">Co-Simulation Targets</div>
                      <div className="flex flex-wrap gap-1.5">
                        {(['CARLA', 'ROS2', 'VSI', 'Autoware*', 'Amesim*'] as const).map((ad) => {
                          const active = draft.simulationConfig.adapters.includes(ad);
                          return (
                            <button
                              key={ad}
                              type="button"
                              onClick={() => toggleAdapter(ad)}
                              className={`px-2.5 py-1 rounded text-xs font-medium border cursor-pointer ${
                                active
                                  ? 'bg-[#142033] border-cyan-500/70 text-cyan-200'
                                  : 'bg-[#111927] border-slate-700 text-slate-400'
                              }`}
                            >
                              {ad}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                    <div>
                      <label htmlFor="vsi-step" className="block text-xs font-medium text-slate-300 mb-1.5">
                        VSI Fabric Sync Step (ms)
                      </label>
                      <input
                        id="vsi-step"
                        type="number"
                        min={5}
                        max={100}
                        value={draft.vsiConfig.stepSizeMs}
                        onChange={(e) =>
                          persistDraft({
                            ...draft,
                            vsiConfig: {
                              ...draft.vsiConfig,
                              stepSizeMs: clampNumber(Number(e.target.value), 5, 100, draft.vsiConfig.stepSizeMs),
                            },
                          })
                        }
                        className="w-28 bg-[#121926] border border-slate-700 rounded px-2.5 py-1.5 text-xs font-mono tabular-nums text-slate-100"
                      />
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-semibold text-slate-100">04. Structured Specification Review</h3>
                <span className="text-xs font-mono text-cyan-300">
                  {draft.aiGeneratedDraft ? 'AI-Formulated Draft' : 'Engineer Configured'}
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Verify all fields in the Experiment Blueprint panel before running configuration validation.
              </p>
              <div className="p-4 rounded-md bg-[#070A10] border border-slate-800 space-y-2 text-xs">
                <div className="text-slate-400">Objective</div>
                <div className="text-slate-100 text-sm leading-relaxed">{draft.objective}</div>
                {studioScenario && (
                  <div className="pt-2 text-slate-400">
                    Bound Scenario:{' '}
                    <span className="text-slate-200">
                      {studioScenario.code} · {studioScenario.title}
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {step === 5 && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold text-slate-100">
                    05. Parameter & Environment Validation
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Verifies parameter bounds, physical feasibility, and target simulator readiness.
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    clearPendingSave();
                    void validateExperiment(draft.id, draft);
                  }}
                >
                  Run Validation
                </Button>
              </div>

              <div className="divide-y divide-slate-800 border border-slate-800 rounded-md bg-[#070A10]">
                {draft.validationChecks.map((chk) => (
                  <div key={chk.id} className="p-3.5 flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5">
                      {chk.passed ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                      ) : (
                        <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                      )}
                      <div>
                        <div className="text-xs font-medium text-slate-100">
                          {chk.label} <span className="font-mono text-slate-500">({chk.layer})</span>
                        </div>
                        <div className="text-xs text-slate-400 mt-0.5">{chk.detail}</div>
                      </div>
                    </div>
                    <span className={`text-xs font-mono ${chk.passed ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {chk.passed ? 'PASS' : 'FAIL'}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {step === 6 && (
            <div className="space-y-4">
              <h3 className="text-base font-semibold text-slate-100">06. Engineer Review & Approval Gate</h3>
              <p className="text-xs text-slate-400">
                No experiment enters the execution queue automatically. Explicit engineer sign-off is required.
              </p>

              {!allChecksPassed ? (
                <div className="p-4 rounded-md bg-rose-950/30 border border-rose-800/60 flex items-start gap-3 text-xs text-rose-200">
                  <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">Approval Gate Locked</div>
                    <p className="mt-1 opacity-90">
                      Resolve the failed validation checks in Step 3 or Step 5 before signing off.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-md bg-[#070A10] border border-amber-800/50 space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400">Gate Readiness</span>
                    <StatusLabel status={draft.status} />
                  </div>
                  <p className="text-sm text-slate-200">
                    Authorize <strong className="font-mono text-cyan-300">{draft.code}</strong> ({draft.targetRuns}{' '}
                    runs on {studioScenario?.mapName ?? draft.simulationConfig.carlaMap}) for simulation queueing.
                  </p>
                  <Button
                    variant="success"
                    size="md"
                    onClick={async () => {
                      clearPendingSave();
                      const approved = await approveAndQueueExperiment(draft.id, draft);
                      if (approved) setStep(7);
                    }}
                  >
                    <ShieldCheck className="w-4 h-4" />
                    <span>Approve & Queue Experiment</span>
                  </Button>
                </div>
              )}
            </div>
          )}

          {step === 7 && (
            <div className="space-y-4">
              <h3 className="text-base font-semibold text-slate-100">07. Queue & Launch Simulation</h3>
              <DemoOriginNotice
                label={isMockMode ? 'Simulation Runner Offline (Mock Mode)' : 'Simulation Runner Offline'}
                detail={
                  isMockMode
                    ? 'Experiment approved in Mock Demo Workspace. Live CARLA execution requires connecting the Simulation Hub backend.'
                    : 'Experiment approved and queued on backend. Live CARLA execution starts when a Simulation Hub worker connects.'
                }
              />
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="primary" size="md" onClick={() => openExperimentInSimulation(draft.id)}>
                  <Activity className="w-4 h-4" />
                  <span>Open Simulation Workspace</span>
                </Button>
                <Button variant="secondary" size="md" disabled title="Live CARLA simulator runner offline">
                  <Play className="w-4 h-4" />
                  <span>Execute in CARLA (Offline)</span>
                </Button>
              </div>
            </div>
          )}

          <div className="mt-8 pt-4 border-t border-slate-800/80 flex items-center justify-between">
            <Button
              variant="ghost"
              size="sm"
              disabled={step === 1}
              onClick={() => setStep((s) => Math.max(1, s - 1))}
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Previous</span>
            </Button>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={isSaving}
                onClick={() => void handleExplicitSave()}
              >
                {isSaving ? 'Saving...' : 'Save Draft'}
              </Button>
              {step < 7 && (
                <Button variant="primary" size="sm" onClick={() => setStep((s) => Math.min(7, s + 1))}>
                  <span>Next</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Button>
              )}
            </div>
          </div>
        </SurfacePanel>

        <div className="xl:col-span-5 space-y-5 xl:sticky xl:top-20">
          <SurfacePanel className="p-5 space-y-4 bg-[#0B101A]">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-semibold text-slate-200">Live Experiment Blueprint</h4>
              <span className="font-mono text-xs text-cyan-400">{draft.code}</span>
            </div>

            {studioScenario && <ScenarioSchematic scenario={studioScenario} compact />}

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>Configured Operating Envelope</span>
                <span className="font-mono tabular-nums text-cyan-300">
                  {draft.parameters.speedKmh.min}–{draft.parameters.speedKmh.max} km/h · μ{' '}
                  {draft.parameters.friction.min.toFixed(2)}–{draft.parameters.friction.max.toFixed(2)}
                </span>
              </div>
              <svg
                viewBox="0 0 320 144"
                className="w-full h-auto bg-[#06090F] border border-slate-800/80 rounded select-none"
                role="img"
                aria-label="Speed versus friction parameter operating envelope"
              >
                {[0.2, 0.4, 0.6, 0.8].map((f) => (
                  <g key={f}>
                    <line x1="36" x2="296" y1={envY(f)} y2={envY(f)} stroke="#1E293B" strokeWidth="1" />
                    <text x="30" y={envY(f) + 3} textAnchor="end" className="fill-slate-500 text-[9px] font-mono">
                      {f.toFixed(1)}
                    </text>
                  </g>
                ))}
                {[30, 50, 70, 90, 110].map((s) => (
                  <g key={s}>
                    <line x1={envX(s)} x2={envX(s)} y1="24" y2="122" stroke="#1E293B" strokeWidth="1" />
                    <text x={envX(s)} y="136" textAnchor="middle" className="fill-slate-500 text-[9px] font-mono">
                      {s}
                    </text>
                  </g>
                ))}
                <rect
                  x={Math.min(envX(draft.parameters.speedKmh.min), envX(draft.parameters.speedKmh.max))}
                  y={Math.min(envY(draft.parameters.friction.max), envY(draft.parameters.friction.min))}
                  width={Math.max(
                    6,
                    Math.abs(envX(draft.parameters.speedKmh.max) - envX(draft.parameters.speedKmh.min))
                  )}
                  height={Math.max(
                    6,
                    Math.abs(envY(draft.parameters.friction.min) - envY(draft.parameters.friction.max))
                  )}
                  fill="#06B6D4"
                  fillOpacity="0.18"
                  stroke="#22D3EE"
                  strokeWidth="1.5"
                />
                <text x="166" y="14" textAnchor="middle" className="fill-slate-400 text-[9px] font-mono">
                  Speed (km/h) × Tire Friction (μ)
                </text>
              </svg>
            </div>

            <div className="pt-2 border-t border-slate-800/80 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-400">Driving Agent</span>
                <span className="text-slate-200 font-medium">{draft.drivingAgentConfig.methodology}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Targets</span>
                <span className="font-mono text-cyan-300">{draft.simulationConfig.adapters.join(' + ')}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Run Budget</span>
                <span className="font-mono tabular-nums text-slate-200">{draft.targetRuns} runs</span>
              </div>
            </div>

            <div className="pt-2 border-t border-slate-800/80">
              <ExperimentLifecycleDiagram currentStatus={draft.status} compact />
            </div>
          </SurfacePanel>
        </div>
      </div>
    </>
  );
};
