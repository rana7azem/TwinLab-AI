import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Bot, Send, ShieldCheck } from 'lucide-react';
import { Button, SectionHeader, SurfacePanel } from '../../components/ui/Primitives';
import {
  PlannerChoice, ProposalPanel, plannerLabels, useAgentReview,
} from '../experiments/components/AgentReview';

const QUICK_PROMPTS = [
  'Test emergency braking on a wet road at 30, 50 and 70 km/h with friction coefficients 0.3, 0.5 and 0.7.',
  'Compare stopping distance at different visibility distances in dense fog.',
  'Evaluate following distances of 10, 20 and 30 m behind a lead vehicle travelling at 50 km/h.',
];

interface Turn {
  objective: string;
  reply: string;
}

function ConversationTurn({ objective, reply }: Turn) {
  return (
    <>
      <div className="p-4 rounded-md border bg-[#121C2E] border-slate-700/80 sm:ml-8">
        <p className="font-medium text-xs text-slate-200 mb-2">Engineer</p>
        <p className="whitespace-pre-wrap text-sm leading-relaxed">{objective}</p>
      </div>
      <div className="p-4 rounded-md border bg-[#070A10] border-slate-800 sm:mr-4">
        <p className="flex gap-1.5 items-center font-medium text-xs text-slate-200 mb-2">
          <Bot size={14} className="text-cyan-400" /> Engineering AI Agent
        </p>
        <p className="text-sm text-slate-300 leading-relaxed">{reply}</p>
      </div>
    </>
  );
}

