import React, { useMemo, useState } from 'react';
import { Copy, Plus, Search, Sparkles } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { formatWeatherLabel } from '../../lib/format';
import { Button, EmptyState, SectionHeader, SurfacePanel } from '../../components/ui/Primitives';
import { ScenarioSchematic } from '../../components/ui/ScenarioSchematic';
import type { GenerationStage, ScenarioCategory } from '../../lib/types';

const CATEGORY_OPTIONS: Array<{ id: 'ALL' | ScenarioCategory; label: string }> = [
  { id: 'ALL', label: 'All Categories' },
  { id: 'emergency_braking', label: 'Emergency Braking' },
  { id: 'pedestrian_crossing', label: 'Pedestrian' },
  { id: 'urban_intersection', label: 'Intersection' },
  { id: 'highway_cut_in', label: 'Highway' },
  { id: 'low_friction', label: 'Low Friction' },
  { id: 'sensor_disturbance', label: 'Sensor Disturbance' },
];

export const ScenariosPage: React.FC = () => {
  const { scenarios, duplicateScenario, generateScenarioVariant, createDraftExperiment } = useTwinLab();
  const { openExperimentInStudio } = useTwinLabNavigation();

  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<'ALL' | ScenarioCategory>('ALL');
  const [selectedId, setSelectedId] = useState<string>(scenarios[0]?.id ?? '');
  const [genStage, setGenStage] = useState<GenerationStage>('basic');

  const filtered = useMemo(() => {
    return scenarios.filter((s) => {
      const catOk = category === 'ALL' || s.category === category;
      const q = query.trim().toLowerCase();
      const textOk =
        !q ||
        s.code.toLowerCase().includes(q) ||
        s.title.toLowerCase().includes(q) ||
        s.description.toLowerCase().includes(q);
      return catOk && textOk;
    });
  }, [scenarios, category, query]);

  const selected = filtered.find((s) => s.id === selectedId) ?? filtered[0] ?? scenarios[0];

  const handleUseInExperiment = async (scenId: string) => {
    const scen = scenarios.find((s) => s.id === scenId);
    if (!scen) return;
    const exp = await createDraftExperiment({
      title: `${scen.title} Investigation`,
      objective: `Evaluate autonomous driving safety margin in scenario ${scen.code} (${formatWeatherLabel(scen.weather)}).`,
      scenarioId: scen.id,
      speedMin: Math.max(25, scen.defaultSpeedKmh - 15),
      speedMax: Math.min(110, scen.defaultSpeedKmh + 15),
      frictionMin: Number(Math.max(0.2, scen.defaultFriction - 0.1).toFixed(2)),
      frictionMax: Number(Math.min(0.85, scen.defaultFriction + 0.15).toFixed(2)),
      targetRuns: 20,
    });
    if (exp) openExperimentInStudio(exp.id);
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Scenario Library & Staged Generation"
        description="Visual catalog of CARLA autonomous vehicle scenarios showing road geometry, weather/sensor conditions, historical failure rates, and staged variant generation."
      />

      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="relative w-full lg:w-80">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search scenarios, maps, weather..."
            aria-label="Search scenarios"
            className="w-full bg-[#0B101A] border border-slate-800 rounded-md pl-9 pr-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 p-1 bg-[#0B101A] border border-slate-800 rounded-lg">
          {CATEGORY_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setCategory(opt.id)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                category === opt.id ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {scenarios.length === 0 ? (
        <EmptyState
          title="No scenarios in library"
          description="Connect the Scenario Library backend or create an experiment directly in Experiment Studio."
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No scenarios match your filters"
          description="Try clearing the category or search query."
          actionLabel="Show All Scenarios"
          onAction={() => {
            setCategory('ALL');
            setQuery('');
          }}
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          <div className="xl:col-span-7 grid grid-cols-1 md:grid-cols-2 gap-4">
            {filtered.map((s) => {
              const isSel = selected?.id === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelectedId(s.id)}
                  className={`text-left p-4 rounded-lg border transition-colors cursor-pointer space-y-3 ${
                    isSel
                      ? 'bg-[#111B2B] border-cyan-500/70'
                      : 'bg-[#0B101A] border-slate-800/90 hover:border-slate-700'
                  }`}
                >
                  <ScenarioSchematic scenario={s} compact />
                  <div>
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono font-semibold text-cyan-400">{s.code}</span>
                      <span
                        className={`font-mono tabular-nums ${
                          s.failureRatePct >= 30
                            ? 'text-rose-400'
                            : s.failureRatePct >= 15
                              ? 'text-amber-400'
                              : 'text-emerald-400'
                        }`}
                      >
                        {s.failureRatePct.toFixed(1)}% fail ({s.priorRunsCount} runs)
                      </span>
                    </div>
                    <div className="text-sm font-medium text-slate-100 mt-1 line-clamp-1">{s.title}</div>
                    <div className="text-xs text-slate-400 mt-1 line-clamp-2">{s.description}</div>
                  </div>
                </button>
              );
            })}
          </div>

          {selected && (
            <div className="xl:col-span-5 space-y-6 xl:sticky xl:top-20">
              <SurfacePanel className="p-6 space-y-5 bg-[#0B101A]">
                <div>
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span className="font-mono text-cyan-400 font-semibold">{selected.code}</span>
                    <span className="font-mono">Generation: {selected.generationStage}</span>
                  </div>
                  <h3 className="text-base font-semibold text-slate-100 mt-1">{selected.title}</h3>
                </div>

                <ScenarioSchematic scenario={selected} />

                <p className="text-xs text-slate-300 leading-relaxed">{selected.description}</p>

                <div className="grid grid-cols-2 gap-3 pt-3 border-t border-slate-800/80 text-xs">
                  <div>
                    <div className="text-slate-500">Road Geometry</div>
                    <div className="text-slate-200 mt-0.5">{selected.roadType}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Weather & Traffic</div>
                    <div className="text-slate-200 mt-0.5">
                      {formatWeatherLabel(selected.weather)} · {selected.trafficDensity}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Default Dynamics</div>
                    <div className="font-mono tabular-nums text-slate-200 mt-0.5">
                      {selected.defaultSpeedKmh} km/h · μ={selected.defaultFriction.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Pedestrian Actor</div>
                    <div className="text-slate-200 mt-0.5">
                      {selected.pedestrianPresence ? 'Active crossing hazard' : 'None'}
                    </div>
                  </div>
                  <div className="col-span-2">
                    <div className="text-slate-500">Sensor Disturbance</div>
                    <div className="text-slate-200 mt-0.5">{selected.sensorDisturbance}</div>
                  </div>
                </div>

                <div className="pt-4 border-t border-slate-800/80 flex flex-wrap items-center gap-2">
                  <Button variant="primary" size="sm" onClick={() => void handleUseInExperiment(selected.id)}>
                    <Plus className="w-3.5 h-3.5" />
                    <span>Launch in Experiment Studio</span>
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => void duplicateScenario(selected.id)}>
                    <Copy className="w-3.5 h-3.5" />
                    <span>Duplicate</span>
                  </Button>
                </div>
              </SurfacePanel>

              <SurfacePanel className="p-5 space-y-4 bg-[#0B101A]">
                <div>
                  <h4 className="text-sm font-semibold text-slate-100">Staged Scenario Variant Generator</h4>
                  <p className="text-xs text-slate-400 mt-1">
                    Generated scenarios always remain in review status until approved by an engineer.
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-1 p-1 bg-[#070A10] border border-slate-800 rounded-md">
                  {(
                    [
                      { id: 'basic', label: 'Basic' },
                      { id: 'intermediate', label: 'AI-Assisted' },
                      { id: 'advanced', label: 'Red-Team' },
                    ] as const
                  ).map((st) => (
                    <button
                      key={st.id}
                      type="button"
                      onClick={() => setGenStage(st.id)}
                      className={`py-1.5 px-2 text-xs font-medium rounded transition-colors cursor-pointer ${
                        genStage === st.id ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {st.label}
                    </button>
                  ))}
                </div>

                <div className="text-xs text-slate-300 leading-relaxed">
                  {genStage === 'basic' &&
                    'Basic (Template / Constraint-Based): Applies deterministic parameter variations across weather, friction, and speed.'}
                  {genStage === 'intermediate' &&
                    'Intermediate (AI-Assisted): Adjusts hazard parameters guided by historical failure rates in Engineering Memory.'}
                  {genStage === 'advanced' &&
                    'Advanced (Red-Team Adversarial): Escalates speed, drops friction, and activates pedestrian occlusion to probe failure frontiers.'}
                </div>

                <Button
                  variant="secondary"
                  size="sm"
                  className="w-full"
                  onClick={async () => {
                    const created = await generateScenarioVariant(selected.id, genStage);
                    if (created) setSelectedId(created.id);
                  }}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Generate {genStage} Variant</span>
                </Button>
              </SurfacePanel>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
