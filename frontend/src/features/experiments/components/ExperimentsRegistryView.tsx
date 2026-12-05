import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, ArrowRight, CheckCircle2, FlaskConical, Plus, Search, Sliders } from 'lucide-react';
import { useTwinLab } from '../../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../../hooks/useTwinLabNavigation';
import type { ExperimentLifecycleState } from '../../../lib/types';
import { ExperimentLifecycleDiagram } from '../../../components/ui/ExperimentLifecycleDiagram';
import { Button, EmptyState, SectionHeader, StatusLabel, SurfacePanel } from '../../../components/ui/Primitives';
import { ScenarioSchematic } from '../../../components/ui/ScenarioSchematic';

const STATUS_FILTERS: Array<{ id: 'ALL' | ExperimentLifecycleState; label: string }> = [
  { id: 'ALL', label: 'All' },
  { id: 'RUNNING', label: 'Running' },
  { id: 'VALIDATED', label: 'Awaiting Approval' },
  { id: 'COMPLETED', label: 'Completed' },
  { id: 'FAILED', label: 'Failed' },
  { id: 'DRAFT', label: 'Draft' },
];

export const ExperimentsRegistryView: React.FC = () => {
  const navigate = useNavigate();
  const {
    experiments,
    scenarios,
    runs,
    activeExperimentId,
    setActiveExperimentId,
    createDraftExperiment,
  } = useTwinLab();
  const { openExperimentInStudio, openExperimentInSimulation, openRunInFailureAnalysis } =
    useTwinLabNavigation();

  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | ExperimentLifecycleState>('ALL');
  const [showQuickCreate, setShowQuickCreate] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newObjective, setNewObjective] = useState('');
  const [newScenarioId, setNewScenarioId] = useState(scenarios[0]?.id ?? '');
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    if (!newScenarioId && scenarios[0]) {
      setNewScenarioId(scenarios[0].id);
    }
  }, [newScenarioId, scenarios]);

  const filtered = useMemo(() => {
    return experiments.filter((exp) => {
      const matchesStatus = statusFilter === 'ALL' || exp.status === statusFilter;
      const q = query.trim().toLowerCase();
      const matchesQuery =
        !q ||
        exp.code.toLowerCase().includes(q) ||
        exp.title.toLowerCase().includes(q) ||
        exp.objective.toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });
  }, [experiments, query, statusFilter]);

  const selectedExp = filtered.find((e) => e.id === activeExperimentId) ?? filtered[0] ?? experiments[0];
  const selectedScenario = scenarios.find((s) => s.id === selectedExp?.scenarioId) ?? scenarios[0];
  const associatedRuns = runs.filter((r) => r.experimentId === selectedExp?.id);

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newObjective.trim()) return;
    setIsCreating(true);
    try {
      const created = await createDraftExperiment({
        title: newTitle.trim(),
        objective: newObjective.trim(),
        scenarioId: newScenarioId || scenarios[0]?.id || '',
      });
      if (!created) return;
      setNewTitle('');
      setNewObjective('');
      setShowQuickCreate(false);
      openExperimentInStudio(created.id);
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <>
      <SectionHeader
        title="Experiments Registry"
        description="First-class reproducible engineering records linking objective, scenario geometry, parameters, lifecycle state, runs, and AI findings."
        action={
          <Button variant="primary" size="sm" onClick={() => setShowQuickCreate((v) => !v)}>
            <Plus className="w-3.5 h-3.5" />
            <span>New Experiment</span>
          </Button>
        }
      />

      {showQuickCreate && (
        <SurfacePanel className="p-5 bg-[#0B101A]">
          <form onSubmit={handleCreateSubmit} className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-100">Create New Experiment Draft</h3>
              <button
                type="button"
                onClick={() => setShowQuickCreate(false)}
                className="text-xs text-slate-400 hover:text-slate-200 cursor-pointer"
              >
                Cancel
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="new-exp-title" className="block text-xs font-medium text-slate-300 mb-1">
                  Experiment Title
                </label>
                <input
                  id="new-exp-title"
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Heavy Rain Emergency Braking Sensitivity"
                  className="w-full bg-[#070A10] border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                />
              </div>
              <div>
                <label htmlFor="new-exp-scen" className="block text-xs font-medium text-slate-300 mb-1">
                  Base Scenario
                </label>
                <select
                  id="new-exp-scen"
                  value={newScenarioId}
                  onChange={(e) => setNewScenarioId(e.target.value)}
                  className="w-full bg-[#070A10] border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                >
                  {scenarios.length === 0 ? (
                    <option value="">Default scenario profile (configure in Studio)</option>
                  ) : (
                    scenarios.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.code} · {s.title}
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="new-exp-obj" className="block text-xs font-medium text-slate-300 mb-1">
                Engineering Objective
              </label>
              <textarea
                id="new-exp-obj"
                rows={2}
                required
                value={newObjective}
                onChange={(e) => setNewObjective(e.target.value)}
                placeholder="State the engineering question being investigated..."
                className="w-full bg-[#070A10] border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              />
            </div>
            <div className="flex items-center justify-end gap-3">
              <Button type="submit" variant="primary" size="sm" disabled={isCreating}>
                {isCreating ? 'Creating...' : 'Create Draft & Open in Studio'}
              </Button>
            </div>
          </form>
        </SurfacePanel>
      )}

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="relative w-full md:w-80">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by ID, title, or objective..."
            aria-label="Search experiments"
            className="w-full bg-[#0B101A] border border-slate-800 rounded-md pl-9 pr-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 p-1 bg-[#0B101A] border border-slate-800 rounded-lg">
          {STATUS_FILTERS.map((f) => {
            const active = statusFilter === f.id;
            return (
              <button
                key={f.id}
                type="button"
                onClick={() => setStatusFilter(f.id)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  active ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {f.label}
              </button>
            );
          })}
        </div>
      </div>

      {experiments.length === 0 ? (
        <EmptyState
          title="No experiments recorded yet"
          description="Create your first autonomous vehicle experiment draft to configure scenarios, parameters, and validation gates."
          actionLabel="New Experiment"
          onAction={() => setShowQuickCreate(true)}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No experiments match the current filter"
          description="Clear the search query or create a new autonomous vehicle experiment draft."
          actionLabel="Reset Filters"
          onAction={() => {
            setQuery('');
            setStatusFilter('ALL');
          }}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <SurfacePanel className="lg:col-span-5 divide-y divide-slate-800/80 overflow-hidden bg-[#0B101A]">
            {filtered.map((exp) => {
              const isSelected = selectedExp?.id === exp.id;
              return (
                <button
                  key={exp.id}
                  type="button"
                  onClick={() => setActiveExperimentId(exp.id)}
                  className={`w-full text-left p-4 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-cyan-400 ${
                    isSelected ? 'bg-[#121C2E]' : 'hover:bg-[#101724]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-cyan-400">{exp.code}</span>
                    <StatusLabel status={exp.status} liveDot />
                  </div>
                  <div className="text-sm font-medium text-slate-100 mt-1">{exp.title}</div>
                  <div className="text-xs text-slate-400 mt-1 line-clamp-2">{exp.objective}</div>
                  <div className="mt-2.5 flex items-center gap-2 text-[11px] text-slate-400 font-mono tabular-nums">
                    <span>
                      {exp.completedRuns}/{exp.targetRuns} runs
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>
                      {exp.parameters.speedKmh.min}–{exp.parameters.speedKmh.max} km/h
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>
                      μ {exp.parameters.friction.min.toFixed(2)}–{exp.parameters.friction.max.toFixed(2)}
                    </span>
                  </div>
                </button>
              );
            })}
          </SurfacePanel>

          {selectedExp && (
            <SurfacePanel className="lg:col-span-7 p-6 space-y-6 bg-[#0B101A]">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4 border-b border-slate-800/80">
                <div>
                  <div className="flex items-center gap-3 text-xs text-slate-400">
                    <span className="font-mono font-semibold text-cyan-400">{selectedExp.code}</span>
                    <span aria-hidden="true">·</span>
                    <span>Author: {selectedExp.author}</span>
                    <span aria-hidden="true">·</span>
                    <span className="font-mono">{selectedExp.updatedAt}</span>
                  </div>
                  <h3 className="text-lg font-semibold text-slate-100 mt-1">{selectedExp.title}</h3>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Button variant="primary" size="sm" onClick={() => openExperimentInStudio(selectedExp.id)}>
                    <Sliders className="w-3.5 h-3.5" />
                    <span>Open in Studio</span>
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => openExperimentInSimulation(selectedExp.id)}>
                    <Activity className="w-3.5 h-3.5" />
                    <span>Simulation</span>
                  </Button>
                </div>
              </div>

              <ExperimentLifecycleDiagram currentStatus={selectedExp.status} />

              <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center pt-2 border-t border-slate-800/70">
                <div className="md:col-span-7 space-y-2">
                  <h4 className="text-xs font-semibold text-slate-400">Engineering Objective</h4>
                  <p className="text-sm text-slate-200 leading-relaxed">{selectedExp.objective}</p>
                  <div className="text-xs text-slate-400 pt-1">
                    Driving Agent: <span className="text-slate-200">{selectedExp.drivingAgentConfig.modelLabel}</span>
                  </div>
                </div>
                <div className="md:col-span-5">
                  {selectedScenario && <ScenarioSchematic scenario={selectedScenario} compact />}
                </div>
              </div>

              <div className="pt-4 border-t border-slate-800/70">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-xs font-semibold text-slate-300">Recorded Runs for {selectedExp.code}</h4>
                  <button
                    type="button"
                    onClick={() => navigate('/analytics')}
                    className="text-xs text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 cursor-pointer"
                  >
                    <span>Compare Runs</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                </div>

                {associatedRuns.length > 0 ? (
                  <div className="divide-y divide-slate-800/70 border border-slate-800/80 rounded-md bg-[#070A10]">
                    {associatedRuns.map((run) => (
                      <div key={run.id} className="px-3.5 py-2.5 flex items-center justify-between gap-3 text-xs">
                        <div className="min-w-0">
                          <span className="font-mono font-semibold text-slate-200">{run.id}</span>
                          <span className="text-slate-500 mx-2">·</span>
                          <span className="font-mono tabular-nums text-slate-300">
                            {run.speedKmh} km/h · μ={run.friction.toFixed(2)} · TTC {run.kpis.minTtcSec}s
                          </span>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <StatusLabel status={run.kpis.outcome} />
                          <Button variant="ghost" size="sm" onClick={() => openRunInFailureAnalysis(run.id)}>
                            Evaluate
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-xs text-slate-400 py-3 px-4 rounded-md bg-[#070A10] border border-slate-800">
                    No simulation runs recorded yet. Validate and approve in Studio to queue execution.
                  </div>
                )}
              </div>

              {selectedExp.aiAnalysis && (
                <div className="pt-4 border-t border-slate-800/70 space-y-2">
                  <div className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
                    <FlaskConical className="w-3.5 h-3.5" />
                    <span>Engineering AI Summary</span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">{selectedExp.aiAnalysis.summary}</p>
                  {selectedExp.aiAnalysis.recommendedNextExperiment && (
                    <div className="p-3 rounded-md bg-[#111927] border border-slate-800 text-xs flex items-center justify-between gap-3">
                      <div>
                        <div className="font-medium text-slate-100">
                          Recommended Follow-Up: {selectedExp.aiAnalysis.recommendedNextExperiment.title}
                        </div>
                        <div className="text-slate-400 mt-0.5">
                          {selectedExp.aiAnalysis.recommendedNextExperiment.rationale}
                        </div>
                      </div>
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    </div>
                  )}
                </div>
              )}
            </SurfacePanel>
          )}
        </div>
      )}
    </>
  );
};
