export type RoutePath =
  | '/'
  | '/experiments'
  | '/scenarios'
  | '/simulation'
  | '/analytics'
  | '/failure-analysis'
  | '/safety-boundaries'
  | '/engineering-memory'
  | '/assistant';

export type ExperimentLifecycleState =
  | 'DRAFT'
  | 'VALIDATED'
  | 'QUEUED'
  | 'RUNNING'
  | 'EVALUATING'
  | 'ANALYZING'
  | 'COMPLETED'
  | 'FAILED'
  | 'ARCHIVED';

export type DrivingAgentMethodology = 'baseline_rule' | 'vision_action' | 'vla_candidate';

export type WeatherCondition = 'clear' | 'wet_rain' | 'heavy_rain' | 'fog' | 'night_wet';

export type TrafficDensity = 'none' | 'low' | 'medium' | 'high';

export type ScenarioCategory =
  | 'emergency_braking'
  | 'pedestrian_crossing'
  | 'urban_intersection'
  | 'highway_cut_in'
  | 'low_friction'
  | 'sensor_disturbance';

export type GenerationStage = 'basic' | 'intermediate' | 'advanced';

export interface ParameterRange {
  name: string;
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
  defaultValue: number;
}

export interface ScenarioDefinition {
  id: string;
  code: string;
  title: string;
  category: ScenarioCategory;
  description: string;
  roadType: string;
  mapName: string;
  weather: WeatherCondition;
  trafficDensity: TrafficDensity;
  pedestrianPresence: boolean;
  sensorDisturbance: string;
  defaultSpeedKmh: number;
  defaultFriction: number;
  priorRunsCount: number;
  failureRatePct: number;
  lastTestedAt: string;
  generationStage: GenerationStage;
  isDemoData: boolean;
}

export interface VSISignalConnection {
  sourceClient: string;
  sourceSignal: string;
  targetClient: string;
  targetSignal: string;
  protocol: 'CAN' | 'Ethernet' | 'VSI-Packet';
  dataType: string;
}

export interface DigitalTwinVSIConfig {
  enabled: boolean;
  fabricServerHost: string;
  stepSizeMs: number;
  clients: Array<{
    name: string;
    role: 'sense_actuate' | 'compute' | 'physics_candidate';
    gateway: string;
    status: 'configured' | 'candidate_unconnected' | 'disconnected';
  }>;
  connections: VSISignalConnection[];
}

export interface SimulationConfig {
  adapters: Array<'CARLA' | 'ROS2' | 'VSI' | 'Autoware*' | 'Amesim*'>;
  carlaMap: string;
  maxDurationSec: number;
  fixedDeltaSec: number;
}

export interface DrivingAgentConfig {
  interfaceVersion: string;
  methodology: DrivingAgentMethodology;
  modelLabel: string;
  latencyBudgetMs: number;
}

export interface ValidationCheck {
  id: string;
  label: string;
  layer: 'Schema' | 'Parameters' | 'Simulation Hub' | 'VSI Config';
  passed: boolean;
  detail: string;
}

export interface TelemetryPoint {
  timeSec: number;
  speedKmh: number;
  leadSpeedKmh?: number;
  brakePct: number;
  throttlePct: number;
  ttcSec: number | null;
  distanceToObstacleM: number;
  distanceToLeadM?: number;
  laneDeviationM: number;
  decelerationMs2: number;
}

export type DemoScenario = 'normal_driving' | 'slower_lead' | 'emergency_braking';

export interface DemoAgentDecision {
  action: string;
  throttle: number;
  brake: number;
  ttc: number | null;
  speed_error: number;
  reasons: string[];
}

export interface DemoTelemetrySample {
  time: number;
  ego_speed: number;
  lead_speed: number;
  distance_to_lead: number;
  ttc: number | null;
  throttle: number;
  brake: number;
}

export interface DemoRunResult {
  run_id: string;
  scenario: DemoScenario;
  status: string;
  duration: number;
  collision: boolean;
  minimum_ttc: number | null;
  initial_ego_speed: number;
  final_ego_speed: number;
  maximum_braking: number;
  steps: number;
  telemetry: DemoTelemetrySample[];
  final_agent_decision: DemoAgentDecision;
}

export interface FailureTimelineEvent {
  timestampSec: number;
  phase: 'NORMAL' | 'ABNORMAL' | 'FAILURE';
  title: string;
  vehicleState: string;
  environmentState: string;
  controlCmd: string;
  kpiViolation?: string;
}

export interface EvaluationKPIs {
  safetyScorePct: number;
  collisionDetected: boolean;
  minDistanceM: number;
  minTtcSec: number;
  stoppingDistanceM: number;
  targetStoppingDistanceM: number;
  maxLaneDeviationM: number;
  brakeResponseMs: number;
  outcome: 'PASS' | 'WARNING' | 'FAIL';
}

