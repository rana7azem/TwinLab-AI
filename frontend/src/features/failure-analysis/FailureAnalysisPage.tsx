import React from 'react';
import { Activity, AlertTriangle, Bot, CheckCircle2, FlaskConical, ShieldCheck } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { BrakingPhysicsDiagram } from '../../components/ui/BrakingPhysicsDiagram';
import { Button, EmptyState, MetricCell, SectionHeader, StatusLabel, SurfacePanel } from '../../components/ui/Primitives';
import { TelemetryLineChart } from '../../components/ui/TelemetryLineChart';

export const FailureAnalysisPage: React.FC = () => {
  const { experiments, runs, activeRun, selectRun, createDraftExperiment } = useTwinLab();
  const { openExperimentInStudio, openExperimentInSimulation } = useTwinLabNavigation();

  const exp = activeRun ? experiments.find((e) => e.id === activeRun.experimentId) ?? experiments[0] : experiments[0];

  if (!activeRun || !exp) {
    return (
      <EmptyState
        title="No simulation run selected for failure analysis"
        description="Execute or select a recorded simulation run to inspect braking physics, telemetry, and causal explanations."
      />
    );
  }

  const aiAnalysis = exp.aiAnalysis;
  const sampleFailedRuns = runs
    .filter((r) => r.id !== activeRun.id && (r.kpis.outcome === 'FAIL' || (r.failureTimeline && r.failureTimeline.length > 0)))
    .slice(0, 2);

  const handleCreateRecommendedFollowUp = async () => {
    if (!aiAnalysis?.recommendedNextExperiment) return;
    const rec = aiAnalysis.recommendedNextExperiment;
    const created = await createDraftExperiment({
      title: rec.title,
      objective: rec.objective,
      scenarioId: exp.scenarioId,
      speedMin: rec.speedRangeKmh[0],
      speedMax: rec.speedRangeKmh[1],
      frictionMin: rec.frictionRange[0],
      frictionMax: rec.frictionRange[1],
      targetRuns: rec.runs,
      aiGenerated: true,
    });
    if (created) openExperimentInStudio(created.id);
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title={`Evaluation & Failure Analysis · ${activeRun.id}`}
        description="Deterministic Evaluation Engine KPIs and braking-physics evidence separated clearly from AI-generated causal interpretations."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="eval-run-select" className="text-xs text-slate-400">
              Inspect Run:
            </label>
            <select
              id="eval-run-select"
              value={activeRun.id}
              onChange={(e) => selectRun(e.target.value)}
              className="bg-[#0B101A] border border-slate-700 rounded-md px-2.5 py-1.5 text-xs font-mono text-slate-100"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} · {r.kpis.outcome} ({r.speedKmh} km/h, μ={r.friction.toFixed(2)})
                </option>
              ))}
            </select>
            <Button variant="secondary" size="sm" onClick={() => openExperimentInSimulation(activeRun.experimentId)}>
              <Activity className="w-3.5 h-3.5" />
              <span>View in Simulation</span>
            </Button>
          </div>
        }
      />

      <SurfacePanel className="overflow-hidden bg-[#0B101A]">
        <div className="px-5 py-3 bg-[#090D15] border-b border-slate-800/90 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span>Deterministic Evaluation Engine Output (Telemetry-Computed)</span>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="font-mono text-slate-400">Hash: {activeRun.reproducibilityHash}</span>
            <StatusLabel status={activeRun.kpis.outcome} />
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 divide-y md:divide-y-0 md:divide-x divide-slate-800/80">
          <MetricCell
            label="Safety Score"
            value={activeRun.kpis.safetyScorePct}
            unit="%"
            tone={
              activeRun.kpis.outcome === 'FAIL'
                ? 'danger'
                : activeRun.kpis.outcome === 'WARNING'
                  ? 'warning'
                  : 'success'
            }
          />
          <MetricCell
            label="Collision Detected"
            value={activeRun.kpis.collisionDetected ? 'YES' : 'NO'}
            tone={activeRun.kpis.collisionDetected ? 'danger' : 'success'}
          />
          <MetricCell
            label="Minimum Distance"
            value={activeRun.kpis.minDistanceM.toFixed(2)}
            unit="m"
            tone={activeRun.kpis.minDistanceM === 0 ? 'danger' : 'neutral'}
          />
          <MetricCell
            label="Minimum TTC"
            value={activeRun.kpis.minTtcSec.toFixed(2)}
            unit="s"
            tone={activeRun.kpis.minTtcSec < 1.2 ? 'danger' : activeRun.kpis.minTtcSec < 1.6 ? 'warning' : 'success'}
          />
          <MetricCell
            label="Stopping Distance"
            value={activeRun.kpis.stoppingDistanceM.toFixed(1)}
            unit="m"
            note={`Target ≤ ${activeRun.kpis.targetStoppingDistanceM} m`}
            tone={activeRun.kpis.stoppingDistanceM > activeRun.kpis.targetStoppingDistanceM ? 'warning' : 'success'}
          />
          <MetricCell
            label="Brake Response"
            value={activeRun.kpis.brakeResponseMs}
            unit="ms"
            note={`Lane dev ${activeRun.kpis.maxLaneDeviationM} m`}
          />
        </div>
      </SurfacePanel>

      <BrakingPhysicsDiagram
        speedKmh={activeRun.speedKmh}
        friction={activeRun.friction}
        brakeResponseMs={activeRun.kpis.brakeResponseMs}
        stoppingDistanceM={activeRun.kpis.stoppingDistanceM}
        targetClearanceM={activeRun.kpis.targetStoppingDistanceM}
        collisionDetected={activeRun.kpis.collisionDetected}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <TelemetryLineChart
          data={activeRun.telemetry}
          metricKey="speedKmh"
          title="Speed Decay Profile"
          unit="km/h"
          strokeColor="#06B6D4"
          yMax={100}
        />
        <TelemetryLineChart
          data={activeRun.telemetry}
          metricKey="ttcSec"
          title="Time-to-Collision (TTC)"
          unit="s"
          strokeColor="#F59E0B"
          yMax={10}
          thresholdValue={1.5}
          thresholdLabel="1.5s Safety Margin"
        />
        <TelemetryLineChart
          data={activeRun.telemetry}
          metricKey="laneDeviationM"
          title="Lateral Lane Deviation"
          unit="m"
          strokeColor="#10B981"
          yMax={0.6}
          thresholdValue={0.35}
          thresholdLabel="0.35m Bound"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <SurfacePanel className="lg:col-span-7 p-6 space-y-4 bg-[#0B101A]">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-100">
                Failure Investigation Timeline (Normal → Abnormal → Failure)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Synchronized vehicle state, environment state, control commands, and KPI threshold breaches.
              </p>
            </div>
            <AlertTriangle
              className={`w-4 h-4 shrink-0 ${activeRun.kpis.collisionDetected ? 'text-rose-400' : 'text-slate-500'}`}
            />
          </div>

          {activeRun.failureTimeline && activeRun.failureTimeline.length > 0 ? (
            <div className="space-y-3">
              {activeRun.failureTimeline.map((ev, idx) => (
                <div key={idx} className="p-4 rounded-md bg-[#070A10] border border-slate-800 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span
                      className={`font-mono font-semibold ${
                        ev.phase === 'FAILURE'
                          ? 'text-rose-400'
                          : ev.phase === 'ABNORMAL'
                            ? 'text-amber-400'
                            : 'text-emerald-400'
                      }`}
                    >
                      {ev.phase} · t = {ev.timestampSec.toFixed(2)} s
                    </span>
                    <span className="text-slate-200 font-medium">{ev.title}</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-slate-300 pt-1">
                    <div>
                      <span className="text-slate-500">Vehicle: </span>
                      {ev.vehicleState}
                    </div>
                    <div>
                      <span className="text-slate-500">Environment: </span>
                      {ev.environmentState}
                    </div>
                  </div>
                  <div className="font-mono text-slate-400">Control Cmd: {ev.controlCmd}</div>
                  {ev.kpiViolation && (
                    <div className="pt-1.5 border-t border-slate-800/80 text-rose-300 font-medium">
                      KPI Violation: {ev.kpiViolation}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="p-5 rounded-md bg-[#070A10] border border-slate-800 text-xs text-slate-400 leading-relaxed">
              No collision failure occurred on {activeRun.id}.
              {sampleFailedRuns.length > 0 ? (
                <>
                  {' '}
                  Select a failed run (such as{' '}
                  {sampleFailedRuns.map((fr, idx) => (
                    <React.Fragment key={fr.id}>
                      {idx > 0 && ' or '}
                      <button
                        type="button"
                        onClick={() => selectRun(fr.id)}
                        className="text-cyan-400 hover:underline font-mono cursor-pointer"
                      >
                        {fr.id}
                      </button>
                    </React.Fragment>
                  ))}
                  ) to inspect a full Normal → Abnormal → Failure trace.
                </>
              ) : (
                ' No collision failures with failure traces have been recorded yet.'
              )}
            </div>
          )}
        </SurfacePanel>

        <SurfacePanel className="lg:col-span-5 p-6 space-y-5 bg-[#0B101A]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bot className="w-4 h-4 text-cyan-400" />
              <h3 className="text-base font-semibold text-slate-100">AI Causal Explanation</h3>
            </div>
            <span className="text-[11px] font-mono text-cyan-300">AI-Generated Interpretation</span>
          </div>

          {aiAnalysis ? (
            <>
              <p className="text-sm text-slate-200 leading-relaxed">{aiAnalysis.summary}</p>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-300">Contributing Factors</div>
                <ul className="space-y-1.5 text-xs text-slate-300 list-disc pl-4">
                  {aiAnalysis.contributingFactors.map((f, i) => (
                    <li key={i} className="leading-relaxed">
                      {f}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="space-y-1.5 pt-3 border-t border-slate-800/80">
                <div className="text-xs font-semibold text-slate-300">Evidence References</div>
                {aiAnalysis.evidenceRefs.map((ref, i) => (
                  <div key={i} className="text-xs font-mono text-slate-400">
                    · {ref}
                  </div>
                ))}
              </div>

              {aiAnalysis.recommendedNextExperiment && (
                <div className="p-4 rounded-md bg-[#101827] border border-cyan-800/60 space-y-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
                    <FlaskConical className="w-3.5 h-3.5" />
                    <span>Recommended Next Experiment</span>
                  </div>
                  <div className="text-sm font-medium text-slate-100">
                    {aiAnalysis.recommendedNextExperiment.title}
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">
                    {aiAnalysis.recommendedNextExperiment.rationale}
                  </p>
                  <div className="text-xs font-mono tabular-nums text-slate-400">
                    Speed {aiAnalysis.recommendedNextExperiment.speedRangeKmh[0]}–
                    {aiAnalysis.recommendedNextExperiment.speedRangeKmh[1]} km/h · Friction{' '}
                    {aiAnalysis.recommendedNextExperiment.frictionRange[0]}–
                    {aiAnalysis.recommendedNextExperiment.frictionRange[1]} μ ·{' '}
                    {aiAnalysis.recommendedNextExperiment.runs} runs
                  </div>
                  <Button variant="primary" size="sm" onClick={() => void handleCreateRecommendedFollowUp()}>
                    <ShieldCheck className="w-3.5 h-3.5" />
                    <span>Draft & Review in Studio</span>
                  </Button>
                </div>
              )}
            </>
          ) : (
            <p className="text-xs text-slate-400">No AI explanation has been generated for {exp.code} yet.</p>
          )}
        </SurfacePanel>
      </div>
    </div>
  );
};
