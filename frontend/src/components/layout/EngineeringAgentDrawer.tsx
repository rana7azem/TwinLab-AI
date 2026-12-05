import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bot, Maximize2, Send, ShieldCheck, Wrench, X } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { useTwinLabNavigation } from '../../hooks/useTwinLabNavigation';
import { Button } from '../ui/Primitives';

export const EngineeringAgentDrawer: React.FC<{ currentViewTitle: string }> = ({
  currentViewTitle,
}) => {
  const navigate = useNavigate();
  const { activeExperiment, activeRun, agentMessages, sendAgentPrompt, setAgentDrawerOpen } = useTwinLab();
  const { submitDraftToStudio } = useTwinLabNavigation();

  const [input, setInput] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    void sendAgentPrompt(input);
    setInput('');
  };

  return (
    <aside
      aria-label="Engineering AI Agent Side Panel"
      className="flex flex-col h-full bg-[#090D15] border-l border-slate-800/90"
    >
      <div className="px-4 h-14 border-b border-slate-800/90 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <Bot className="w-4 h-4 text-cyan-400 shrink-0" />
          <span className="text-sm font-semibold text-slate-100 truncate">Engineering AI Agent</span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={() => {
              navigate('/assistant');
              setAgentDrawerOpen(false);
            }}
            title="Expand full Engineering AI workspace"
            aria-label="Expand full Engineering AI workspace"
            className="p-1.5 text-slate-400 hover:text-slate-100 rounded hover:bg-slate-800/60 cursor-pointer"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setAgentDrawerOpen(false)}
            aria-label="Close Engineering AI Agent panel"
            className="p-1.5 text-slate-400 hover:text-slate-100 rounded hover:bg-slate-800/60 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="px-4 py-2.5 bg-[#0C121D] border-b border-slate-800/80 text-xs space-y-1 shrink-0">
        <div className="flex items-center justify-between text-slate-400">
          <span>Active Context</span>
          <span className="font-mono text-cyan-300">{activeExperiment?.code ?? 'No Experiment'}</span>
        </div>
        <div className="text-slate-200 font-medium truncate">
          {currentViewTitle} · {activeRun?.id ?? 'No Run'}
        </div>
      </div>

      {(activeRun || activeExperiment) && (
        <div className="px-4 py-2 border-b border-slate-800/70 flex flex-wrap gap-1.5 shrink-0">
          {activeRun && (
            <button
              type="button"
              onClick={() =>
                void sendAgentPrompt(
                  `Explain why ${activeRun.id} (${activeRun.speedKmh} km/h, friction ${activeRun.friction.toFixed(2)}) behaved as ${activeRun.kpis.outcome} and recommend a follow-up.`
                )
              }
              className="px-2.5 py-1 rounded text-[11px] bg-[#121A29] hover:bg-[#172236] border border-slate-800 text-cyan-300 cursor-pointer"
            >
              Explain {activeRun.id}
            </button>
          )}
          {activeExperiment && (
            <button
              type="button"
              onClick={() =>
                void sendAgentPrompt(
                  `Propose a narrowed follow-up sweep for ${activeExperiment.code} focusing on unsafe wet-road braking margins.`
                )
              }
              className="px-2.5 py-1 rounded text-[11px] bg-[#121A29] hover:bg-[#172236] border border-slate-800 text-slate-200 cursor-pointer"
            >
              Propose Follow-Up
            </button>
          )}
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-4 space-y-3.5">
        {agentMessages.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            Ask Engineering AI to draft an experiment or analyze a recorded run.
          </div>
        ) : (
          agentMessages.map((msg) => (
          <div
            key={msg.id}
            className={`p-3 rounded-md border text-xs ${
              msg.role === 'engineer'
                ? 'bg-[#121C2E] border-slate-700/80 ml-4'
                : 'bg-[#070A10] border-slate-800/90'
            }`}
          >
            <div className="flex items-center justify-between text-[11px] text-slate-400 mb-1.5">
              <span className="font-medium text-slate-200">
                {msg.role === 'engineer' ? 'Engineer' : 'Engineering AI'}
              </span>
              <span className="font-mono">{msg.timestamp}</span>
            </div>
            <p className="text-slate-200 leading-relaxed">{msg.content}</p>

            {msg.toolCalls && msg.toolCalls.length > 0 && (
              <div className="mt-2.5 pt-2 border-t border-slate-800/80 space-y-1">
                <div className="text-[10px] text-slate-400 inline-flex items-center gap-1">
                  <Wrench className="w-3 h-3 text-cyan-400" />
                  <span>Proposed Actions</span>
                </div>
                {msg.toolCalls.map((tc, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between gap-2 px-2 py-1 rounded bg-[#0E1522] font-mono text-[10.5px]"
                  >
                    <span className="text-cyan-300 truncate">{tc.tool}</span>
                    <span
                      className={
                        tc.status === 'BLOCKED_REQUIRES_APPROVAL'
                          ? 'text-amber-400 shrink-0'
                          : 'text-emerald-400 shrink-0'
                      }
                    >
                      {tc.status === 'BLOCKED_REQUIRES_APPROVAL' ? 'Gate' : 'Valid'}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {msg.proposedExperimentDraft && (
              <div className="mt-3 p-2.5 rounded bg-[#101827] border border-cyan-800/60 space-y-2">
                <div className="font-medium text-cyan-300 text-[11px]">
                  Draft: {msg.proposedExperimentDraft.title}
                </div>
                <div className="font-mono text-[10.5px] text-slate-300 tabular-nums">
                  {msg.proposedExperimentDraft.speedMin}–{msg.proposedExperimentDraft.speedMax} km/h · μ{' '}
                  {msg.proposedExperimentDraft.frictionMin}–{msg.proposedExperimentDraft.frictionMax} ·{' '}
                  {msg.proposedExperimentDraft.targetRuns} runs
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  className="w-full"
                  onClick={() => void submitDraftToStudio(msg.proposedExperimentDraft!)}
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Send to Studio Gate</span>
                </Button>
              </div>
            )}
          </div>
          ))
        )}
      </div>

      <form onSubmit={handleSubmit} className="p-3 border-t border-slate-800/90 bg-[#0B101A] shrink-0">
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about current run or draft experiment..."
            aria-label="Prompt Engineering AI Agent"
            className="flex-1 min-w-0 bg-[#070A10] border border-slate-700 rounded-md px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          />
          <Button type="submit" variant="primary" size="sm" aria-label="Send prompt">
            <Send className="w-3.5 h-3.5" />
          </Button>
        </div>
      </form>
    </aside>
  );
};
