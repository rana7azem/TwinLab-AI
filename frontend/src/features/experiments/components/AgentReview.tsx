import { useEffect, useState } from 'react';
import { Button, SectionHeader, SurfacePanel } from '../../../components/ui/Primitives';
import { acceptDraft, generateDraft } from '../services/agentDraft';
import type { ReviewState } from '../services/agentDraft';

export function AgentReview({ onReject, onSaved }: { onReject: () => void; onSaved: (id: string) => void }) {
  const [objective, setObjective] = useState('');
  const [state, setState] = useState<ReviewState>({ phase: 'empty' });
  const reviewing = state.phase === 'review' || state.phase === 'saving';
  const busy = state.phase === 'generating' || state.phase === 'saving';
  useEffect(() => {
    if (state.phase === 'saved') onSaved(state.id);
  }, [state, onSaved]);

  const spec = reviewing ? state.draft.specification : null;
  return (
    <section className="space-y-4">
      <SectionHeader
        title="Engineering Agent"
        description="Offline templates propose a draft for your review. A review ID is valid for 30 minutes. Only acceptance creates an Experiment."
      />
      {state.phase === 'saved' ? (
        <p role="status">Draft saved. Opening Studio…</p>
      ) : spec ? (
        <>
          <SurfacePanel className="space-y-3 p-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-cyan-300">
              Proposed objective
            </h3>
            <p className="whitespace-pre-wrap break-words">{spec.objective}</p>
            <p className="text-sm text-slate-300">Planned runs: {spec.executionPlan?.runCount}</p>
            <p className="text-sm text-slate-300">Evaluation metrics: {spec.evaluationMetrics?.join(', ')}</p>
          </SurfacePanel>
          {spec.scenarios.map((scenario, index) => (
            <SurfacePanel key={index} className="p-5 space-y-3">
              <h3 className="font-medium">
                {index + 1}. {scenario.name}
              </h3>
              <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                {Object.entries({
                  Environment: scenario.environment,
                  Weather: scenario.weather,
                  'Road surface': scenario.roadSurface,
                  Traffic: scenario.trafficLevel,
                }).map(([key, value]) => (
                  <div key={key}>
                    <dt className="text-slate-400">{key}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <h4 className="text-xs uppercase text-slate-400">Parameter samples</h4>
              {Object.entries(scenario.parameterDefinition).map(([key, values]) => (
                <p key={key} className="font-mono text-sm">
                  {key === 'speedKmh' ? 'Speed (km/h)' : key}:{' '}
                  {Array.isArray(values) ? values.join(', ') : values.min + ' – ' + values.max}
                </p>
              ))}
            </SurfacePanel>
          ))}
          <p className="text-sm text-amber-200">
            Agent and v1 structure checks passed. Engineering safety has not been assessed. Saving creates a
            Draft only.
          </p>
          {state.phase === 'review' && state.message && <p role="alert">{state.message}</p>}
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" disabled={busy} onClick={() => void acceptDraft(state, setState)}>
              {busy ? 'Saving…' : 'Accept and save draft'}
            </Button>
            <Button disabled={busy} onClick={() => setState({ phase: 'empty' })}>
              Revise objective
            </Button>
            <Button disabled={busy} onClick={onReject}>
              Reject proposal
            </Button>
          </div>
        </>
      ) : (
        <SurfacePanel className="p-5 space-y-4">
          <label className="block text-sm">
            Engineering objective
            <textarea
              rows={4}
              value={objective}
              disabled={busy}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="Compare emergency braking distances on a wet road at different speeds."
              className="block mt-2 w-full p-3 rounded border border-slate-700 bg-[#090f1a] text-white"
            />
          </label>
          {state.phase === 'error' && (
            <p role="alert" className="text-rose-300">
              {state.message}
            </p>
          )}
          {busy && <p role="status">Generating and checking the proposal…</p>}
          <Button
            variant="primary"
            disabled={busy || !objective.trim()}
            onClick={() => void generateDraft(objective, setState)}
          >
            Generate proposal
          </Button>
        </SurfacePanel>
      )}
    </section>
  );
}