export interface AIAnalysisRecord {
  summary: string;
  contributingFactors: string[];
  evidenceRefs: string[];
  similarExperimentIds: string[];
  recommendedNextExperiment: {
    title: string;
    objective: string;
    speedRangeKmh: [number, number];
    frictionRange: [number, number];
    runs: number;
    rationale: string;
  } | null;
}

export interface SimulationRun {
  id: string;
  experimentId: string;
  runNumber: number;
  timestamp: string;
  scenarioId: string;
  speedKmh: number;
  friction: number;
  weather: WeatherCondition;
  drivingMethodology: DrivingAgentMethodology;
  vsiSynced: boolean;
  status: 'COMPLETED' | 'FAILED' | 'RUNNING' | 'QUEUED';
  durationSec: number;
  kpis: EvaluationKPIs;
  telemetry: TelemetryPoint[];
  failureTimeline?: FailureTimelineEvent[];
  reproducibilityHash: string;
  isDemoData: boolean;
}

export interface Experiment {
  id: string;
  code: string;
  title: string;
  objective: string;
  scenarioId: string;
  status: ExperimentLifecycleState;
  createdAt: string;
  updatedAt: string;
  author: string;
  approvedBy: string | null;
  approvedAt: string | null;
  targetRuns: number;
  completedRuns: number;
  parameters: {
    speedKmh: ParameterRange;
    friction: ParameterRange;
    vehicleMassKg: number;
    weather: WeatherCondition;
    trafficDensity: TrafficDensity;
    pedestrianCrossing: boolean;
  };
  simulationConfig: SimulationConfig;
  drivingAgentConfig: DrivingAgentConfig;
  vsiConfig: DigitalTwinVSIConfig;
  validationChecks: ValidationCheck[];
  aiGeneratedDraft: boolean;
  aiAnalysis?: AIAnalysisRecord;
  tags: string[];
  isDemoData: boolean;
  isPersisted?: boolean;
}

export interface RedTeamBoundaryPoint {
  id: string;
  runId: string;
  speedKmh: number;
  friction: number;
  classification: 'SAFE' | 'WARNING' | 'FAILURE';
  minDistanceM: number;
  minTtcSec: number;
  escalationLabel: string;
}

export interface RedTeamSession {
  id: string;
  experimentId: string;
  strategy: string;
  searchBudgetRuns: number;
  executedRuns: number;
  status: 'COMPLETED' | 'PAUSED' | 'READY';
  escalationChain: Array<{
    step: number;
    label: string;
    conditionSummary: string;
    outcome: 'SAFE' | 'WARNING' | 'FAILURE';
  }>;
  boundaryPoints: RedTeamBoundaryPoint[];
  discoveredBoundarySummary: string;
  candidateScenarios: Array<{
    id: string;
    label: string;
    speedKmh: number;
    friction: number;
    weather: WeatherCondition;
    pedestrian: boolean;
    rationale: string;
    approvalStatus: 'PENDING_REVIEW' | 'APPROVED_FOR_QUEUE' | 'DISMISSED';
    promotionStatus?: 'NOT_PROMOTED' | 'QUEUED_FOR_EXPERIMENT' | 'EXECUTED';
    promotedExperimentId?: string | null;
    promotedRunId?: string | null;
  }>;
}

export interface RedTeamCandidateReviewResponse {
  candidate?: RedTeamSession['candidateScenarios'][number];
  createdExperiment?: Experiment;
  createdRun?: SimulationRun;
}

export interface AgentToolCall {
  tool: string;
  args: string;
  status: 'VALIDATED' | 'BLOCKED_REQUIRES_APPROVAL' | 'EXECUTED_DEMO';
  note: string;
}

export interface AgentMessage {
  id: string;
  role: 'engineer' | 'agent';
  timestamp: string;
  content: string;
  reasoningStage?: string;
  toolCalls?: AgentToolCall[];
  proposedExperimentDraft?: {
    title: string;
    objective: string;
    scenarioId: string;
    speedMin: number;
    speedMax: number;
    frictionMin: number;
    frictionMax: number;
    weather: WeatherCondition;
    traffic: TrafficDensity;
    targetRuns: number;
    drivingMethodology: DrivingAgentMethodology;
  };
  memoryCitations?: Array<{
    experimentCode: string;
    finding: string;
  }>;
}

export interface EngineeringMemoryEntry {
  id: string;
  experimentCode: string;
  title: string;
  category: string;
  recordedAt: string;
  keyFinding: string;
  parameterSummary: string;
  linkedRunId: string;
}

export interface WorkspaceAlert {
  id: string;
  severity: 'warning' | 'critical' | 'info';
  title: string;
  detail: string;
  experimentId?: string;
  targetPath: RoutePath;
}

export interface LoopActivityEvent {
  id: string;
  time: string;
  stage: string;
  detail: string;
  actionLabel: string;
  targetPath: RoutePath;
  experimentId?: string;
  runId?: string;
}

