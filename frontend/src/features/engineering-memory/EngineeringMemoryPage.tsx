import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, BookOpen, GitCompare, Search } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { Button, EmptyState, SectionHeader, StatusLabel, SurfacePanel } from '../../components/ui/Primitives';

export const EngineeringMemoryPage: React.FC = () => {
  const navigate = useNavigate();
  const { memoryEntries, runs, experiments } = useTwinLab();
  const { openRunInFailureAnalysis } = useTwinLabNavigation();
  const [query, setQuery] = useState('');

  const filteredMemory = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return memoryEntries;
    return memoryEntries.filter(
      (m) =>
        m.experimentCode.toLowerCase().includes(q) ||
        m.title.toLowerCase().includes(q) ||
        m.category.toLowerCase().includes(q) ||
        m.keyFinding.toLowerCase().includes(q)
    );
  }, [memoryEntries, query]);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Engineering Memory & Reproducibility Ledger"
        description="Institutional findings captured across previous experiments, retrieved by Engineering AI during planning and linked directly to reproducible simulation artifacts."
        action={
          <Button variant="secondary" size="sm" onClick={() => navigate('/analytics')}>
            <GitCompare className="w-3.5 h-3.5" />
            <span>Open Run Comparison</span>
          </Button>
        }
      />

      <div className="relative w-full md:w-96">
        <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search memory findings, experiments, categories..."
          aria-label="Search engineering memory"
          className="w-full bg-[#0B101A] border border-slate-800 rounded-md pl-9 pr-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
        />
      </div>

      {memoryEntries.length === 0 ? (
        <EmptyState
          title="No engineering memory entries recorded"
          description="Institutional findings from evaluated simulation experiments will appear here once recorded."
        />
      ) : filteredMemory.length === 0 ? (
        <EmptyState
          title="No engineering memory entries match your search"
          description="Clear the filter to browse all recorded institutional findings."
          actionLabel="Clear Search"
          onAction={() => setQuery('')}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {filteredMemory.map((entry) => {
            const linkedRun = runs.find((r) => r.id === entry.linkedRunId);
            return (
              <SurfacePanel key={entry.id} className="p-5 space-y-3 bg-[#0B101A]">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="inline-flex items-center gap-2 font-mono text-cyan-400 font-semibold">
                    <BookOpen className="w-3.5 h-3.5" />
                    <span>{entry.experimentCode}</span>
                  </span>
                  <span className="font-mono text-slate-400">{entry.recordedAt}</span>
                </div>
                <div>
                  <div className="text-sm font-semibold text-slate-100">{entry.title}</div>
                  <div className="text-[11px] font-mono text-slate-400 mt-0.5">{entry.category}</div>
                </div>
                <p className="text-xs text-slate-200 leading-relaxed">{entry.keyFinding}</p>
                <div className="p-2.5 rounded bg-[#070A10] border border-slate-800/80 text-[11px] font-mono text-slate-300">
                  {entry.parameterSummary}
                </div>
                <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between text-xs">
                  <span className="font-mono text-slate-400">
                    Evidence: <strong className="text-slate-200">{entry.linkedRunId}</strong>
                  </span>
                  {linkedRun && (
                    <button
                      type="button"
                      onClick={() => openRunInFailureAnalysis(linkedRun.id)}
                      className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 cursor-pointer"
                    >
                      <span>Inspect Evidence Trace</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </SurfacePanel>
            );
          })}
        </div>
      )}

      <SurfacePanel className="overflow-hidden bg-[#0B101A]">
        <div className="px-5 py-3.5 bg-[#090D15] border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100">Archived Reproducibility Hashes</h3>
          <span className="text-xs font-mono text-slate-400">{runs.length} recorded snapshots</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2.5 px-4 font-medium">Run ID</th>
                <th className="py-2.5 px-4 font-medium">Experiment</th>
                <th className="py-2.5 px-4 font-medium">Timestamp</th>
                <th className="py-2.5 px-4 font-medium">Artifact Hash</th>
                <th className="py-2.5 px-4 font-medium">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {runs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-6 px-4 text-center text-slate-400">
                    No archived simulation run snapshots recorded yet.
                  </td>
                </tr>
              ) : (
                runs.map((run) => {
                  const exp = experiments.find((e) => e.id === run.experimentId);
                  return (
                    <tr key={run.id} className="hover:bg-[#101724]">
                      <td className="py-2.5 px-4 font-mono font-semibold text-slate-100">{run.id}</td>
                      <td className="py-2.5 px-4 text-slate-300">
                        <span className="font-mono text-cyan-400 mr-1.5">{exp?.code}</span>
                        <span>{exp?.title}</span>
                      </td>
                      <td className="py-2.5 px-4 font-mono text-slate-400">{run.timestamp}</td>
                      <td className="py-2.5 px-4 font-mono text-slate-400">{run.reproducibilityHash}</td>
                      <td className="py-2.5 px-4">
                        <StatusLabel status={run.kpis.outcome} />
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </SurfacePanel>
    </div>
  );
};
