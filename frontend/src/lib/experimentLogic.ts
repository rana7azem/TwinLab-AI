import { formatTimestampNow, getNextExperimentCode } from './format';
import type {
  Experiment,
  RedTeamCandidateReviewResponse,
  RedTeamSession,
  ScenarioDefinition,
} from './types';
import { evaluateValidationChecks } from './validation';

export interface DraftExperimentInput {
  title: string;
  objective: string;
  scenarioId?: string;
  speedMin?: number;
  speedMax?: number;
  frictionMin?: number;
  frictionMax?: number;
  targetRuns?: number;
  aiGenerated?: boolean;
}

export function buildDraftExperiment(
  existingExperiments: Experiment[],
  scenarios: ScenarioDefinition[],
  draft: DraftExperimentInput,
  options: { isDemoData: boolean; isPersisted: boolean }
): Experiment {
  const { code, numericSuffix } = getNextExperimentCode(existingExperiments);
  const id = `exp-${String(numericSuffix).padStart(3, '0')}-${Date.now().toString().slice(-4)}`;
  const scenario = draft.scenarioId
    ? scenarios.find((s) => s.id === draft.scenarioId) ?? scenarios[0]
    : scenarios[0];
  const nowStamp = formatTimestampNow();

  const speedMin = draft.speedMin ?? 55;
  const speedMax = draft.speedMax ?? 75;
  const frictionMin = draft.frictionMin ?? 0.3;
  const frictionMax = draft.frictionMax ?? 0.45;

  const newExp: Experiment = {
    id,
    code,
    title: draft.title,
    objective: draft.objective,
    scenarioId: scenario?.id ?? draft.scenarioId ?? '',
    status: 'DRAFT',
    createdAt: nowStamp,
    updatedAt: nowStamp,
    author: draft.aiGenerated ? 'Engineering AI Agent (Draft)' : 'Maya Akl',
    approvedBy: null,
    approvedAt: null,
    targetRuns: draft.targetRuns ?? 24,
    completedRuns: 0,
    parameters: {
      speedKmh: {
        name: 'speedKmh',
        label: 'Initial Ego Speed',
        unit: 'km/h',
        min: speedMin,
        max: speedMax,
        step: 5,
        defaultValue: Math.round((speedMin + speedMax) / 2),
      },
      friction: {
        name: 'friction',
        label: 'Tire-Road Friction',
        unit: 'μ',
        min: frictionMin,
        max: frictionMax,
        step: 0.05,
        defaultValue: Number(((frictionMin + frictionMax) / 2).toFixed(2)),
      },
      vehicleMassKg: 1840,
      weather: scenario?.weather ?? 'clear',
      trafficDensity: scenario?.trafficDensity ?? 'low',
      pedestrianCrossing: scenario?.pedestrianPresence ?? false,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2', 'VSI'],
      carlaMap: scenario ? scenario.mapName.replace('CARLA ', '') : 'Town03',
      maxDurationSec: 18,
      fixedDeltaSec: 0.02,
    },
    drivingAgentConfig: {
      interfaceVersion: 'DrivingAgentInterface v1.2',
      methodology: 'vision_action',
      modelLabel: 'VA-BrakingPolicy (Feasibility Candidate)',
      latencyBudgetMs: 45,
    },
    vsiConfig: {
      enabled: true,
      fabricServerHost: 'vsi-fabric.local:9001',
      stepSizeMs: 20,
      clients: [
        { name: 'CARLA Client (C++)', role: 'sense_actuate', gateway: 'Ethernet Gateway', status: 'configured' },
        { name: 'ROS2 Autonomy Node', role: 'compute', gateway: 'CAN/ROS2 Gateway', status: 'configured' },
      ],
      connections: [
        {
          sourceClient: 'CARLA Client (C++)',
          sourceSignal: 'vehicleStatus',
          targetClient: 'ROS2 Autonomy Node',
          targetSignal: 'egoState',
          protocol: 'Ethernet',
          dataType: 'VehicleStateMsg',
        },
        {
          sourceClient: 'ROS2 Autonomy Node',
          sourceSignal: 'controlCmd',
          targetClient: 'CARLA Client (C++)',
          targetSignal: 'actuatorInput',
          protocol: 'CAN',
          dataType: 'ControlCmdMsg',
        },
      ],
    },
    validationChecks: [],
    aiGeneratedDraft: Boolean(draft.aiGenerated),
    tags: scenario ? ['draft', scenario.category] : ['draft'],
    isDemoData: options.isDemoData,
    isPersisted: options.isPersisted,
  };

  newExp.validationChecks = evaluateValidationChecks(newExp);
  return newExp;
}

export function computeValidationResult(
  exp: Experiment,
  timestamp: string = formatTimestampNow()
): { updated: Experiment; allPassed: boolean } {
  const checks = evaluateValidationChecks(exp);
  const allPassed = checks.every((c) => c.passed);
  const updated: Experiment = {
    ...exp,
    validationChecks: checks,
    status: allPassed ? 'VALIDATED' : 'DRAFT',
    updatedAt: timestamp,
  };
  return { updated, allPassed };
}

export function computeApprovalPayload(
  exp: Experiment,
  approver: string,
  timestamp: string = formatTimestampNow()
): { payload: Experiment | null; allPassed: boolean } {
  const checks = evaluateValidationChecks(exp);
  const allPassed = checks.every((c) => c.passed);
  if (!allPassed) {
    return { payload: null, allPassed: false };
  }
  const payload: Experiment = {
    ...exp,
    validationChecks: checks,
    status: 'QUEUED',
    approvedBy: approver,
    approvedAt: timestamp,
    updatedAt: timestamp,
  };
  return { payload, allPassed: true };
}

export function applyCandidateReviewToSession(
  session: RedTeamSession,
  candidateId: string,
  decision: 'APPROVED_FOR_QUEUE' | 'DISMISSED',
  response?: RedTeamCandidateReviewResponse
): RedTeamSession {
  return {
    ...session,
    candidateScenarios: session.candidateScenarios.map((cand) => {
      if (cand.id !== candidateId) return cand;
      if (response?.candidate) {
        return response.candidate;
      }
      return {
        ...cand,
        approvalStatus: decision,
        promotionStatus:
          decision === 'APPROVED_FOR_QUEUE'
            ? response?.createdExperiment
              ? 'QUEUED_FOR_EXPERIMENT'
              : 'NOT_PROMOTED'
            : 'NOT_PROMOTED',
        promotedExperimentId: response?.createdExperiment?.id ?? cand.promotedExperimentId ?? null,
        promotedRunId: response?.createdRun?.id ?? cand.promotedRunId ?? null,
      };
    }),
  };
}
