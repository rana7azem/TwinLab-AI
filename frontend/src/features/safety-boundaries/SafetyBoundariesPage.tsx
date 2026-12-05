import React, { useEffect, useState } from 'react';
import { CheckCircle2, ShieldAlert, XCircle } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { formatWeatherLabel } from '../../lib/format';
import type { RedTeamBoundaryPoint } from '../../lib/types';
import {
  Button,
  DemoOriginNotice,
  EmptyState,
  SectionHeader,
  StatusLabel,
  SurfacePanel,
} from '../../components/ui/Primitives';
import { SafetyBoundaryPlot } from '../../components/ui/SafetyBoundaryPlot';

export const SafetyBoundariesPage: React.FC = () => {
  const {
    activeExperiment,
    redTeamSession,
    redTeamLoading,
    redTeamError,
    reloadRedTeamSession,
    runs,
    isMockMode,
    reviewRedTeamCandidate,
  } = useTwinLab();
  const { openRunInFailureAnalysis, openExperimentInStudio } = useTwinLabNavigation();

  const [selectedPoint, setSelectedPoint] = useState<RedTeamBoundaryPoint | null>(null);

  useEffect(() => {
    if (!redTeamSession || redTeamSession.boundaryPoints.length === 0) {
      setSelectedPoint(null);
      return;
    }
    setSelectedPoint((prev) => {
      if (prev && redTeamSession.boundaryPoints.some((p) => p.id === prev.id)) {
        return redTeamSession.boundaryPoints.find((p) => p.id === prev.id) ?? null;
      }
      return (
        redTeamSession.boundaryPoints.find((p) => p.classification === 'FAILURE') ??
        redTeamSession.boundaryPoints[0] ??
        null
      );
    });
  }, [redTeamSession]);

  if (!activeExperiment) {
    return (
      <div className="space-y-6">
        <SectionHeader
          title="AI Red-Team & Safety Boundary Discovery"
          description="Adversarial search session: concentrates simulation probes near the safe/unsafe transition to isolate exact operating failure limits."
        />
        <EmptyState
          title="No active experiment selected"
          description="Create or select an experiment to inspect its Red-Team safety boundary session and candidate probes."
        />
      </div>
    );
  }

  if (redTeamLoading && !redTeamSession) {
    return (
      <div className="space-y-6">
        <SectionHeader
          title="AI Red-Team & Safety Boundary Discovery"
          description="Adversarial search session: concentrates simulation probes near the safe/unsafe transition to isolate exact operating failure limits."
        />
        <SurfacePanel className="p-6 bg-[#0B101A] text-xs text-slate-400">
          Loading Red-Team safety boundary session for {activeExperiment.code}...
        </SurfacePanel>
      </div>
    );
  }

  if (redTeamError) {
    return (
      <div className="space-y-6">
        <SectionHeader
          title="AI Red-Team & Safety Boundary Discovery"
          description="Adversarial search session: concentrates simulation probes near the safe/unsafe transition to isolate exact operating failure limits."
        />
        <EmptyState
          title={`Unable to load Red-Team session for ${activeExperiment.code}`}
          description={redTeamError}
          actionLabel="Retry"
          onAction={() => void reloadRedTeamSession()}
        />
      </div>
    );
  }

  if (!redTeamSession) {
    return (
      <div className="space-y-6">
        <SectionHeader
          title="AI Red-Team & Safety Boundary Discovery"
          description="Adversarial search session: concentrates simulation probes near the safe/unsafe transition to isolate exact operating failure limits."
        />
        <EmptyState
          title={`No Red-Team session recorded for ${activeExperiment.code}`}
          description="No adversarial boundary session exists yet for this experiment on the backend."
        />
      </div>
    );
  }

  const total = Math.max(1, redTeamSession.boundaryPoints.length);
  const safeCount = redTeamSession.boundaryPoints.filter((p) => p.classification === 'SAFE').length;
  const warnCount = redTeamSession.boundaryPoints.filter((p) => p.classification === 'WARNING').length;
  const failCount = redTeamSession.boundaryPoints.filter((p) => p.classification === 'FAILURE').length;
  const pendingCandidatesCount = redTeamSession.candidateScenarios.filter(
    (c) => c.approvalStatus === 'PENDING_REVIEW'
  ).length;

  const selectedRunExists = selectedPoint ? runs.some((r) => r.id === selectedPoint.runId) : false;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="AI Red-Team & Safety Boundary Discovery"
        description="Adversarial search session: concentrates simulation probes near the safe/unsafe transition to isolate exact operating failure limits."
      />

      <DemoOriginNotice
        label={isMockMode ? 'Red-Team Safety Search · Demo Mode' : 'Red-Team Safety Search · Backend Connected'}
        detail="Adversarial probes identify operating conditions that degrade braking safety margin. Candidate scenarios require engineer approval before entering the simulation queue."
      />

      <SurfacePanel className="p-5 bg-[#0B101A] space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
          <div className="lg:col-span-8">
            <svg
              viewBox="0 0 680 68"
              className="w-full h-auto select-none"
              role="img"
              aria-label="Adversarial parameter progression from baseline sweep to frontier candidates"
            >
              {[
                { x: 6, w: 122, title: 'Baseline Envelope', sub: '35–55 km/h' },
                { x: 144, w: 118, title: 'Speed Escalation', sub: '60–75 km/h' },
                { x: 278, w: 118, title: 'Friction Drop', sub: 'μ 0.22–0.40' },
                { x: 412, w: 114, title: 'Margin Detection', sub: 'TTC < 1.5 s' },
                {
                  x: 542,
                  w: 132,
                  title: 'Frontier Probes',
                  sub: `${pendingCandidatesCount} awaiting gate`,
                },
              ].map((box, i) => (
                <g key={i}>
                  {i > 0 && (
                    <line x1={box.x - 16} y1="34" x2={box.x} y2="34" stroke="#0891B2" strokeWidth="1.4" />
                  )}
                  <rect
                    x={box.x}
                    y="10"
                    width={box.w}
                    height="48"
                    rx="5"
                    fill="#070A10"
                    stroke={i === 4 ? '#F59E0B' : '#1E293B'}
                    strokeWidth="1.2"
                  />
                  <text
                    x={box.x + box.w / 2}
                    y="30"
                    textAnchor="middle"
                    className="fill-slate-100 text-[10.5px] font-medium"
                  >
                    {box.title}
                  </text>
                  <text
                    x={box.x + box.w / 2}
                    y="46"
                    textAnchor="middle"
                    className="fill-slate-400 text-[9px] font-mono"
                  >
                    {box.sub}
                  </text>
                </g>
              ))}
            </svg>
          </div>

          <div className="lg:col-span-4 space-y-2 text-xs border-t lg:border-t-0 lg:border-l border-slate-800 pt-3 lg:pt-0 lg:pl-5">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Experiment Coverage ({activeExperiment.code})</span>
              <span className="font-mono tabular-nums text-slate-200">
                {redTeamSession.executedRuns}/{redTeamSession.searchBudgetRuns} runs
              </span>
            </div>
            <div className="w-full h-2.5 rounded-full overflow-hidden flex bg-slate-900">
              <div style={{ width: `${(safeCount / total) * 100}%` }} className="bg-emerald-500" />
              <div style={{ width: `${(warnCount / total) * 100}%` }} className="bg-amber-500" />
              <div style={{ width: `${(failCount / total) * 100}%` }} className="bg-rose-500" />
            </div>
            <div className="flex items-center justify-between font-mono tabular-nums text-[11px]">
              <span className="text-emerald-400">{safeCount} Safe</span>
              <span className="text-amber-400">{warnCount} Warning</span>
              <span className="text-rose-400">{failCount} Failure</span>
            </div>
          </div>
        </div>
      </SurfacePanel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <SurfacePanel className="lg:col-span-8 p-6 space-y-4 bg-[#0B101A]">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-100">
                Safety Boundary Map — Approach Speed × Road Friction
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">{redTeamSession.strategy}</p>
            </div>
            <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
          </div>

          <SafetyBoundaryPlot
            points={redTeamSession.boundaryPoints}
            selectedPointId={selectedPoint?.id}
            onSelectPoint={setSelectedPoint}
          />

          <div className="p-3.5 rounded-md bg-[#070A10] border border-slate-800 text-xs text-slate-300 leading-relaxed">
            <strong className="text-slate-100">Discovered Frontier: </strong>
            {redTeamSession.discoveredBoundarySummary}
          </div>
        </SurfacePanel>

        <div className="lg:col-span-4 space-y-5">
          <SurfacePanel className="p-5 space-y-3 bg-[#0B101A]">
            <h3 className="text-sm font-semibold text-slate-100">Adversarial Escalation Path</h3>
            <p className="text-xs text-slate-400">
              Each time the Driver AI handles a condition safely, the search escalates stressor severity.
            </p>
            <div className="space-y-2 pt-1">
              {redTeamSession.escalationChain.map((st) => (
                <div key={st.step} className="p-3 rounded-md bg-[#070A10] border border-slate-800 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-slate-100">
                      0{st.step}. {st.label}
                    </span>
                    <StatusLabel status={st.outcome} />
                  </div>
                  <div className="text-slate-400 mt-1 font-mono">{st.conditionSummary}</div>
                </div>
              ))}
            </div>
          </SurfacePanel>

          {selectedPoint && (
            <SurfacePanel className="p-5 space-y-3 bg-[#0B101A]">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-semibold text-slate-100">Selected Sample</h4>
                <StatusLabel status={selectedPoint.classification} />
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs font-mono tabular-nums text-slate-300">
                <div>Run: {selectedPoint.runId}</div>
                <div>Speed: {selectedPoint.speedKmh} km/h</div>
                <div>Friction: {selectedPoint.friction.toFixed(2)} μ</div>
                <div>Min Dist: {selectedPoint.minDistanceM} m</div>
              </div>
              {selectedRunExists && (
                <Button
                  variant="secondary"
                  size="sm"
                  className="w-full"
                  onClick={() => openRunInFailureAnalysis(selectedPoint.runId)}
                >
                  Inspect Run in Failure Analysis
                </Button>
              )}
            </SurfacePanel>
          )}
        </div>
      </div>

      <SurfacePanel className="p-6 space-y-4 bg-[#0B101A]">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">
            Red-Team Candidate Scenarios (Engineer Review Gate)
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Approve high-entropy frontier probes to queue them for execution, or dismiss.
          </p>
        </div>

        <div className="divide-y divide-slate-800/80 border border-slate-800 rounded-md bg-[#070A10]">
          {redTeamSession.candidateScenarios.length === 0 ? (
            <div className="p-4 text-xs text-slate-400">
              No candidate frontier probes recorded in this Red-Team session yet.
            </div>
          ) : (
            redTeamSession.candidateScenarios.map((cand) => (
              <div key={cand.id} className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-4 text-xs">
                <div className="space-y-1">
                  <div className="font-medium text-sm text-slate-100">{cand.label}</div>
                  <div className="text-slate-400">{cand.rationale}</div>
                  <div className="font-mono text-slate-400">
                    Weather: {formatWeatherLabel(cand.weather)} · Pedestrian: {cand.pedestrian ? 'Yes' : 'No'}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {cand.approvalStatus === 'PENDING_REVIEW' ? (
                    <>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => void reviewRedTeamCandidate(cand.id, 'APPROVED_FOR_QUEUE')}
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>Approve for Queue</span>
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void reviewRedTeamCandidate(cand.id, 'DISMISSED')}
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        <span>Dismiss</span>
                      </Button>
                    </>
                  ) : (
                    <>
                      <span
                        className={`font-mono font-medium ${
                          cand.approvalStatus === 'APPROVED_FOR_QUEUE' ? 'text-emerald-400' : 'text-slate-500'
                        }`}
                      >
                        {cand.approvalStatus === 'APPROVED_FOR_QUEUE'
                          ? cand.promotedExperimentId
                            ? 'Approved & Promoted'
                            : 'Approved · Awaiting Backend Promotion'
                          : 'Dismissed'}
                      </span>
                      {cand.promotedExperimentId && (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => openExperimentInStudio(cand.promotedExperimentId!)}
                        >
                          Open Experiment
                        </Button>
                      )}
                      {cand.promotedRunId && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => openRunInFailureAnalysis(cand.promotedRunId!)}
                        >
                          Inspect Run
                        </Button>
                      )}
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </SurfacePanel>
    </div>
  );
};

