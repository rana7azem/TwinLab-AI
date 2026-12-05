import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, BookOpen, Bot, Send, ShieldCheck, Wrench } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { Button, DemoOriginNotice, SectionHeader, SurfacePanel } from '../../components/ui/Primitives';

const QUICK_PROMPTS = [
  'Test emergency braking on a wet road between 50 and 80 km/h with low friction.',
  'Find where occluded pedestrian crossing fails in rain for the baseline driver.',
  'Evaluate highway cut-in safety margin under dense fog.',
];

const DRAFT_GUARDRAILS = [
  { id: 1, title: 'Objective & Success Criteria', role: 'Linked to measurable KPIs' },
  { id: 2, title: 'Engineering Memory Cross-Check', role: 'Prior failure runs referenced' },
  { id: 3, title: 'Scenario & Road Geometry', role: 'Mapped to CARLA town profile' },
  { id: 4, title: 'Physical Sweep Bounds', role: 'Speed & friction limits verified' },
  { id: 5, title: 'Engineer Approval Gate', role: 'Mandatory human review before queue', gate: true },
  { id: 6, title: 'Studio Editable Handoff', role: 'Full parameter control preserved' },
];

export const AssistantPage: React.FC = () => {
  const navigate = useNavigate();
  const { isMockMode, activeExperiment, agentMessages, sendAgentPrompt } = useTwinLab();
  const { submitDraftToStudio, openExperimentInStudio } = useTwinLabNavigation();

  const [input, setInput] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    void sendAgentPrompt(input);
    setInput('');
  };

  const latestProposedDraft = [...agentMessages]
    .reverse()
    .find((m) => m.proposedExperimentDraft)?.proposedExperimentDraft;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Engineering AI Assistant"
        description="Experiment formulation assistant: translates natural-language engineering objectives into validated, editable experiment drafts for review."
      />

      <DemoOriginNotice
        label={isMockMode ? 'Human-Gated AI Workflow · Mock Mode' : 'Human-Gated AI Workflow'}
        detail="Assistant proposals generate editable experiment drafts and pause at the Engineer Approval Gate before any simulation enters the execution queue."
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-7 space-y-4">
          <SurfacePanel className="p-5 space-y-4 max-h-[580px] overflow-y-auto bg-[#0B101A]">
            {agentMessages.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-400">
                Describe an autonomous vehicle testing goal below to generate a structured experiment draft.
              </div>
            ) : (
              agentMessages.map((msg) => (
              <div
                key={msg.id}
                className={`p-4 rounded-md border ${
                  msg.role === 'engineer'
                    ? 'bg-[#121C2E] border-slate-700/80 ml-0 sm:ml-8'
                    : 'bg-[#070A10] border-slate-800 mr-0 sm:mr-4'
                }`}
              >
                <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                  <span className="font-medium text-slate-200 inline-flex items-center gap-1.5">
                    {msg.role === 'agent' && <Bot className="w-3.5 h-3.5 text-cyan-400" />}
                    {msg.role === 'engineer' ? 'Engineer' : 'Engineering AI Agent'}
                  </span>
                  <div className="flex items-center gap-2 font-mono">
                    {msg.reasoningStage && <span className="text-cyan-400">{msg.reasoningStage}</span>}
                    <span>{msg.timestamp}</span>
                  </div>
                </div>

                <p className="text-sm text-slate-200 leading-relaxed">{msg.content}</p>

                {msg.toolCalls && msg.toolCalls.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-slate-800/80 space-y-1.5">
                    <div className="text-[11px] font-medium text-slate-400 inline-flex items-center gap-1.5">
                      <Wrench className="w-3 h-3 text-cyan-400" />
                      <span>Proposed Experiment Actions</span>
                    </div>
                    {msg.toolCalls.map((tc, i) => (
                      <div
                        key={i}
                        className="flex flex-wrap items-center justify-between gap-2 px-2.5 py-1.5 rounded bg-[#0E1522] text-xs font-mono"
                      >
                        <span className="text-cyan-300">
                          {tc.tool} <span className="text-slate-400">{tc.args}</span>
                        </span>
                        <span
                          className={
                            tc.status === 'BLOCKED_REQUIRES_APPROVAL' ? 'text-amber-400' : 'text-emerald-400'
                          }
                        >
                          {tc.status === 'BLOCKED_REQUIRES_APPROVAL' ? 'Approval Required' : tc.note}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {msg.memoryCitations && msg.memoryCitations.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-slate-800/80 space-y-1">
                    <div className="text-[11px] font-medium text-slate-400 inline-flex items-center gap-1.5">
                      <BookOpen className="w-3 h-3 text-slate-400" />
                      <span>Engineering Memory Context</span>
                    </div>
                    {msg.memoryCitations.map((mem, idx) => (
                      <div key={idx} className="text-xs text-slate-300">
                        <span className="font-mono text-cyan-400 mr-1.5">{mem.experimentCode}:</span>
                        {mem.finding}
                      </div>
                    ))}
                  </div>
                )}
              </div>
              ))
            )}
          </SurfacePanel>

          <SurfacePanel className="p-4 space-y-3 bg-[#0B101A]">
            <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Enter an engineering goal (e.g. Find where emergency braking fails on wet asphalt)..."
                aria-label="Engineering objective prompt"
                className="flex-1 bg-[#070A10] border border-slate-700 rounded-md px-3.5 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              />
              <Button type="submit" variant="primary" size="md">
                <Send className="w-4 h-4" />
                <span>Formulate Draft</span>
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className="text-[11px] text-slate-400">Sample prompts:</span>
              {QUICK_PROMPTS.map((q, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setInput(q)}
                  className="text-xs text-cyan-400 hover:text-cyan-300 underline underline-offset-2 text-left cursor-pointer"
                >
                  {q}
                </button>
              ))}
            </div>
          </SurfacePanel>
        </div>

        <div className="xl:col-span-5 space-y-6">
          {latestProposedDraft && (
            <SurfacePanel className="p-5 space-y-4 bg-[#0B101A] border-cyan-800/60">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-cyan-300">Latest AI-Proposed Draft</span>
                <span className="font-mono text-amber-300">Awaiting Human Gate</span>
              </div>
              <div>
                <div className="text-sm font-semibold text-slate-100">{latestProposedDraft.title}</div>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">{latestProposedDraft.objective}</p>
              </div>
              <div className="grid grid-cols-2 gap-2.5 p-3 rounded bg-[#070A10] border border-slate-800 text-xs font-mono tabular-nums text-slate-200">
                <div>
                  Speed: {latestProposedDraft.speedMin}–{latestProposedDraft.speedMax} km/h
                </div>
                <div>
                  Friction: {latestProposedDraft.frictionMin}–{latestProposedDraft.frictionMax} μ
                </div>
                <div>Weather: {latestProposedDraft.weather}</div>
                <div>Runs: {latestProposedDraft.targetRuns}</div>
              </div>
              <Button
                variant="primary"
                size="sm"
                className="w-full"
                onClick={() => void submitDraftToStudio(latestProposedDraft)}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Send Draft to Studio Approval Gate</span>
              </Button>
            </SurfacePanel>
          )}

          <SurfacePanel className="p-5 space-y-3 bg-[#0B101A]">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-100">Experiment Readiness & Safety Guardrails</h3>
              <span className="text-[11px] font-mono text-slate-400">
                Active: {activeExperiment?.code ?? 'None'}
              </span>
            </div>
            <ol className="space-y-2">
              {DRAFT_GUARDRAILS.map((st) => (
                <li
                  key={st.id}
                  className={`flex items-center justify-between gap-2 px-3 py-2 rounded text-xs border ${
                    st.gate
                      ? 'bg-[#17140B] border-amber-800/50 text-amber-200'
                      : 'bg-[#070A10] border-slate-800/80 text-slate-300'
                  }`}
                >
                  <span>
                    <span className="font-mono text-slate-500 mr-2">0{st.id}</span>
                    <span className="font-medium">{st.title}</span>
                  </span>
                  <span className="text-[11px] text-slate-400">{st.role}</span>
                </li>
              ))}
            </ol>
            {activeExperiment ? (
              <Button
                variant="secondary"
                size="sm"
                className="w-full"
                onClick={() => openExperimentInStudio(activeExperiment.id)}
              >
                <span>Inspect {activeExperiment.code} in Studio</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            ) : (
              <Button
                variant="secondary"
                size="sm"
                className="w-full"
                onClick={() => navigate('/experiments')}
              >
                <span>Open Experiments Registry</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Button>
            )}
          </SurfacePanel>
        </div>
      </div>
    </div>
  );
};
