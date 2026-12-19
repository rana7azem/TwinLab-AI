import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ArrowLeft, Database, Plus } from 'lucide-react';
import { Button, SectionHeader, StatusLabel, SurfacePanel } from '../../../components/ui/Primitives';
import type { ExperimentResponse } from '../../../lib/experimentApi';
import { errorText, liveDrafts, pageSize } from '../services/liveDrafts';
import { LiveStudio } from './LiveStudio';
import { AgentReview } from './AgentReview';

type Page = Awaited<ReturnType<typeof liveDrafts.list>>;

export default function LiveExperiments() {
  const [params, setParams] = useSearchParams();
  const draft = params.get('draft');
  const start = Number(params.get('offset'));
  const offset = Number.isSafeInteger(start) && start > 0 ? start : 0;
  function show(page: number, id?: string, replace = false) {
    const next = new URLSearchParams({ mode: 'live' });
    if (page) next.set('offset', String(page));
    if (id) next.set('draft', id);
    setParams(next, { replace });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <span className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
          <Database size={15} /> Live experiments
        </span>
        {draft === null ? (
          <Button size="sm" onClick={() => setParams({ mode: 'demo' })}>
            Demo workspace
          </Button>
        ) : (
          <Button size="sm" onClick={() => show(offset)}>
            <ArrowLeft size={14} /> Registry
          </Button>
        )}
      </div>
      {draft === 'agent' ? (
        <AgentReview onReject={() => show(offset, undefined, true)} onSaved={(id) => show(0, id, true)} />
      ) : (
        <LiveContent key={JSON.stringify([offset, draft])} offset={offset} draft={draft} show={show} />
      )}
    </div>
  );
}

function LiveContent({
  offset,
  draft,
  show,
}: {
  offset: number;
  draft: string | null;
  show: (offset: number, id?: string, replace?: boolean) => void;
}) {
  const [page, setPage] = useState<Page>();
  const [record, setRecord] = useState<ExperimentResponse>();
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      try {
        if (draft === null) {
          const data = await liveDrafts.list(offset, signal);
          if (!signal.aborted) setPage(data);
        } else if (draft !== 'new') {
          const data = await liveDrafts.get(draft, signal);
          if (!signal.aborted) setRecord(data);
        }
      } catch (e) {
        if (!signal.aborted) setError(errorText(e));
      }
    }
    void load();
    return () => controller.abort();
  }, [draft, offset, attempt]);

  if (error)
    return (
      <SurfacePanel className="space-y-3 p-5">
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
        <Button
          onClick={() => {
            setError('');
            setAttempt((n) => n + 1);
          }}
        >
          Retry
        </Button>
      </SurfacePanel>
    );
  if (draft === 'new' || record)
    return <LiveStudio initial={record ?? null} onCreated={(id) => show(0, id, true)} />;
  if (!page) return <p role="status">Loading {draft === null ? 'experiments' : 'specification'}…</p>;

  return (
    <>
      <SectionHeader
        title="Experiments Registry"
        description="Saved experiments, newest first."
        action={
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => show(offset, 'agent')}>Draft with Engineering Agent</Button>
            <Button variant="primary" onClick={() => show(0, 'new')}>
              <Plus size={16} />
              New draft
            </Button>
          </div>
        }
      />
      <SurfacePanel className="divide-y divide-slate-800">
        {!page.rows.length && (
          <p className="p-6 text-sm text-slate-400">
            {offset ? 'No drafts on this page.' : 'No experiments yet. Create your first draft.'}
          </p>
        )}
        {page.rows.map((row) => (
          <button
            key={row.id}
            onClick={() => show(offset, row.id)}
            className="w-full text-left flex flex-wrap items-center gap-4 p-4 hover:bg-slate-800/50 focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            <div className="flex-1 min-w-40">
              <div className="truncate font-semibold text-sm">
                {row.specification.name || row.specification.objective}
              </div>
              <div className="truncate text-xs text-slate-400 mt-1">
                {row.specification.name && row.specification.objective}
              </div>
              <div className="font-mono text-xs text-slate-500 mt-1">
                {row.id.slice(0, 8)} · v{row.specificationVersion}
                {row.sourceType === 'ai_drafted' && <span className="text-cyan-300"> · AI drafted</span>}
              </div>
            </div>
            <span className="text-xs text-slate-400">Updated {new Date(row.updatedAt).toLocaleString()}</span>
            <StatusLabel status={row.status} />
            <span className="text-xs text-cyan-300">Open Studio →</span>
          </button>
        ))}
      </SurfacePanel>
      <div className="flex justify-between items-center text-sm text-slate-400">
        <Button size="sm" disabled={!offset} onClick={() => show(Math.max(0, offset - pageSize))}>
          Previous
        </Button>
        <span>Page {Math.floor(offset / pageSize) + 1}</span>
        <Button size="sm" disabled={!page.more} onClick={() => show(offset + pageSize)}>
          Next
        </Button>
      </div>
    </>
  );
}
