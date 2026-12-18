import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  FlaskConical,
  Layers,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { ExperimentLifecycleDiagram } from '../../components/ui/ExperimentLifecycleDiagram';
import {
  Button,
  DemoOriginNotice,
  EmptyState,
  MetricCell,
  SectionHeader,
  StatusLabel,
  SurfacePanel,
} from '../../components/ui/Primitives';
import { ScenarioSchematic } from '../../components/ui/ScenarioSchematic';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    isMockMode,
    experiments,
    runs,
    scenarios,
    alerts,
    loopActivity,
    setStudioFocusMode,
    startLocalUnsavedDraft,
    approveAndQueueExperiment,
  } = useTwinLab();
  const { openExperimentInStudio, openExperimentInSimulation, openRunInFailureAnalysis } =
    useTwinLabNavigation();

  const runningExp = experiments.find((e) => e.status === 'RUNNING') ?? experiments[0];
  const runningScenario = scenarios.find((s) => s.id === runningExp?.scenarioId) ?? scenarios[0];
  const pendingApprovalExps = experiments.filter((e) => e.status === 'VALIDATED');
  const failedRunsCount = runs.filter((r) => r.kpis.outcome === 'FAIL').length;

  return (
    <div className="space-y-6">
      <DemoOriginNotice
        label={isMockMode ? 'Command Center · Demonstration Dataset' : 'Command Center · Live FastAPI Workspace'}
        detail={
          isMockMode
            ? 'Coherent sample workspace tracking wet-road emergency braking (EXP-024), focused follow-up (EXP-025), and pedestrian occlusion (EXP-023). Live CARLA/ROS2/VSI simulation execution is disconnected.'
            : 'Workspace state is connected to the FastAPI backend. Live CARLA/ROS2/VSI simulator execution depends on Simulation Hub availability.'
        }
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-stretch">
        <SurfacePanel className="xl:col-span-8 p-6 flex flex-col justify-between bg-[#0B101A]">
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
              <span>Primary Digital Twin Investigation</span>
              {runningExp && <StatusLabel status={runningExp.status} liveDot />}
            </div>

            {runningExp ? (
              <>
                <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
                  <div className="md:col-span-7 space-y-2">
                    <h2 className="text-xl font-semibold text-slate-100 text-balance">
                      <span className="font-mono text-cyan-400 mr-2">{runningExp.code}</span>
                      {runningExp.title}
                    </h2>
                    <p className="text-sm text-slate-300 leading-relaxed">{runningExp.objective}</p>
                    <div className="pt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs font-mono tabular-nums text-slate-400">
                      <span>
                        {runningExp.completedRuns}/{runningExp.targetRuns} runs
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>
                        {runningExp.parameters.speedKmh.min}–{runningExp.parameters.speedKmh.max} km/h
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>
                        μ {runningExp.parameters.friction.min.toFixed(2)}–{runningExp.parameters.friction.max.toFixed(2)}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>{runningExp.simulationConfig.adapters.join(' + ')}</span>
                    </div>
                  </div>

                  <div className="md:col-span-5">
                    {runningScenario && <ScenarioSchematic scenario={runningScenario} compact />}
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-800/80">
                  <div className="text-[11px] font-medium text-slate-400 mb-2">
                    Experiment Execution Lifecycle
                  </div>
                  <ExperimentLifecycleDiagram currentStatus={runningExp.status} compact />
                </div>
              </>
            ) : (
              <div className="py-6 space-y-3">
                <div className="text-base font-semibold text-slate-100">No experiments tracked yet</div>
                <p className="text-xs text-slate-400 leading-relaxed max-w-xl">
                  Start your first Digital Twin experiment draft in Experiment Studio or use Engineering AI to formulate an investigation plan.
                </p>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    startLocalUnsavedDraft();
                    navigate('/experiments?mode=demo');
                  }}
                >
                  <FlaskConical className="w-3.5 h-3.5" />
                  <span>Create First Experiment Draft</span>
                </Button>
              </div>
            )}
          </div>

          <div className="mt-5 pt-4 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              {runningExp && (
                <Button variant="primary" size="sm" onClick={() => openExperimentInSimulation(runningExp.id)}>
                  <Activity className="w-3.5 h-3.5" />
                  <span>Open Simulation Workspace</span>
                </Button>
              )}
              <Button variant="secondary" size="sm" onClick={() => navigate('/safety-boundaries')}>
                <ShieldAlert className="w-3.5 h-3.5" />
                <span>Safety Boundary Map</span>
              </Button>
              <Button variant="ghost" size="sm" onClick={() => navigate('/assistant')}>
                <Bot className="w-3.5 h-3.5" />
                <span>Engineering AI</span>
              </Button>
            </div>
            {runningExp && (
              <span className="text-xs font-mono tabular-nums text-cyan-300">
                {Math.round((runningExp.completedRuns / Math.max(1, runningExp.targetRuns)) * 100)}% complete
              </span>
            )}
          </div>
        </SurfacePanel>

        <SurfacePanel className="xl:col-span-4 p-6 flex flex-col justify-between bg-[#0B101A]">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-100">Attention & Approval Gate</h3>
              <span className="text-xs font-mono text-amber-400">{pendingApprovalExps.length} pending</span>
            </div>

            {pendingApprovalExps.length > 0 ? (
              pendingApprovalExps.map((exp) => (
                <div key={exp.id} className="p-4 rounded-md bg-[#121926] border border-amber-700/50 space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-semibold text-amber-300">{exp.code}</span>
                    <span className="font-mono text-slate-400">{exp.targetRuns} runs</span>
                  </div>
                  <div className="text-sm font-medium text-slate-100">{exp.title}</div>
                  <p className="text-xs text-slate-400 leading-relaxed">{exp.objective}</p>
                  <div className="pt-1 flex items-center gap-2">
                    <Button variant="primary" size="sm" onClick={() => openExperimentInStudio(exp.id)}>
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>Review Plan</span>
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => void approveAndQueueExperiment(exp.id)}>
                      <span>Approve Gate</span>
                    </Button>
                  </div>
                </div>
              ))
            ) : (
              <div className="p-4 rounded-md bg-[#080C14] border border-slate-800 text-xs text-slate-400">
                All validated plans have been reviewed. Formulate a new experiment in Studio or AI Assistant.
              </div>
            )}

            <div className="pt-2 space-y-2">
              {alerts.slice(1).map((alert) => (
                <button
                  key={alert.id}
                  type="button"
                  onClick={() => navigate(alert.targetPath)}
                  className="w-full text-left p-3 rounded-md bg-[#0F1522] hover:bg-[#151E30] border border-slate-800/90 transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-2 text-xs font-medium">
                    {alert.severity === 'critical' ? (
                      <AlertTriangle className="w-3.5 h-3.5 text-rose-400 shrink-0" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                    )}
                    <span className={alert.severity === 'critical' ? 'text-rose-300' : 'text-cyan-300'}>
                      {alert.title}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">{alert.detail}</p>
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-slate-800/80 flex items-center justify-between text-xs">
            <button
              type="button"
              onClick={() => navigate('/scenarios')}
              className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 cursor-pointer"
            >
              <Layers className="w-3.5 h-3.5" />
              <span>{scenarios.length} Scenarios</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setStudioFocusMode(true);
                navigate('/experiments?mode=demo');
              }}
              className="text-slate-300 hover:text-white inline-flex items-center gap-1 cursor-pointer"
            >
              <span>Launch Studio</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </SurfacePanel>
      </div>

      <SurfacePanel className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-slate-800/80 bg-[#0B101A]">
        <MetricCell
          label="Tracked Experiments"
          value={experiments.length}
          note={`${pendingApprovalExps.length} awaiting gate sign-off`}
        />
        <MetricCell
          label="Recorded Simulation Runs"
          value={runs.length}
          note="Telemetry & reproducibility hashes"
          tone="accent"
        />
        <MetricCell
          label="Detected Failure Runs"
          value={failedRunsCount}
          note="Linked to causal failure traces"
          tone={failedRunsCount > 0 ? 'danger' : 'success'}
        />
        <MetricCell
          label="Scenario Coverage"
          value={scenarios.length}
          note="Braking, pedestrian, fog, low-μ"
        />
      </SurfacePanel>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <SurfacePanel className="xl:col-span-4 p-6 space-y-4 bg-[#0B101A]">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Closed Engineering Loop Activity</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Goal → Experiment → Simulation → Evaluation → Insight → Next Experiment
            </p>
          </div>

          {loopActivity.length === 0 ? (
            <div className="p-4 rounded-md bg-[#080C14] border border-slate-800 text-xs text-slate-400">
              No closed engineering loop events recorded yet.
            </div>
          ) : (
            <ol className="space-y-4 pt-1">
              {loopActivity.map((ev) => (
                <li key={ev.id} className="relative pl-5 border-l border-slate-800">
                  <span className="absolute -left-[4.5px] top-1.5 w-2 h-2 rounded-full bg-cyan-500" aria-hidden="true" />
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-cyan-300">{ev.stage}</span>
                    <span className="font-mono text-slate-500">{ev.time}</span>
                  </div>
                  <p className="text-xs text-slate-300 mt-1 leading-relaxed">{ev.detail}</p>
                  <button
                    type="button"
                    onClick={() => {
                      if (ev.experimentId) openExperimentInStudio(ev.experimentId);
                      else if (ev.runId) openRunInFailureAnalysis(ev.runId);
                      else navigate(ev.targetPath);
                    }}
                    className="mt-1.5 text-[11px] text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 cursor-pointer"
                  >
                    <span>{ev.actionLabel}</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                </li>
              ))}
            </ol>
          )}
        </SurfacePanel>

        <SurfacePanel className="xl:col-span-8 p-6 bg-[#0B101A]">
          <SectionHeader
            title="Active & Recent Experiments"
            description="Select any experiment to inspect parameters, pass validation, or launch telemetry review."
            action={
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setStudioFocusMode(false);
                  navigate('/experiments');
                }}
              >
                <span>All Experiments</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            }
          />

          {experiments.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No experiments recorded"
                description="Create an experiment draft in Studio or connect to a populated FastAPI workspace."
                actionLabel="New Experiment Draft"
                onAction={() => {
                  startLocalUnsavedDraft();
                  navigate('/experiments?mode=demo');
                }}
              />
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-800/70">
              {experiments.map((exp) => {
                const scen = scenarios.find((s) => s.id === exp.scenarioId) ?? scenarios[0];
                return (
                  <div
                    key={exp.id}
                    className="py-3.5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-[#101724] px-2 -mx-2 rounded transition-colors"
                  >
                    <div className="flex items-center gap-4 min-w-0">
                      <div className="w-28 shrink-0 hidden sm:block">
                        {scen && <ScenarioSchematic scenario={scen} compact />}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 text-xs">
                          <span className="font-mono font-semibold text-cyan-400">{exp.code}</span>
                          <span className="text-slate-600" aria-hidden="true">
                            ·
                          </span>
                          <StatusLabel status={exp.status} liveDot />
                        </div>
                        <div className="text-sm font-medium text-slate-100 mt-0.5 truncate">{exp.title}</div>
                        <div className="text-xs text-slate-400 mt-0.5 line-clamp-1">{exp.objective}</div>
                      </div>
                    </div>

                    <div className="flex items-center justify-between md:justify-end gap-4 shrink-0">
                      <div className="text-right font-mono text-xs tabular-nums">
                        <div className="text-slate-200">
                          {exp.completedRuns}/{exp.targetRuns} runs
                        </div>
                        <div className="text-slate-500">
                          {exp.parameters.speedKmh.min}–{exp.parameters.speedKmh.max} km/h
                        </div>
                      </div>
                      <Button variant="secondary" size="sm" onClick={() => openExperimentInStudio(exp.id)}>
                        <FlaskConical className="w-3.5 h-3.5" />
                        <span>Studio</span>
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </SurfacePanel>
      </div>
    </div>
  );
};
