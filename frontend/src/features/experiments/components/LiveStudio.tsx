import { useEffect, useRef, useState } from 'react';
import { Button, SectionHeader, SurfacePanel } from '../../../components/ui/Primitives';
import type { ExperimentResponse } from '../../../lib/experimentApi';
import { errorText, isConflict, liveDrafts, reconcile, toForm } from '../services/liveDrafts';
import type { DraftForm, ScenarioForm } from '../services/liveDrafts';

const input =
  'mt-1 block w-full rounded border border-slate-700 bg-[#090f1a] p-2 text-sm text-white focus:border-cyan-400';
const fields = {
  title: 'Title',
  objective: 'Objective',
  description: 'Description',
  family: 'Scenario family',
  metrics: 'Evaluation metrics',
  runs: 'Planned runs',
  method: 'Variation method',
  scenarios: 'Scenarios',
};
const scenarioFields = {
  name: 'Scenario name',
  environment: 'Environment',
  weather: 'Weather',
  roadSurface: 'Road surface',
  trafficLevel: 'Traffic level',
};

function ScenarioEditor({
  scenario,
  update,
}: {
  scenario: ScenarioForm;
  update: (value: ScenarioForm) => void;
}) {
  return (
    <div className="grid sm:grid-cols-2 gap-3">
      {Object.entries(scenarioFields).map(([key, label]) => (
        <label key={key}>
          {label}
          <input
            className={input}
            value={scenario[key as keyof ScenarioForm] ?? ''}
            onChange={(e) => update({ ...scenario, [key]: e.target.value })}
          />
        </label>
      ))}
      <label className="sm:col-span-2">
        Parameter definitions (JSON)
        <textarea
          rows={5}
          className={input + ' font-mono'}
          value={scenario.parameters}
          onChange={(e) => update({ ...scenario, parameters: e.target.value })}
        />
        <span className="text-slate-400">Use a numeric list or a min/max range per parameter.</span>
      </label>
    </div>
  );
}

type Field = keyof DraftForm;

function Comparison({
  latest,
  local,
  apply,
}: {
  latest: ExperimentResponse;
  local: DraftForm;
  apply: (form: DraftForm) => void;
}) {
  const remote = toForm(latest.specification);
  const [keep, setKeep] = useState<Field[]>([]);
  const differences = (Object.keys(fields) as Field[]).filter(
    (key) => JSON.stringify(remote[key]) !== JSON.stringify(local[key]),
  );
  return (
    <div className="space-y-3">
      <p>
        Server revision {latest.specificationVersion}. Check the local values you want to keep. Unchecked
        fields will use the server values. Review before saving.
      </p>
      {differences.map((key) => (
        <div key={key} className="space-y-2 border-t border-amber-900 pt-2">
          <label>
            <input
              type="checkbox"
              checked={keep.includes(key)}
              onChange={(e) => setKeep(e.target.checked ? [...keep, key] : keep.filter((k) => k !== key))}
            />{' '}
            Keep local {fields[key]}
          </label>
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            {[
              ['Local', local[key]],
              ['Server', remote[key]],
            ].map(([label, value]) => (
              <div key={String(label)}>
                {String(label)}
                <pre className="whitespace-pre-wrap break-all text-slate-200">
                  {JSON.stringify(value, null, 2) ?? '—'}
                </pre>
              </div>
            ))}
          </div>
        </div>
      ))}
      <Button onClick={() => apply(reconcile(remote, local, keep))}>Apply selections for review</Button>
    </div>
  );
}

