import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, Cpu, Sparkles } from 'lucide-react';
import { Button, SectionHeader, SurfacePanel } from '../../../components/ui/Primitives';
import { acceptDraft, generateDraft, getCapabilities, parameterUnit } from '../services/agentDraft';
import type { Capabilities, Planner, ReviewState } from '../services/agentDraft';

export const plannerLabels = { deterministic: 'Deterministic baseline', gemini: 'Gemini' };

export function useAgentReview(onSaved: (id: string) => void) {
  const [objective, setObjective] = useState('');
  const [planner, setPlanner] = useState<Planner>('deterministic');
  const [config, setConfig] = useState<Capabilities | null>();
  const [state, setState] = useState<ReviewState>({ phase: 'empty' });
  const active = useRef<AbortController | null>(null);
  const generating = state.phase === 'generating';
  const saving = state.phase === 'saving';
  const reviewing = state.phase === 'review' || saving;
  const available = config?.gemini === 'available';

  useEffect(() => {
    const request = new AbortController();
    getCapabilities(request.signal).then(
      (info) => { if (!request.signal.aborted) setConfig(info); },
      () => { if (!request.signal.aborted) setConfig(null); },
    );
    return () => {
      request.abort();
      active.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (state.phase === 'saved') onSaved(state.id);
  }, [state, onSaved]);

  function invalidate() {
    active.current?.abort();
    active.current = null;
    setState({ phase: 'empty' });
  }

  function generate() {
    if (active.current || saving || (planner === 'gemini' && !available)) return;
    const request = new AbortController();
    active.current = request;
    void generateDraft(objective, setState, planner, request.signal).finally(() => {
      if (active.current === request) active.current = null;
    });
  }

  const geminiInfo = config === undefined ? 'Checking server configuration…'
    : !config ? 'Availability unknown. Reload to check again.'
    : config.gemini === 'disabled' ? 'Disabled by the server'
    : config.gemini === 'credentials_missing' ? 'Server credentials missing'
    : config.model;

  return {
    objective, planner, state, generating, reviewing, saving, available, geminiInfo,
    generate, invalidate,
    edit(value: string) { invalidate(); setObjective(value); },
    changePlanner(value: Planner) { invalidate(); setPlanner(value); },
    accept() { void acceptDraft(state, setState); },
  };
}

type Review = ReturnType<typeof useAgentReview>;

export function PlannerChoice({ review, onChange }: { review: Review; onChange: (value: Planner) => void }) {
  const { saving, available, planner, geminiInfo } = review;
  return (
    <fieldset disabled={saving}>
      <legend className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Planner</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {(['deterministic', 'gemini'] as const).map((option) => {
          const disabled = option === 'gemini' && !available;
          const Icon = option === 'gemini' ? Sparkles : Cpu;
          return (
            <label key={option} className={'flex gap-3 rounded-lg border p-3 items-center ' +
              (planner === option ? 'border-cyan-500 bg-cyan-500/5 ' : 'border-slate-700 ') +
              (disabled ? 'opacity-70' : 'cursor-pointer')}>
              <Icon size={18} className="text-cyan-300 shrink-0" />
              <span className="flex-1 text-sm font-medium">
                {plannerLabels[option]}
                <span className="block mt-1 text-xs font-normal text-slate-400">
                  {option === 'gemini' ? geminiInfo : 'Offline templates'}
                </span>
              </span>
              <input type="radio" name="planner" value={option} className="accent-cyan-400"
                checked={planner === option} disabled={disabled}
                onChange={() => onChange(option)} />
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function ProposalPanel({ review, onReject }: { review: Review; onReject: () => void }) {
  const { state, saving } = review;
  if (state.phase !== 'review' && state.phase !== 'saving') return null;
  return (
    <>
      <SurfacePanel className="@container space-y-4 p-5 text-sm">
        <div className="flex flex-wrap gap-2 justify-between items-center">
          <h3 className="font-semibold">Proposed experiment</h3>
          {state.validation.valid && (
            <span className="inline-flex items-center gap-2 text-cyan-300 text-xs">
              <CheckCircle2 size={15} /> Structural validation passed
            </span>
          )}
        </div>
        <p className="whitespace-pre-wrap text-slate-300">{state.draft.specification.objective}</p>
        <dl className="grid gap-4 @sm:grid-cols-2 @2xl:grid-cols-3">
          <div><dt className="text-slate-400">Generated by</dt>
            <dd>{plannerLabels[state.planner]}</dd>
            {state.model && <dd className="font-mono text-xs text-cyan-300">{state.model}</dd>}
          </div>
          <div><dt className="text-slate-400">Proposed runs</dt>
            <dd>{state.draft.specification.executionPlan?.runCount}</dd></div>
          <div className="@sm:col-span-2 @2xl:col-span-1"><dt className="text-slate-400">Evaluation metrics</dt>
            <dd>{state.draft.specification.evaluationMetrics?.join(', ')}</dd></div>
        </dl>
        <p className="text-xs text-amber-200">Proposal only. No simulation has run and safety has not been assessed.</p>
      </SurfacePanel>
      {state.draft.specification.scenarios.map((scenario, index) => (
        <SurfacePanel key={index} className="p-5 space-y-3 text-sm">
          <h3 className="font-medium">{index + 1}. {scenario.name}</h3>
          <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {Object.entries({
              Environment: scenario.environment, Weather: scenario.weather,
              'Road surface': scenario.roadSurface, Traffic: scenario.trafficLevel,
            }).map(([key, value]) => (
              <div key={key}><dt className="text-slate-400">{key}</dt><dd>{value ?? 'Unspecified'}</dd></div>
            ))}
          </dl>
          <h4 className="text-xs uppercase tracking-wide text-slate-400">Parameter samples</h4>
          <dl className="divide-y divide-slate-800">
            {Object.entries(scenario.parameterDefinition).map(([key, values]) => (
              <div key={key} className="grid sm:grid-cols-2 gap-1 py-2">
                <dt>{key} <span className="text-slate-400">({parameterUnit(key)})</span></dt>
                <dd className="font-mono text-cyan-200">
                  {Array.isArray(values) ? values.join(', ') : values.min + ' – ' + values.max}
                </dd>
              </div>
            ))}
          </dl>
        </SurfacePanel>
      ))}
      {state.phase === 'review' && state.message && <p role="alert">{state.message}</p>}
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" disabled={saving} onClick={review.accept}>
          {saving ? 'Saving…' : state.message ? 'Retry acceptance' : 'Accept and save draft'}
        </Button>
        <Button disabled={saving} onClick={onReject}>Reject proposal</Button>
      </div>
    </>
  );
}

export function AgentReview({ onReject, onSaved }: { onReject: () => void; onSaved: (id: string) => void }) {
  const review = useAgentReview(onSaved);
  const { state, objective, planner, generating, saving, reviewing, available, generate, invalidate } = review;
  if (state.phase === 'saved') return <p role="status">Draft saved. Opening Studio…</p>;
  return (
    <section className="space-y-4 max-w-5xl mx-auto [overflow-wrap:anywhere]">
      <SectionHeader
        title="Engineering Agent"
        description="Review a proposed experiment before saving it to the Registry. Proposals expire after 30 minutes."
      />
      <SurfacePanel className="p-5 space-y-4">
        <PlannerChoice review={review} onChange={review.changePlanner} />
        <label className="block text-sm">
          Engineering objective
          <textarea rows={reviewing ? 2 : 4} value={objective} disabled={saving}
            onChange={(event) => review.edit(event.target.value)}
            placeholder="Compare emergency braking distances on a wet road at different speeds."
            className="block mt-2 w-full p-3 rounded border border-slate-700 bg-[#090f1a] text-white" />
        </label>
        {reviewing ? (
          <p className="text-xs text-slate-400">Changing the objective or planner clears this review.</p>
        ) : (
          <>
            {planner === 'gemini' && <p className="text-xs text-slate-300">Generation sends this objective to Google Gemini.</p>}
            {state.phase === 'error' && <p role="alert" className="text-rose-300">{state.message}</p>}
            {generating ? (
              <div className="flex flex-wrap items-center gap-3">
                <p role="status">Generating and validating the proposal…</p>
                <Button onClick={invalidate}>Cancel generation</Button>
              </div>
            ) : (
              <Button variant="primary" disabled={!objective.trim() || (planner === 'gemini' && !available)}
                onClick={generate}>Generate proposal</Button>
            )}
          </>
        )}
      </SurfacePanel>
      <ProposalPanel review={review} onReject={onReject} />
    </section>
  );
}
