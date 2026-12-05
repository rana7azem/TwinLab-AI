import React, { useEffect, useMemo, useRef, useState } from 'react';
import { GitCompare, Search } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { formatWeatherLabel } from '../../lib/format';
import {
  Button,
  EmptyState,
  MetricCell,
  SectionHeader,
  StatusLabel,
  SurfacePanel,
} from '../../components/ui/Primitives';

export const AnalyticsPage: React.FC = () => {
  const { runs, experiments } = useTwinLab();
  const { openRunInFailureAnalysis } = useTwinLabNavigation();
  const [query, setQuery] = useState('');
  const [outcomeFilter, setOutcomeFilter] = useState<'ALL' | 'PASS' | 'WARNING' | 'FAIL'>('ALL');
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const seededCompareRef = useRef(false);

  useEffect(() => {
    setCompareIds((prev) => {
      const validIds = prev.filter((id) => runs.some((r) => r.id === id));
      if (!seededCompareRef.current && runs.length > 0 && validIds.length === 0) {
        seededCompareRef.current = true;
        return runs.slice(0, 3).map((r) => r.id);
      }
      if (runs.length > 0) seededCompareRef.current = true;
      return validIds;
    });
  }, [runs]);

  const filteredRuns = useMemo(() => {
    return runs.filter((r) => {
      const okOutcome = outcomeFilter === 'ALL' || r.kpis.outcome === outcomeFilter;
      const q = query.trim().toLowerCase();
      const okQuery =
        !q ||
        r.id.toLowerCase().includes(q) ||
        r.reproducibilityHash.toLowerCase().includes(q) ||
        r.weather.toLowerCase().includes(q);
      return okOutcome && okQuery;
    });
  }, [runs, outcomeFilter, query]);

  const comparedRuns = runs.filter((r) => compareIds.includes(r.id));

  const avgSafety =
    runs.length > 0 ? Math.round(runs.reduce((acc, r) => acc + r.kpis.safetyScorePct, 0) / runs.length) : 0;
  const passCount = runs.filter((r) => r.kpis.outcome === 'PASS').length;
  const warnCount = runs.filter((r) => r.kpis.outcome === 'WARNING').length;
  const failCount = runs.filter((r) => r.kpis.outcome === 'FAIL').length;

  const toggleCompare = (id: string) => {
    seededCompareRef.current = true;
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((p) => p !== id);
      if (prev.length >= 3) return [...prev.slice(1), id];
      return [...prev, id];
    });
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Engineering Analytics & Run Comparison"
        description="Aggregate KPI distribution across recorded simulation runs and compare up to 3 runs side by side across operating conditions, stopping margins, and reproducibility hashes."
      />

      <SurfacePanel className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-slate-800/80 bg-[#0B101A]">
        <MetricCell label="Mean Safety Score" value={avgSafety} unit="%" tone="accent" />
        <MetricCell label="Pass Runs" value={passCount} tone="success" note="Within TTC & clearance bounds" />
        <MetricCell label="Warning Runs" value={warnCount} tone="warning" note="TTC margin < 1.5 s" />
        <MetricCell label="Collision / Fail Runs" value={failCount} tone={failCount > 0 ? 'danger' : 'success'} />
      </SurfacePanel>

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="relative w-full md:w-80">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search run ID, hash, or weather..."
            aria-label="Search simulation runs"
            className="w-full bg-[#0B101A] border border-slate-800 rounded-md pl-9 pr-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          />
        </div>

        <div className="flex items-center gap-1 p-1 bg-[#0B101A] border border-slate-800 rounded-lg">
          {(['ALL', 'PASS', 'WARNING', 'FAIL'] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setOutcomeFilter(status)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer ${
                outcomeFilter === status ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {status === 'ALL' ? 'All Outcomes' : status}
            </button>
          ))}
        </div>
      </div>

      {runs.length === 0 ? (
        <EmptyState
          title="No recorded simulation runs"
          description="Queue and run an experiment via the Simulation Hub backend to review KPI distributions and side-by-side telemetry comparisons."
        />
      ) : filteredRuns.length === 0 ? (
        <EmptyState
          title="No simulation runs match the filter"
          description="Reset your search or outcome filter to view recorded runs."
          actionLabel="Reset Filters"
          onAction={() => {
            setQuery('');
            setOutcomeFilter('ALL');
          }}
        />
      ) : (
        <SurfacePanel className="overflow-hidden bg-[#0B101A]">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400 bg-[#090D15]">
                  <th className="py-3 px-4 font-medium">Compare</th>
                  <th className="py-3 px-4 font-medium">Run ID</th>
                  <th className="py-3 px-4 font-medium">Experiment</th>
                  <th className="py-3 px-4 font-medium text-right">Speed</th>
                  <th className="py-3 px-4 font-medium text-right">Friction</th>
                  <th className="py-3 px-4 font-medium text-right">Min TTC</th>
                  <th className="py-3 px-4 font-medium text-right">Safety</th>
                  <th className="py-3 px-4 font-medium">Outcome</th>
                  <th className="py-3 px-4 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 text-xs">
                {filteredRuns.map((run) => {
                  const exp = experiments.find((e) => e.id === run.experimentId);
                  const isChecked = compareIds.includes(run.id);
                  return (
                    <tr key={run.id} className="hover:bg-[#111927] transition-colors">
                      <td className="py-3 px-4">
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() => toggleCompare(run.id)}
                          aria-label={`Select ${run.id} for side-by-side comparison`}
                          className="accent-cyan-500 cursor-pointer"
                        />
                      </td>
                      <td className="py-3 px-4 font-mono font-semibold text-slate-100">{run.id}</td>
                      <td className="py-3 px-4 text-slate-300">
                        <span className="font-mono text-cyan-400 mr-1.5">{exp?.code}</span>
                        <span>{formatWeatherLabel(run.weather)}</span>
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-200">
                        {run.speedKmh} km/h
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-200">
                        {run.friction.toFixed(2)} μ
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-200">
                        {run.kpis.minTtcSec.toFixed(2)} s
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-200">
                        {run.kpis.safetyScorePct}%
                      </td>
                      <td className="py-3 px-4">
                        <StatusLabel status={run.kpis.outcome} />
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Button variant="ghost" size="sm" onClick={() => openRunInFailureAnalysis(run.id)}>
                          Inspect
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </SurfacePanel>
      )}

      <SurfacePanel className="p-6 space-y-4 bg-[#0B101A]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <GitCompare className="w-4 h-4 text-cyan-400" />
            <h3 className="text-base font-semibold text-slate-100">
              Side-by-Side Run Comparison ({comparedRuns.length}/3 selected)
            </h3>
          </div>
          <span className="text-xs text-slate-400">Select up to 3 runs in the table above</span>
        </div>

        {comparedRuns.length === 0 ? (
          <div className="text-xs text-slate-400 py-4">Select at least one run above to compare parameters and KPIs.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4 font-medium w-48">Parameter / KPI</th>
                  {comparedRuns.map((r) => (
                    <th key={r.id} className="py-2.5 px-4 font-mono text-cyan-300 font-semibold">
                      {r.id}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono tabular-nums">
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Outcome</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4">
                      <StatusLabel status={r.kpis.outcome} />
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Safety Score Bar</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4">
                      <div className="flex items-center gap-2">
                        <div className="w-24 h-2 bg-slate-800 rounded-full overflow-hidden">
                          <div
                            style={{ width: `${r.kpis.safetyScorePct}%` }}
                            className={`h-full ${
                              r.kpis.outcome === 'FAIL'
                                ? 'bg-rose-500'
                                : r.kpis.outcome === 'WARNING'
                                  ? 'bg-amber-500'
                                  : 'bg-emerald-500'
                            }`}
                          />
                        </div>
                        <span className="text-slate-200">{r.kpis.safetyScorePct}%</span>
                      </div>
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Initial Speed</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-100">
                      {r.speedKmh} km/h
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Road Friction (μ)</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-100">
                      {r.friction.toFixed(2)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Driving Methodology</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-300 font-sans">
                      {r.drivingMethodology}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Stopping Distance</td>
                  {comparedRuns.map((r) => (
                    <td
                      key={r.id}
                      className={`py-2.5 px-4 ${
                        r.kpis.stoppingDistanceM > r.kpis.targetStoppingDistanceM
                          ? 'text-rose-400'
                          : 'text-emerald-400'
                      }`}
                    >
                      {r.kpis.stoppingDistanceM.toFixed(1)} m / {r.kpis.targetStoppingDistanceM} m
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Minimum TTC</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-100">
                      {r.kpis.minTtcSec.toFixed(2)} s
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">VSI Fabric Sync</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-300">
                      {r.vsiSynced ? 'Yes (20 ms)' : 'No'}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-sans text-slate-400">Reproducibility Hash</td>
                  {comparedRuns.map((r) => (
                    <td key={r.id} className="py-2.5 px-4 text-slate-400">
                      {r.reproducibilityHash}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </SurfacePanel>
    </div>
  );
};
