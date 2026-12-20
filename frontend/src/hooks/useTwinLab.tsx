import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { assistantService } from '../features/assistant/services/assistantService';
import { experimentsService } from '../features/experiments/services/experimentsService';
import { scenariosService } from '../features/scenarios/services/scenariosService';
import { simulationService } from '../features/simulation/services/simulationService';
import {
  applyCandidateReviewToSession,
  buildDraftExperiment,
  computeApprovalPayload,
  computeValidationResult,
  type DraftExperimentInput,
} from '../lib/experimentLogic';
import { formatTimestampNow } from '../lib/format';
import type {
  AgentMessage,
  EngineeringMemoryEntry,
  Experiment,
  ExperimentLifecycleState,
  GenerationStage,
  LoopActivityEvent,
  RedTeamSession,
  ScenarioDefinition,
  SimulationRun,
  WorkspaceAlert,
} from '../lib/types';
import { evaluateValidationChecks } from '../lib/validation';
import { ApiError, USE_MOCK_DATA } from '../services/api';
import {
  INITIAL_AGENT_MESSAGES,
  INITIAL_ALERTS,
  INITIAL_ENGINEERING_MEMORY,
  INITIAL_EXPERIMENTS,
  INITIAL_LOOP_ACTIVITY,
  INITIAL_RED_TEAM_SESSION,
  INITIAL_RUNS,
  INITIAL_SCENARIOS,
} from '../services/mockData';
import { workspaceService } from '../services/workspaceService';

export interface FeedbackMessage {
  id: string;
  tone: 'success' | 'warning' | 'error' | 'info';
  title: string;
  detail?: string;
}

interface TwinLabContextValue {
  isMockMode: boolean;
  experiments: Experiment[];
  scenarios: ScenarioDefinition[];
  runs: SimulationRun[];
  redTeamSession: RedTeamSession | null;
  redTeamLoading: boolean;
  redTeamError: string | null;
  reloadRedTeamSession: () => Promise<void>;
  agentMessages: AgentMessage[];
  memoryEntries: EngineeringMemoryEntry[];
  alerts: WorkspaceAlert[];
  loopActivity: LoopActivityEvent[];
  isLoading: boolean;
  loadError: string | null;
  reloadWorkspace: () => Promise<void>;

  activeExperimentId: string;
  setActiveExperimentId: (id: string) => void;
  activeExperiment: Experiment | null;
  activeRunId: string;
  setActiveRunId: (id: string) => void;
  selectRun: (runId: string) => void;
  activeRun: SimulationRun | null;
  feedback: FeedbackMessage | null;
  dismissFeedback: () => void;
  notify: (tone: FeedbackMessage['tone'], title: string, detail?: string) => void;
  agentDrawerOpen: boolean;
  setAgentDrawerOpen: (open: boolean) => void;
  toggleAgentDrawer: () => void;
  studioFocusMode: boolean;
  setStudioFocusMode: (open: boolean) => void;

  updateLocalDraftExperiment: (exp: Experiment) => void;
  createOrUpdateExperiment: (
    exp: Experiment,
    options?: { silentSuccess?: boolean }
  ) => Promise<Experiment | null>;
  startLocalUnsavedDraft: (draft?: Partial<DraftExperimentInput>) => Experiment;
  createDraftExperiment: (draft: DraftExperimentInput) => Promise<Experiment | null>;
  validateExperiment: (experimentId: string, expOverride?: Experiment) => Promise<boolean>;
  approveAndQueueExperiment: (experimentId: string, expOverride?: Experiment) => Promise<Experiment | null>;
  setExperimentStatus: (experimentId: string, status: ExperimentLifecycleState) => void;
  duplicateScenario: (scenarioId: string) => Promise<ScenarioDefinition | null>;
  generateScenarioVariant: (
    baseScenarioId: string,
    stage: GenerationStage
  ) => Promise<ScenarioDefinition | null>;
  sendAgentPrompt: (prompt: string) => Promise<void>;
  reviewRedTeamCandidate: (
    candidateId: string,
    decision: 'APPROVED_FOR_QUEUE' | 'DISMISSED'
  ) => Promise<void>;
}

const TwinLabContext = createContext<TwinLabContextValue | null>(null);

