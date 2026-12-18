import React from 'react';
import { ListChecks, Sliders } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { Button } from '../../components/ui/Primitives';
import { isLiveRegistry } from '../../services/api';
import { useTwinLab } from '../../hooks/useTwinLab';
import { ExperimentsRegistryView } from './components/ExperimentsRegistryView';
import { ExperimentStudioView } from './components/ExperimentStudioView';

const LiveExperiments = React.lazy(() => import('./components/LiveExperiments'));

export const ExperimentsPage: React.FC = () => {
  const { activeExperiment, studioFocusMode, setStudioFocusMode } = useTwinLab();
  const [params, setParams] = useSearchParams();
  if (isLiveRegistry(params)) {
    return (
      <React.Suspense fallback={<p role="status">Loading live workspace…</p>}>
        <LiveExperiments />
      </React.Suspense>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1 p-1 bg-[#0B101A] border border-slate-800 rounded-lg">
          <button
            type="button"
            onClick={() => setStudioFocusMode(false)}
            className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer ${
              !studioFocusMode ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <ListChecks className="w-3.5 h-3.5" />
            <span>Experiments Registry</span>
          </button>
          <button
            type="button"
            onClick={() => setStudioFocusMode(true)}
            className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-md transition-colors cursor-pointer ${
              studioFocusMode ? 'bg-[#172235] text-cyan-300' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Sliders className="w-3.5 h-3.5" />
            <span>Experiment Studio ({activeExperiment?.code ?? 'New'})</span>
          </button>
        </div>
        <Button size="sm" onClick={() => setParams({ mode: 'live' })}>Open live Registry</Button>
      </div>

      {studioFocusMode ? <ExperimentStudioView /> : <ExperimentsRegistryView />}
    </div>
  );
};