export function LiveStudio({
  initial,
  onCreated,
}: {
  initial: ExperimentResponse | null;
  onCreated: (id: string) => void;
}) {
  const [base, setBase] = useState(initial);
  const [form, setForm] = useState(() => toForm(initial?.specification));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [conflict, setConflict] = useState(false);
  const [latest, setLatest] = useState<ExperimentResponse>();
  const mounted = useRef(false);
  const feedback = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (error || conflict || notice) feedback.current?.scrollIntoView({ block: 'center' });
  }, [error, conflict, notice, latest]);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const edit = (change: Partial<DraftForm>) => {
    setNotice('');
    setForm({ ...form, ...change });
  };

  async function save() {
    if (busy || conflict) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const saved = await liveDrafts.save(form, base);
      if (!mounted.current) return;
      if (!base) {
        onCreated(saved.id);
        return;
      }
      setBase(saved);
      setForm(toForm(saved.specification));
      setNotice('Saved revision ' + saved.specificationVersion);
    } catch (e) {
      if (base && isConflict(e)) setConflict(true);
      else setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function compare() {
    if (!base) return;
    setBusy(true);
    setError('');
    try {
      setLatest(await liveDrafts.get(base.id));
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <SectionHeader
        title="Experiment Studio"
        description={
          base
            ? (base.sourceType === 'ai_drafted' ? 'AI drafted · ' : '') +
              base.id +
              ' · Revision ' +
              base.specificationVersion
            : 'New draft · Save to create a persistent experiment.'
        }
      />
      <div ref={feedback} className="space-y-3">
        {conflict && (
          <SurfacePanel className="p-4 space-y-3 text-sm text-amber-200">
            <p role="alert">Another revision was saved. Your local edits are still here.</p>
            {latest ? (
              <Comparison
                latest={latest}
                local={form}
                apply={(merged) => {
                  setForm(merged);
                  setBase(latest);
                  setLatest(undefined);
                  setConflict(false);
                  setNotice('Review your selections, then save to publish changes.');
                }}
              />
            ) : (
              <Button disabled={busy} onClick={compare}>
                Refresh and compare
              </Button>
            )}
          </SurfacePanel>
        )}
        {error && (
          <p role="alert" className="text-sm text-rose-300">
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="text-sm text-cyan-300">
            {notice}
          </p>
        )}
      </div>
      <fieldset
        className="space-y-4 text-sm text-slate-300"
        disabled={busy || conflict || (!!base && base.status !== 'DRAFT')}
      >
        <SurfacePanel className="p-5 space-y-3">
          <label className="block">
            Title
            <input className={input} value={form.title} onChange={(e) => edit({ title: e.target.value })} />
          </label>
          <label className="block">
            Objective (required)
            <textarea
              className={input}
              rows={3}
              value={form.objective}
              onChange={(e) => edit({ objective: e.target.value })}
            />
          </label>
          <label className="block">
            Description
            <textarea
              className={input}
              value={form.description ?? ''}
              onChange={(e) => edit({ description: e.target.value })}
            />
          </label>
        </SurfacePanel>
        <SurfacePanel className="p-5 space-y-4">
          <label className="block">
            Scenario family
            <input className={input} value={form.family} onChange={(e) => edit({ family: e.target.value })} />
          </label>
          {form.scenarios.map((scenario, index) => (
            <div className="space-y-3 border-t border-slate-800 pt-3" key={index}>
              <div className="flex justify-between items-center">
                <strong>Scenario {index + 1}</strong>
                <Button
                  size="sm"
                  onClick={() => edit({ scenarios: form.scenarios.filter((_, i) => i !== index) })}
                >
                  Remove
                </Button>
              </div>
              <ScenarioEditor
                scenario={scenario}
                update={(value) =>
                  edit({
                    scenarios: form.scenarios.map((item, i) => (i === index ? value : item)),
                  })
                }
              />
            </div>
          ))}
          <Button
            size="sm"
            onClick={() =>
              edit({
                scenarios: [
                  ...form.scenarios,
                  {
                    name: '',
                    parameters: '{"speedKmh": [30, 50, 70], "friction": {"min": 0.3, "max": 0.7}}',
                  },
                ],
              })
            }
          >
            Add braking scenario
          </Button>
        </SurfacePanel>
        <SurfacePanel className="grid sm:grid-cols-2 gap-4 p-5">
          <label>
            Planned runs
            <input
              className={input}
              type="number"
              min={1}
              value={form.runs}
              onChange={(e) => edit({ runs: e.target.value })}
            />
          </label>
          <label>
            Variation method
            <select
              className={input}
              value={form.method}
              onChange={(e) => edit({ method: e.target.value as DraftForm['method'] })}
            >
              <option value="">Unspecified</option>
              <option value="grid">Grid</option>
              <option value="random">Random</option>
            </select>
          </label>
          <label className="sm:col-span-2">
            Evaluation metrics (one per line)
            <textarea
              className={input}
              value={form.metrics.join('\n')}
              onChange={(e) => edit({ metrics: e.target.value.split('\n') })}
            />
          </label>
        </SurfacePanel>
        <Button variant="primary" onClick={save}>
          {busy ? 'Working…' : base ? 'Save changes' : 'Create draft'}
        </Button>
      </fieldset>
    </div>
  );
}