export const TwinLabProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [experiments, setExperiments] = useState<Experiment[]>(() =>
    USE_MOCK_DATA ? INITIAL_EXPERIMENTS.map((e) => ({ ...e, isPersisted: true })) : []
  );
  const [scenarios, setScenarios] = useState<ScenarioDefinition[]>(() => (USE_MOCK_DATA ? INITIAL_SCENARIOS : []));
  const [runs, setRuns] = useState<SimulationRun[]>(() => (USE_MOCK_DATA ? INITIAL_RUNS : []));
  const [redTeamSession, setRedTeamSession] = useState<RedTeamSession | null>(() =>
    USE_MOCK_DATA ? INITIAL_RED_TEAM_SESSION : null
  );
  const [redTeamLoading, setRedTeamLoading] = useState<boolean>(false);
  const [redTeamError, setRedTeamError] = useState<string | null>(null);
  const [agentMessages, setAgentMessages] = useState<AgentMessage[]>(() =>
    USE_MOCK_DATA ? INITIAL_AGENT_MESSAGES : []
  );
  const [memoryEntries, setMemoryEntries] = useState<EngineeringMemoryEntry[]>(() =>
    USE_MOCK_DATA ? INITIAL_ENGINEERING_MEMORY : []
  );
  const [alerts, setAlerts] = useState<WorkspaceAlert[]>(() => (USE_MOCK_DATA ? INITIAL_ALERTS : []));
  const [loopActivity, setLoopActivity] = useState<LoopActivityEvent[]>(() =>
    USE_MOCK_DATA ? INITIAL_LOOP_ACTIVITY : []
  );
  const [isLoading, setIsLoading] = useState<boolean>(!USE_MOCK_DATA);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [activeExperimentId, setActiveExperimentId] = useState<string>(() =>
    USE_MOCK_DATA ? (INITIAL_EXPERIMENTS[0]?.id ?? '') : ''
  );
  const [activeRunId, setActiveRunId] = useState<string>(() =>
    USE_MOCK_DATA ? (INITIAL_RUNS[0]?.id ?? '') : ''
  );
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);
  const [agentDrawerOpen, setAgentDrawerOpen] = useState<boolean>(false);
  const [studioFocusMode, setStudioFocusMode] = useState<boolean>(false);

  const experimentsRef = useRef<Experiment[]>(experiments);
  experimentsRef.current = experiments;
  const scenariosRef = useRef<ScenarioDefinition[]>(scenarios);
  scenariosRef.current = scenarios;
  const runsRef = useRef<SimulationRun[]>(runs);
  runsRef.current = runs;

  const workspaceAbortRef = useRef<AbortController | null>(null);
  const workspaceReqSeqRef = useRef(0);
  const redTeamAbortRef = useRef<AbortController | null>(null);
  const redTeamReqSeqRef = useRef(0);
  const saveSeqRef = useRef<Map<string, number>>(new Map());

  const notify = useCallback((tone: FeedbackMessage['tone'], title: string, detail?: string) => {
    setFeedback({ id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`, tone, title, detail });
  }, []);

  const dismissFeedback = useCallback(() => setFeedback(null), []);

  const activeExperiment = useMemo<Experiment | null>(() => {
    if (experiments.length === 0) return null;
    return experiments.find((e) => e.id === activeExperimentId) ?? experiments[0] ?? null;
  }, [experiments, activeExperimentId]);

  const activeRun = useMemo<SimulationRun | null>(() => {
    if (runs.length === 0) return null;
    const exact = runs.find((r) => r.id === activeRunId);
    if (exact) return exact;
    const forExp = activeExperiment ? runs.find((r) => r.experimentId === activeExperiment.id) : undefined;
    return forExp ?? runs[0] ?? null;
  }, [runs, activeRunId, activeExperiment]);

  const selectRun = useCallback((runId: string) => {
    setActiveRunId(runId);
    const matchedRun = runsRef.current.find((r) => r.id === runId);
    if (matchedRun) {
      setActiveExperimentId(matchedRun.experimentId);
    }
  }, []);

  const reloadWorkspace = useCallback(async () => {
    if (USE_MOCK_DATA) {
      setIsLoading(false);
      setLoadError(null);
      return;
    }

    workspaceAbortRef.current?.abort();
    const controller = new AbortController();
    workspaceAbortRef.current = controller;
    const reqId = ++workspaceReqSeqRef.current;

    setIsLoading(true);
    setLoadError(null);

    try {
      const useWorkspaceFallbackForUnsupportedEndpoint = async <T,>(
        request: Promise<T>,
        fallback: T
      ): Promise<T> => {
        try {
          return await request;
        } catch (err) {
          if (err instanceof ApiError && err.status === 404) {
            return fallback;
          }
          throw err;
        }
      };

      const [expList, scenList, runList, messages, memory, alertList, activity] = await Promise.all([
        useWorkspaceFallbackForUnsupportedEndpoint(
          experimentsService.list(controller.signal),
          INITIAL_EXPERIMENTS
        ),
        useWorkspaceFallbackForUnsupportedEndpoint(scenariosService.list(controller.signal), INITIAL_SCENARIOS),
        useWorkspaceFallbackForUnsupportedEndpoint(simulationService.listRuns(controller.signal), INITIAL_RUNS),
        useWorkspaceFallbackForUnsupportedEndpoint(
          assistantService.listMessages(controller.signal),
          INITIAL_AGENT_MESSAGES
        ),
        useWorkspaceFallbackForUnsupportedEndpoint(
          workspaceService.listEngineeringMemory(controller.signal),
          INITIAL_ENGINEERING_MEMORY
        ),
        useWorkspaceFallbackForUnsupportedEndpoint(workspaceService.listAlerts(controller.signal), INITIAL_ALERTS),
        useWorkspaceFallbackForUnsupportedEndpoint(
          workspaceService.listLoopActivity(controller.signal),
          INITIAL_LOOP_ACTIVITY
        ),
      ]);

      if (controller.signal.aborted || reqId !== workspaceReqSeqRef.current) return;

      const persistedExps = expList.map((e) => ({ ...e, isPersisted: true }));
      setExperiments(persistedExps);
      setScenarios(scenList);
      setRuns(runList);
      setAgentMessages(messages);
      setMemoryEntries(memory);
      setAlerts(alertList);
      setLoopActivity(activity);

      setActiveExperimentId((prev) =>
        persistedExps.some((e) => e.id === prev) ? prev : (persistedExps[0]?.id ?? '')
      );
      setActiveRunId((prev) =>
        runList.some((r) => r.id === prev) ? prev : (runList[0]?.id ?? '')
      );
    } catch (err) {
      if (controller.signal.aborted || reqId !== workspaceReqSeqRef.current) return;
      const msg = err instanceof Error ? err.message : 'Failed to load workspace data from backend';
      setLoadError(msg);
      notify('error', 'Backend workspace load failed', msg);
    } finally {
      if (reqId === workspaceReqSeqRef.current) {
        setIsLoading(false);
      }
    }
  }, [notify]);

  useEffect(() => {
    if (!USE_MOCK_DATA) {
      void reloadWorkspace();
    }
    return () => {
      workspaceAbortRef.current?.abort();
    };
  }, [reloadWorkspace]);

  const reloadRedTeamSession = useCallback(async () => {
    const targetExpId = activeExperiment?.id;
    redTeamAbortRef.current?.abort();

    if (!targetExpId) {
      setRedTeamSession(null);
      setRedTeamLoading(false);
      setRedTeamError(null);
      return;
    }

    const controller = new AbortController();
    redTeamAbortRef.current = controller;
    const reqId = ++redTeamReqSeqRef.current;

    if (!USE_MOCK_DATA) {
      setRedTeamLoading(true);
    }
    setRedTeamError(null);

    try {
      const session = await workspaceService.getRedTeamSession(targetExpId, controller.signal);
      if (controller.signal.aborted || reqId !== redTeamReqSeqRef.current) return;
      setRedTeamSession(session);
    } catch (err) {
      if (controller.signal.aborted || reqId !== redTeamReqSeqRef.current) return;
      setRedTeamSession(null);
      const msg = err instanceof Error ? err.message : 'Unable to load Red-Team session';
      setRedTeamError(msg);
    } finally {
      if (reqId === redTeamReqSeqRef.current) {
        setRedTeamLoading(false);
      }
    }
  }, [activeExperiment?.id]);

  useEffect(() => {
    void reloadRedTeamSession();
    return () => {
      redTeamAbortRef.current?.abort();
    };
  }, [reloadRedTeamSession]);

  const toggleAgentDrawer = useCallback(() => {
    setAgentDrawerOpen((v) => !v);
  }, []);

  const updateLocalDraftExperiment = useCallback((exp: Experiment) => {
    const checks = evaluateValidationChecks(exp);
    const updated: Experiment = { ...exp, validationChecks: checks, updatedAt: formatTimestampNow() };
    setExperiments((prev) => {
      const exists = prev.some((p) => p.id === updated.id);
      return exists ? prev.map((p) => (p.id === updated.id ? updated : p)) : [updated, ...prev];
    });
  }, []);

  const createOrUpdateExperiment = useCallback(
    async (exp: Experiment, options?: { silentSuccess?: boolean }): Promise<Experiment | null> => {
      const checks = evaluateValidationChecks(exp);
      const payload: Experiment = { ...exp, validationChecks: checks, updatedAt: formatTimestampNow() };
      const nextSeq = (saveSeqRef.current.get(exp.id) ?? 0) + 1;
      saveSeqRef.current.set(exp.id, nextSeq);

      const isNewUnsaved = exp.isPersisted === false;

      if (USE_MOCK_DATA) {
        const persisted: Experiment = { ...payload, isPersisted: true };
        setExperiments((prev) => {
          const exists = prev.some((p) => p.id === persisted.id);
          return exists ? prev.map((p) => (p.id === persisted.id ? persisted : p)) : [persisted, ...prev];
        });
        setActiveExperimentId(persisted.id);
        if (!options?.silentSuccess) {
          notify('success', `Saved ${persisted.code}`, 'Configuration updated in workspace.');
        }
        return persisted;
      }

      try {
        const saved = isNewUnsaved
          ? await experimentsService.create(payload)
          : await experimentsService.update(payload.id, payload);

        if (saveSeqRef.current.get(exp.id) !== nextSeq) {
          return saved;
        }

        const confirmed: Experiment = { ...saved, isPersisted: true };
        setExperiments((prev) => {
          const exists = prev.some((p) => p.id === exp.id || p.id === confirmed.id);
          return exists
            ? prev.map((p) => (p.id === exp.id || p.id === confirmed.id ? confirmed : p))
            : [confirmed, ...prev];
        });
        setActiveExperimentId((prev) => (prev === exp.id || !prev ? confirmed.id : prev));
        if (!options?.silentSuccess) {
          notify('success', `Saved ${confirmed.code}`, 'Changes persisted to backend.');
        }
        return confirmed;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to save experiment to backend';
        notify('error', `Failed to save ${payload.code}`, msg);
        return null;
      }
    },
    [notify]
  );

  const startLocalUnsavedDraft = useCallback(
    (draft?: Partial<DraftExperimentInput>): Experiment => {
      const unsaved = buildDraftExperiment(
        experimentsRef.current,
        scenariosRef.current,
        {
          title: draft?.title ?? 'Untitled Autonomous Safety Experiment',
          objective: draft?.objective ?? '',
          scenarioId: draft?.scenarioId,
          speedMin: draft?.speedMin,
          speedMax: draft?.speedMax,
          frictionMin: draft?.frictionMin,
          frictionMax: draft?.frictionMax,
          targetRuns: draft?.targetRuns,
          aiGenerated: draft?.aiGenerated,
        },
        { isDemoData: USE_MOCK_DATA, isPersisted: false }
      );
      setExperiments((prev) => [unsaved, ...prev]);
      setActiveExperimentId(unsaved.id);
      setStudioFocusMode(true);
      return unsaved;
    },
    []
  );

  const createDraftExperiment = useCallback(
    async (draft: DraftExperimentInput): Promise<Experiment | null> => {
      const candidate = buildDraftExperiment(experimentsRef.current, scenariosRef.current, draft, {
        isDemoData: USE_MOCK_DATA,
        isPersisted: USE_MOCK_DATA,
      });

      if (USE_MOCK_DATA) {
        setExperiments((prev) => [candidate, ...prev]);
        setActiveExperimentId(candidate.id);
        setStudioFocusMode(true);
        notify(
          'success',
          `Experiment ${candidate.code} created as Draft`,
          'Review parameters and pass validation before approval.'
        );
        return candidate;
      }

      try {
        const created = await experimentsService.create(candidate);
        const confirmed: Experiment = { ...created, isPersisted: true };
        setExperiments((prev) => [confirmed, ...prev]);
        setActiveExperimentId(confirmed.id);
        setStudioFocusMode(true);
        notify(
          'success',
          `Experiment ${confirmed.code} created as Draft`,
          'Saved to backend. Review parameters and pass validation before approval.'
        );
        return confirmed;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to create experiment';
        notify('error', 'Failed to create experiment draft', msg);
        return null;
      }
    },
    [notify]
  );

  const validateExperiment = useCallback(
    async (experimentId: string, expOverride?: Experiment): Promise<boolean> => {
      const target = expOverride ?? experimentsRef.current.find((e) => e.id === experimentId);
      if (!target) {
        notify('error', 'Experiment not found', 'Select an experiment before running validation.');
        return false;
      }

      const { updated, allPassed } = computeValidationResult(target, formatTimestampNow());

      if (!allPassed) {
        setExperiments((prev) => prev.map((e) => (e.id === target.id ? updated : e)));
        notify('error', 'Configuration validation failed', 'Inspect failed checks before requesting approval.');
        return false;
      }

      if (USE_MOCK_DATA) {
        setExperiments((prev) =>
          prev.map((e) => (e.id === target.id ? { ...updated, isPersisted: true } : e))
        );
        notify(
          'success',
          'Configuration validated',
          'All schema, Simulation Hub, and VSI checks passed. Ready for Approval Gate.'
        );
        return true;
      }

      try {
        const saved =
          target.isPersisted === false
            ? await experimentsService.create(updated)
            : await experimentsService.update(updated.id, updated);
        const confirmed: Experiment = { ...saved, isPersisted: true };
        setExperiments((prev) =>
          prev.map((e) => (e.id === target.id || e.id === confirmed.id ? confirmed : e))
        );
        setActiveExperimentId((prev) => (prev === target.id ? confirmed.id : prev));
        notify(
          'success',
          'Configuration validated',
          'All schema, Simulation Hub, and VSI checks passed. Ready for Approval Gate.'
        );
        return true;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Validation persistence failed';
        notify('error', 'Failed to record validation status', msg);
        return false;
      }
    },
    [notify]
  );

  const approveAndQueueExperiment = useCallback(
    async (experimentId: string, expOverride?: Experiment): Promise<Experiment | null> => {
      const target = expOverride ?? experimentsRef.current.find((e) => e.id === experimentId);
      if (!target) {
        notify('error', 'Experiment not found', 'Select a validated experiment before approving.');
        return null;
      }

      const { payload, allPassed } = computeApprovalPayload(target, 'Maya Akl', formatTimestampNow());
      if (!allPassed || !payload) {
        notify('error', 'Approval Gate locked', 'Resolve all failed validation checks before approving.');
        return null;
      }

      if (USE_MOCK_DATA) {
        const approved: Experiment = { ...payload, isPersisted: true };
        setExperiments((prev) => prev.map((e) => (e.id === target.id ? approved : e)));
        notify(
          'info',
          `Experiment ${approved.code} approved in Demo Workspace`,
          'Live CARLA/ROS2/VSI simulation execution is currently offline.'
        );
        return approved;
      }

      try {
        let baseExp = target;
        if (target.isPersisted === false) {
          baseExp = await experimentsService.create(target);
        }
        const approved = await experimentsService.approveAndQueue(baseExp.id, {
          ...payload,
          id: baseExp.id,
        });
        const confirmed: Experiment = { ...approved, isPersisted: true };
        setExperiments((prev) =>
          prev.map((e) => (e.id === target.id || e.id === confirmed.id ? confirmed : e))
        );
        setActiveExperimentId((prev) => (prev === target.id ? confirmed.id : prev));
        notify(
          'success',
          `Experiment ${confirmed.code} approved and queued`,
          'Queued on backend. Simulator runner execution status depends on Simulation Hub availability.'
        );
        return confirmed;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to approve experiment on backend';
        notify('error', `Approval failed for ${target.code}`, msg);
        return null;
      }
    },
    [notify]
  );

  const setExperimentStatus = useCallback((experimentId: string, status: ExperimentLifecycleState) => {
    const nowStamp = formatTimestampNow();
    setExperiments((prev) =>
      prev.map((exp) => (exp.id === experimentId ? { ...exp, status, updatedAt: nowStamp } : exp))
    );
  }, []);

  const duplicateScenario = useCallback(
    async (scenarioId: string): Promise<ScenarioDefinition | null> => {
      const base = scenariosRef.current.find((s) => s.id === scenarioId);
      if (!base) return null;
      const copy: ScenarioDefinition = {
        ...base,
        id: `scen-copy-${Date.now().toString().slice(-4)}`,
        code: `${base.code}-B`,
        title: `${base.title} (Copy)`,
        priorRunsCount: 0,
        failureRatePct: 0,
        lastTestedAt: 'Not yet run',
        isDemoData: USE_MOCK_DATA,
      };

      if (USE_MOCK_DATA) {
        setScenarios((prev) => [copy, ...prev]);
        notify(
          'success',
          `Scenario duplicated as ${copy.code}`,
          'Attach it to an experiment or customize parameters.'
        );
        return copy;
      }

      try {
        const created = await scenariosService.createVariant(copy);
        setScenarios((prev) => [created, ...prev]);
        notify(
          'success',
          `Scenario duplicated as ${created.code}`,
          'Saved to backend scenario library.'
        );
        return created;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to duplicate scenario';
        notify('error', 'Scenario duplication failed', msg);
        return null;
      }
    },
    [notify]
  );

  const generateScenarioVariant = useCallback(
    async (baseScenarioId: string, stage: GenerationStage): Promise<ScenarioDefinition | null> => {
      const base = scenariosRef.current.find((s) => s.id === baseScenarioId);
      if (!base) return null;
      const stageLabels: Record<GenerationStage, string> = {
        basic: 'Template Sweep Variant',
        intermediate: 'AI-Assisted Boundary Variant',
        advanced: 'Red-Team Adversarial Variant',
      };
      const deltaSpeed = stage === 'advanced' ? 12 : stage === 'intermediate' ? 6 : 4;
      const deltaFriction = stage === 'advanced' ? -0.12 : stage === 'intermediate' ? -0.07 : -0.04;
      const variant: ScenarioDefinition = {
        ...base,
        id: `scen-var-${Date.now().toString().slice(-4)}`,
        code: `${base.code}-${stage.slice(0, 3).toUpperCase()}`,
        title: `${base.title} · ${stageLabels[stage]}`,
        defaultSpeedKmh: Math.min(110, base.defaultSpeedKmh + deltaSpeed),
        defaultFriction: Number(Math.max(0.18, base.defaultFriction + deltaFriction).toFixed(2)),
        pedestrianPresence: stage === 'advanced' ? true : base.pedestrianPresence,
        priorRunsCount: 0,
        failureRatePct: 0,
        lastTestedAt: 'Pending Engineer Review',
        generationStage: stage,
        isDemoData: USE_MOCK_DATA,
      };

      if (USE_MOCK_DATA) {
        setScenarios((prev) => [variant, ...prev]);
        notify(
          'success',
          `Generated ${stage} scenario variant (${variant.code})`,
          'Review before attaching to an experiment.'
        );
        return variant;
      }

      try {
        const created = await scenariosService.createVariant(variant);
        setScenarios((prev) => [created, ...prev]);
        notify(
          'success',
          `Generated ${stage} scenario variant (${created.code})`,
          'Saved to backend. Review before attaching to an experiment.'
        );
        return created;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to save generated scenario variant';
        notify('error', 'Scenario variant generation failed', msg);
        return null;
      }
    },
    [notify]
  );

  const sendAgentPrompt = useCallback(
    async (prompt: string) => {
      if (!prompt.trim()) return;
      const userMsg: AgentMessage = {
        id: `msg-u-${Date.now()}`,
        role: 'engineer',
        timestamp: new Date().toTimeString().slice(0, 5),
        content: prompt.trim(),
      };
      setAgentMessages((prev) => [...prev, userMsg]);
      try {
        const agentReply = await assistantService.submitObjective(prompt, {
          experimentId: activeExperiment?.id,
          runId: activeRun?.id,
        });
        setAgentMessages((prev) => [...prev, agentReply]);
        notify(
          'info',
          'Engineering AI Agent generated a structured draft',
          'Review proposed parameters before sending to Approval Gate.'
        );
      } catch (err) {
        setAgentMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
        notify(
          'error',
          'Assistant request failed',
          err instanceof Error ? err.message : 'Unable to reach Engineering AI endpoint.'
        );
      }
    },
    [activeExperiment?.id, activeRun?.id, notify]
  );

  const reviewRedTeamCandidate = useCallback(
    async (candidateId: string, decision: 'APPROVED_FOR_QUEUE' | 'DISMISSED') => {
      if (!redTeamSession) {
        notify('error', 'No active Red-Team session', 'Select an experiment with a Red-Team session first.');
        return;
      }

      if (USE_MOCK_DATA) {
        setRedTeamSession((prev) =>
          prev ? applyCandidateReviewToSession(prev, candidateId, decision) : null
        );
        notify(
          decision === 'APPROVED_FOR_QUEUE' ? 'success' : 'info',
          decision === 'APPROVED_FOR_QUEUE'
            ? 'Candidate approved for review promotion (Demo)'
            : 'Candidate scenario dismissed'
        );
        return;
      }

      try {
        const response = await workspaceService.reviewRedTeamCandidate(
          redTeamSession.id,
          candidateId,
          decision
        );
        setRedTeamSession((prev) =>
          prev ? applyCandidateReviewToSession(prev, candidateId, decision, response) : null
        );
        const createdExperiment = response?.createdExperiment;
        if (createdExperiment) {
          const confirmedExp: Experiment = { ...createdExperiment, isPersisted: true };
          setExperiments((prev) =>
            prev.some((e) => e.id === confirmedExp.id) ? prev : [confirmedExp, ...prev]
          );
        }
        const createdRun = response?.createdRun;
        if (createdRun) {
          setRuns((prev) => (prev.some((r) => r.id === createdRun.id) ? prev : [createdRun, ...prev]));
        }

        notify(
          decision === 'APPROVED_FOR_QUEUE' ? 'success' : 'info',
          decision === 'APPROVED_FOR_QUEUE'
            ? createdExperiment
              ? `Candidate promoted to ${createdExperiment.code}`
              : 'Candidate approved — awaiting backend experiment promotion'
            : 'Candidate scenario dismissed'
        );
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to submit candidate decision';
        notify('error', 'Red-Team candidate review failed', msg);
      }
    },
    [notify, redTeamSession]
  );

  const value = useMemo<TwinLabContextValue>(
    () => ({
      isMockMode: USE_MOCK_DATA,
      experiments,
      scenarios,
      runs,
      redTeamSession,
      redTeamLoading,
      redTeamError,
      reloadRedTeamSession,
      agentMessages,
      memoryEntries,
      alerts,
      loopActivity,
      isLoading,
      loadError,
      reloadWorkspace,
      activeExperimentId,
      setActiveExperimentId,
      activeExperiment,
      activeRunId,
      setActiveRunId,
      selectRun,
      activeRun,
      feedback,
      dismissFeedback,
      notify,
      agentDrawerOpen,
      setAgentDrawerOpen,
      toggleAgentDrawer,
      studioFocusMode,
      setStudioFocusMode,
      updateLocalDraftExperiment,
      createOrUpdateExperiment,
      startLocalUnsavedDraft,
      createDraftExperiment,
      validateExperiment,
      approveAndQueueExperiment,
      setExperimentStatus,
      duplicateScenario,
      generateScenarioVariant,
      sendAgentPrompt,
      reviewRedTeamCandidate,
    }),
    [
      activeExperiment,
      activeExperimentId,
      activeRun,
      activeRunId,
      agentDrawerOpen,
      agentMessages,
      alerts,
      approveAndQueueExperiment,
      createDraftExperiment,
      createOrUpdateExperiment,
      dismissFeedback,
      duplicateScenario,
      experiments,
      feedback,
      generateScenarioVariant,
      isLoading,
      loadError,
      loopActivity,
      memoryEntries,
      notify,
      redTeamError,
      redTeamLoading,
      redTeamSession,
      reloadRedTeamSession,
      reloadWorkspace,
      reviewRedTeamCandidate,
      runs,
      scenarios,
      selectRun,
      sendAgentPrompt,
      setExperimentStatus,
      startLocalUnsavedDraft,
      studioFocusMode,
      toggleAgentDrawer,
      updateLocalDraftExperiment,
      validateExperiment,
    ]
  );

  return <TwinLabContext.Provider value={value}>{children}</TwinLabContext.Provider>;
};

export function useTwinLab(): TwinLabContextValue {
  const ctx = useContext(TwinLabContext);
  if (!ctx) throw new Error('useTwinLab must be used inside TwinLabProvider');
  return ctx;
}