export function AssistantPage() {
  const navigate = useNavigate();
  const review = useAgentReview((id) => navigate('/experiments?mode=live&draft=' + id));
  const { objective, planner, state, generating, saving, reviewing } = review;
  const [history, setHistory] = useState<Turn[]>([]);
  const conversation = useRef<HTMLDivElement>(null);
  const reply = state.phase === 'review' || state.phase === 'saving'
    ? plannerLabels[state.planner] + (state.model ? ' · ' + state.model : '') +
      ' proposed ' + state.draft.specification.executionPlan?.runCount +
      ' runs. Review the parameters and metrics before accepting.'
    : generating ? 'Generating and validating your proposal…'
    : state.phase === 'error' ? state.message : '';

  useEffect(() => {
    const panel = conversation.current;
    if (panel) panel.scrollTop = panel.scrollHeight;
  }, [history, reply]);

  // Transcript entries are display-only. Only the current F9 review holds a receipt.
  function archive(outcome?: string) {
    if (!reply) return;
    const text = outcome ?? (generating ? 'Generation cancelled.' : reviewing ? reply + ' Review cleared.' : reply);
    setHistory((turns) => [...turns, { objective: objective.trim(), reply: text }]);
  }

  function edit(value: string) {
    archive();
    review.edit(value);
  }

  return (
    <div className="space-y-6 [overflow-wrap:anywhere]">
      <SectionHeader title="Engineering AI Assistant"
        description="Describe an engineering objective, review the proposed experiment and save an accepted draft to Studio." />
      <div className="flex gap-3 rounded-md border border-slate-700/80 bg-[#131B29] px-4 py-3 text-xs text-slate-300">
        <ShieldCheck size={16} className="shrink-0 text-cyan-400" />
        <p><strong className="text-cyan-300">Live experiment drafts</strong> · Each request uses only the current objective.
          Proposals expire after 30 minutes. Acceptance saves a draft without running a simulation.</p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-7 min-w-0 space-y-4">
          <SurfacePanel className="p-5 bg-[#0B101A]">
            <div ref={conversation} role="log" aria-label="Objective history" className="space-y-4 max-h-[420px] overflow-y-auto">
              {!history.length && !reply && (
                <div className="py-8 text-center text-sm text-slate-400">
                  <Bot size={24} className="mx-auto mb-3 text-cyan-400" />
                  Describe a driving scenario, parameter samples with units and the metrics you want to compare.
                </div>
              )}
              {history.map((turn, index) => <ConversationTurn key={index} {...turn} />)}
              {reply && <ConversationTurn objective={objective.trim()} reply={reply} />}
            </div>
          </SurfacePanel>
          <SurfacePanel className="p-4 space-y-4 bg-[#0B101A]">
            <PlannerChoice review={review} onChange={(value) => { archive(); review.changePlanner(value); }} />
            <form className="space-y-3" onSubmit={(event) => {
              event.preventDefault();
              if (!reviewing && !generating && objective.trim()) {
                archive();
                review.generate();
              }
            }}>
              <textarea rows={3} aria-label="Engineering objective prompt"
                value={objective} onChange={(event) => edit(event.target.value)} disabled={saving}
                placeholder="Enter an engineering objective…"
                className="block w-full bg-[#070A10] border border-slate-700 rounded-md px-3.5 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400" />
              <div className="flex items-center justify-between flex-wrap gap-3">
                <p className="text-xs text-slate-400 flex-1 min-w-40">
                  {reviewing ? 'Editing the objective or planner clears this review.'
                    : planner === 'gemini' ? 'Generation sends this objective to Google Gemini.' : 'Uses offline templates.'}
                </p>
                {generating ? (
                  <Button key="cancel" type="button" onClick={() => { archive(); review.invalidate(); }}>Cancel generation</Button>
                ) : reviewing ? (
                  <a href="#proposal" className="text-sm text-cyan-300 xl:hidden">Review proposal ↓</a>
                ) : (
                  <Button key="submit" type="submit" variant="primary" disabled={!objective.trim() || state.phase === 'saved'}>
                    <Send size={16} /> Formulate Draft
                  </Button>
                )}
              </div>
            </form>
            {!reviewing && !generating && (
              <div className="flex flex-col items-start gap-2">
                <span className="text-[11px] text-slate-400">Sample prompts</span>
                {QUICK_PROMPTS.map((prompt) => (
                  <button key={prompt} type="button" onClick={() => edit(prompt)}
                    className="text-xs text-cyan-400 hover:text-cyan-300 underline underline-offset-2 text-left cursor-pointer">
                    {prompt}
                  </button>
                ))}
              </div>
            )}
          </SurfacePanel>
        </div>

        <aside id="proposal" aria-label="Proposal review" className="xl:col-span-5 min-w-0 space-y-4 scroll-mt-20">
          {reviewing ? (
            <ProposalPanel review={review} onReject={() => {
              archive(state.phase === 'review' && state.message
                ? 'Review dismissed. Check the Registry for any previously submitted draft.'
                : 'Proposal rejected. No draft was saved.');
              review.edit('');
            }} />
          ) : (
            <SurfacePanel className="p-5 space-y-3 bg-[#0B101A] border-cyan-800/60">
              <h3 className="font-semibold text-sm text-cyan-300">Proposed experiment</h3>
              <p className="text-sm text-slate-400" role="status">
                {generating ? 'Waiting for the validated draft…' : state.phase === 'saved' ? 'Opening Studio…'
                  : 'No proposal awaiting review.'}
              </p>
            </SurfacePanel>
          )}
          <SurfacePanel className="p-5 space-y-3 bg-[#0B101A]">
            <h3 className="text-sm font-semibold">Engineer review checklist</h3>
            <ol className="space-y-2">
              {['Confirm scenario conditions and the objective.', 'Check sample values, units, metrics and run budget.',
                'Accept only the draft you want to save.'].map((item, index) => (
                <li key={item} className="flex gap-3 px-3 py-2 rounded text-xs border border-slate-800 bg-[#070A10] text-slate-300">
                  <span className="shrink-0 font-mono text-slate-500">0{index + 1}</span>{item}
                </li>
              ))}
            </ol>
            <Button size="sm" className="w-full" disabled={saving} onClick={() => navigate('/experiments?mode=live')}>
              Open Experiments Registry <ArrowRight size={14} />
            </Button>
          </SurfacePanel>
        </aside>
      </div>
    </div>
  );
}
