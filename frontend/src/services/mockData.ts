import type {
  AgentMessage,
  DrivingAgentMethodology,
  EngineeringMemoryEntry,
  Experiment,
  LoopActivityEvent,
  RedTeamBoundaryPoint,
  RedTeamSession,
  ScenarioDefinition,
  SimulationRun,
  TelemetryPoint,
  TrafficDensity,
  WeatherCondition,
  WorkspaceAlert,
} from '../lib/types';

function buildBrakingTelemetry(
  initialSpeedKmh: number,
  friction: number,
  failed: boolean
): TelemetryPoint[] {
  const points: TelemetryPoint[] = [];
  const totalSteps = 21;
  const maxDecel = Math.max(2.2, friction * 9.81 * 0.92);
  let speedMs = initialSpeedKmh / 3.6;
  let dist = 42.0;

  for (let i = 0; i < totalSteps; i++) {
    const t = Number((i * 0.25).toFixed(2));
    const reactionDelay = 0.75;
    let brakePct = 0;
    let throttlePct = 22;
    let decel = 0;

    if (t >= reactionDelay) {
      throttlePct = 0;
      const ramp = Math.min(1, (t - reactionDelay) / 0.5);
      brakePct = Math.round(ramp * (failed ? 96 : 88));
      decel = maxDecel * ramp;
      speedMs = Math.max(0, speedMs - decel * 0.25);
    }

    dist = Math.max(failed ? 0.0 : 2.8, dist - speedMs * 0.25);
    const currentKmh = Number((speedMs * 3.6).toFixed(1));
    const ttc = speedMs > 0.5 ? Number(Math.min(9.9, dist / speedMs).toFixed(2)) : 9.9;
    const laneDev = Number(
      (
        0.04 +
        (failed ? 0.28 : 0.11) * Math.sin(t * 1.4) +
        (t > 2.0 && failed ? 0.16 : 0)
      ).toFixed(2)
    );

    points.push({
      timeSec: t,
      speedKmh: currentKmh,
      brakePct,
      throttlePct,
      ttcSec: ttc,
      distanceToObstacleM: Number(dist.toFixed(2)),
      laneDeviationM: Math.abs(laneDev),
      decelerationMs2: Number(decel.toFixed(2)),
    });
  }
  return points;
}

export const INITIAL_SCENARIOS: ScenarioDefinition[] = [
  {
    id: 'scen-eb-wet',
    code: 'SCN-EB-01',
    title: 'Wet-Road Emergency Braking — Sudden Lead Stop',
    category: 'emergency_braking',
    description:
      'Lead vehicle executes sudden hard deceleration in medium urban-arterial traffic on wet asphalt with configurable tire-road friction.',
    roadType: '4-Lane Urban Arterial (Town03)',
    mapName: 'CARLA Town03',
    weather: 'wet_rain',
    trafficDensity: 'medium',
    pedestrianPresence: false,
    sensorDisturbance: 'Rain droplet attenuation on front RGB camera',
    defaultSpeedKmh: 62,
    defaultFriction: 0.35,
    priorRunsCount: 64,
    failureRatePct: 28.1,
    lastTestedAt: '2026-12-03 08:42',
    generationStage: 'basic',
    isDemoData: true,
  },
  {
    id: 'scen-ped-occ',
    code: 'SCN-PED-04',
    title: 'Occluded Pedestrian Crossing at Signalized Crosswalk',
    category: 'pedestrian_crossing',
    description:
      'Pedestrian steps out from behind a parked delivery van at a wet urban intersection while ego approaches at cruising speed.',
    roadType: 'Urban Intersection (Town05)',
    mapName: 'CARLA Town05',
    weather: 'wet_rain',
    trafficDensity: 'medium',
    pedestrianPresence: true,
    sensorDisturbance: 'Partial LiDAR occlusion + wet pavement glare',
    defaultSpeedKmh: 50,
    defaultFriction: 0.42,
    priorRunsCount: 38,
    failureRatePct: 34.2,
    lastTestedAt: '2026-12-02 19:15',
    generationStage: 'intermediate',
    isDemoData: true,
  },
  {
    id: 'scen-hwy-fog',
    code: 'SCN-HWY-02',
    title: 'Highway Cut-In Under Dense Morning Fog',
    category: 'highway_cut_in',
    description:
      'Adjacent-lane vehicle merges within 14 m gap ahead of ego vehicle on a 3-lane expressway under reduced visibility fog.',
    roadType: '3-Lane Divided Highway (Town04)',
    mapName: 'CARLA Town04',
    weather: 'fog',
    trafficDensity: 'high',
    pedestrianPresence: false,
    sensorDisturbance: 'Visibility range degraded to 38 m',
    defaultSpeedKmh: 78,
    defaultFriction: 0.65,
    priorRunsCount: 30,
    failureRatePct: 6.7,
    lastTestedAt: '2026-12-01 16:04',
    generationStage: 'basic',
    isDemoData: true,
  },
  {
    id: 'scen-int-unprot',
    code: 'SCN-INT-03',
    title: 'Unprotected Left Turn Against Oncoming Traffic',
    category: 'urban_intersection',
    description:
      'Ego vehicle negotiates an unprotected left turn across two oncoming lanes with mixed vehicle speeds and crossing cyclist.',
    roadType: '4-Way Unsignalized Junction (Town02)',
    mapName: 'CARLA Town02',
    weather: 'clear',
    trafficDensity: 'medium',
    pedestrianPresence: true,
    sensorDisturbance: 'None (nominal clear lighting)',
    defaultSpeedKmh: 40,
    defaultFriction: 0.78,
    priorRunsCount: 22,
    failureRatePct: 9.1,
    lastTestedAt: '2026-11-29 14:20',
    generationStage: 'basic',
    isDemoData: true,
  },
  {
    id: 'scen-low-fric',
    code: 'SCN-FRI-06',
    title: 'Low-Friction Standing Water Patch on Curve',
    category: 'low_friction',
    description:
      'Adversarial Red-Team variant combining a sudden standing-water friction drop (0.22–0.32) on a curved off-ramp with braking.',
    roadType: 'Curved Off-Ramp (Town04)',
    mapName: 'CARLA Town04',
    weather: 'heavy_rain',
    trafficDensity: 'low',
    pedestrianPresence: false,
    sensorDisturbance: 'Spray noise on front radar & wheel-slip oscillation',
    defaultSpeedKmh: 72,
    defaultFriction: 0.25,
    priorRunsCount: 19,
    failureRatePct: 52.6,
    lastTestedAt: '2026-12-03 07:55',
    generationStage: 'advanced',
    isDemoData: true,
  },
  {
    id: 'scen-sens-glare',
    code: 'SCN-SEN-05',
    title: 'Low-Sun Backlight & Camera Exposure Saturation',
    category: 'sensor_disturbance',
    description:
      'Westbound evening approach toward stationary queue with low-angle solar glare inducing transient vision confidence drop.',
    roadType: 'Suburban Boulevard (Town01)',
    mapName: 'CARLA Town01',
    weather: 'clear',
    trafficDensity: 'medium',
    pedestrianPresence: false,
    sensorDisturbance: 'Front camera overexposure flare (400 ms window)',
    defaultSpeedKmh: 58,
    defaultFriction: 0.7,
    priorRunsCount: 15,
    failureRatePct: 20.0,
    lastTestedAt: '2026-11-30 11:10',
    generationStage: 'intermediate',
    isDemoData: true,
  },
];

export const INITIAL_EXPERIMENTS: Experiment[] = [
  {
    id: 'exp-024',
    code: 'EXP-024',
    title: 'Wet-Road Emergency Braking Safety Boundary',
    objective: 'Find the speed and road friction conditions where emergency braking becomes unsafe on wet asphalt.',
    scenarioId: 'scen-eb-wet',
    status: 'RUNNING',
    createdAt: '2026-12-03 08:10',
    updatedAt: '2026-12-03 09:12',
    author: 'Maya Akl',
    approvedBy: 'Maya Akl',
    approvedAt: '2026-12-03 08:14',
    targetRuns: 50,
    completedRuns: 37,
    parameters: {
      speedKmh: { name: 'speedKmh', label: 'Initial Ego Speed', unit: 'km/h', min: 35, max: 85, step: 5, defaultValue: 62 },
      friction: { name: 'friction', label: 'Tire-Road Friction', unit: 'μ', min: 0.2, max: 0.65, step: 0.05, defaultValue: 0.35 },
      vehicleMassKg: 1840,
      weather: 'wet_rain',
      trafficDensity: 'medium',
      pedestrianCrossing: false,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2', 'VSI'],
      carlaMap: 'Town03',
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
        { name: 'Simcenter Amesim* Brake Model', role: 'physics_candidate', gateway: 'FMU Gateway', status: 'candidate_unconnected' },
      ],
      connections: [
        { sourceClient: 'CARLA Client (C++)', sourceSignal: 'vehicleStatus', targetClient: 'ROS2 Autonomy Node', targetSignal: 'egoState', protocol: 'Ethernet', dataType: 'VehicleStateMsg' },
        { sourceClient: 'CARLA Client (C++)', sourceSignal: 'videoFrame', targetClient: 'ROS2 Autonomy Node', targetSignal: 'frontCamera', protocol: 'Ethernet', dataType: 'ImageRaw' },
        { sourceClient: 'ROS2 Autonomy Node', sourceSignal: 'controlCmd', targetClient: 'CARLA Client (C++)', targetSignal: 'actuatorInput', protocol: 'CAN', dataType: 'ControlCmdMsg' },
      ],
    },
    validationChecks: [
      { id: 'v1', label: 'Experiment schema & parameter bounds', layer: 'Schema', passed: true, detail: 'Speed [35–85 km/h] and friction [0.20–0.65] within physical constraints.' },
      { id: 'v2', label: 'Scenario feasibility & CARLA map compatibility', layer: 'Simulation Hub', passed: true, detail: 'Town03 wet asphalt surface profile mapped.' },
      { id: 'v3', label: 'Driving Agent Interface contract', layer: 'Parameters', passed: true, detail: 'VA-BrakingPolicy latency budget (45 ms) compatible with 50 Hz step.' },
      { id: 'v4', label: 'VSI Fabric Server signal wiring', layer: 'VSI Config', passed: true, detail: '3 typed signal connections verified; Amesim marked optional candidate.' },
    ],
    aiGeneratedDraft: true,
    aiAnalysis: {
      summary:
        'Across 37 completed runs, emergency braking remains nominal below 55 km/h even at 0.30 friction, but stopping distance exceeds target clearance above 62 km/h when road friction drops below 0.38.',
      contributingFactors: [
        'High approach speed (> 62 km/h) combined with low tire-road friction (0.25–0.36 μ) saturates ABS deceleration at 3.1 m/s².',
        'Wet-road camera glare introduces a 180 ms perception confidence delay before full brake command ramp.',
        'Transition zone between safe and collision outcomes clusters tightly between 60–70 km/h and 0.30–0.40 friction.',
      ],
      evidenceRefs: ['RUN-024-031 (68 km/h, 0.28 μ, Collision)', 'RUN-024-029 (62 km/h, 0.35 μ, TTC 1.4 s Warning)', 'Telemetry channel: decelerationMs2 & ttcSec'],
      similarExperimentIds: ['exp-023'],
      recommendedNextExperiment: {
        title: 'Focused Boundary Refinement (60–70 km/h, μ 0.30–0.40)',
        objective: 'Pinpoint exact pass/fail transition curve in the 60–70 km/h and 0.30–0.40 friction zone.',
        speedRangeKmh: [60, 70],
        frictionRange: [0.3, 0.4],
        runs: 24,
        rationale: 'Narrows the uncertainty band discovered in EXP-024 without wasting compute on trivially safe low-speed runs.',
      },
    },
    tags: ['emergency-braking', 'safety-boundary', 'wet-road'],
    isDemoData: true,
  },
  {
    id: 'exp-025',
    code: 'EXP-025',
    title: 'Focused Wet-Braking Transition Sweep (60–70 km/h)',
    objective: 'Investigate the critical transition region at 60–70 km/h and friction 0.30–0.40 recommended from EXP-024.',
    scenarioId: 'scen-eb-wet',
    status: 'VALIDATED',
    createdAt: '2026-12-03 09:05',
    updatedAt: '2026-12-03 09:10',
    author: 'Engineering AI Agent (Draft)',
    approvedBy: null,
    approvedAt: null,
    targetRuns: 24,
    completedRuns: 0,
    parameters: {
      speedKmh: { name: 'speedKmh', label: 'Initial Ego Speed', unit: 'km/h', min: 60, max: 70, step: 2, defaultValue: 65 },
      friction: { name: 'friction', label: 'Tire-Road Friction', unit: 'μ', min: 0.3, max: 0.4, step: 0.02, defaultValue: 0.34 },
      vehicleMassKg: 1840,
      weather: 'wet_rain',
      trafficDensity: 'medium',
      pedestrianCrossing: false,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2', 'VSI'],
      carlaMap: 'Town03',
      maxDurationSec: 15,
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
        { sourceClient: 'CARLA Client (C++)', sourceSignal: 'vehicleStatus', targetClient: 'ROS2 Autonomy Node', targetSignal: 'egoState', protocol: 'Ethernet', dataType: 'VehicleStateMsg' },
        { sourceClient: 'ROS2 Autonomy Node', sourceSignal: 'controlCmd', targetClient: 'CARLA Client (C++)', targetSignal: 'actuatorInput', protocol: 'CAN', dataType: 'ControlCmdMsg' },
      ],
    },
    validationChecks: [
      { id: 'v1', label: 'Experiment schema & parameter bounds', layer: 'Schema', passed: true, detail: 'Narrowed sweep [60–70 km/h, 0.30–0.40 μ] validated.' },
      { id: 'v2', label: 'Scenario & adapter readiness', layer: 'Simulation Hub', passed: true, detail: 'CARLA + ROS2 + VSI adapters aligned.' },
      { id: 'v3', label: 'Human Approval Gate', layer: 'Parameters', passed: true, detail: 'Plan validated; awaiting explicit engineer approval before queueing.' },
    ],
    aiGeneratedDraft: true,
    tags: ['follow-up', 'awaiting-approval', 'safety-boundary'],
    isDemoData: true,
  },
  {
    id: 'exp-023',
    code: 'EXP-023',
    title: 'Urban Pedestrian Occlusion — Baseline vs VA Comparison',
    objective: 'Evaluate whether Vision-Action braking outperforms rule-based TTC braking when a pedestrian emerges from occlusion in rain.',
    scenarioId: 'scen-ped-occ',
    status: 'FAILED',
    createdAt: '2026-12-02 17:40',
    updatedAt: '2026-12-02 19:22',
    author: 'Leena El-Saadani',
    approvedBy: 'Leena El-Saadani',
    approvedAt: '2026-12-02 17:45',
    targetRuns: 30,
    completedRuns: 30,
    parameters: {
      speedKmh: { name: 'speedKmh', label: 'Approach Speed', unit: 'km/h', min: 30, max: 60, step: 5, defaultValue: 50 },
      friction: { name: 'friction', label: 'Tire-Road Friction', unit: 'μ', min: 0.35, max: 0.65, step: 0.05, defaultValue: 0.42 },
      vehicleMassKg: 1840,
      weather: 'wet_rain',
      trafficDensity: 'medium',
      pedestrianCrossing: true,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2'],
      carlaMap: 'Town05',
      maxDurationSec: 20,
      fixedDeltaSec: 0.02,
    },
    drivingAgentConfig: {
      interfaceVersion: 'DrivingAgentInterface v1.2',
      methodology: 'baseline_rule',
      modelLabel: 'Baseline Rule-Based TTC Controller',
      latencyBudgetMs: 25,
    },
    vsiConfig: {
      enabled: false,
      fabricServerHost: 'vsi-fabric.local:9001',
      stepSizeMs: 20,
      clients: [
        { name: 'CARLA Client (C++)', role: 'sense_actuate', gateway: 'Ethernet Gateway', status: 'configured' },
        { name: 'ROS2 Autonomy Node', role: 'compute', gateway: 'CAN/ROS2 Gateway', status: 'configured' },
      ],
      connections: [],
    },
    validationChecks: [
      { id: 'v1', label: 'Schema validation', layer: 'Schema', passed: true, detail: 'All parameter ranges verified.' },
      { id: 'v2', label: 'CARLA + ROS2 direct loop', layer: 'Simulation Hub', passed: true, detail: '2-client loop validated (VSI bypassed).' },
    ],
    aiGeneratedDraft: false,
    aiAnalysis: {
      summary:
        'Baseline TTC controller failed in 11 of 30 runs at speeds ≥ 45 km/h due to late pedestrian detection behind the parked van.',
      contributingFactors: [
        'Bounding-box detector remained occluded until pedestrian crossed 1.2 m into ego lane.',
        'Rule-based TTC threshold (1.5 s) triggered after minimum stopping distance was already exceeded.',
      ],
      evidenceRefs: ['RUN-023-018 (50 km/h, 0.40 μ, Collision at t=3.85s)', 'RUN-023-012 (45 km/h, 0.38 μ, Min Dist 0.0m)'],
      similarExperimentIds: ['exp-024'],
      recommendedNextExperiment: {
        title: 'Re-test Occlusion with VA Policy & Lower Approach Speed',
        objective: 'Test Vision-Action policy at 35–48 km/h to quantify braking onset improvement.',
        speedRangeKmh: [35, 48],
        frictionRange: [0.35, 0.55],
        runs: 20,
        rationale: 'Baseline rule-based TTC lacks predictive occlusion priors.',
      },
    },
    tags: ['pedestrian', 'occlusion', 'failure-analysis'],
    isDemoData: true,
  },
  {
    id: 'exp-022',
    code: 'EXP-022',
    title: 'Highway Cut-In Fog Resilience Verification',
    objective: 'Verify lane-keeping and emergency deceleration stability during high-speed highway cut-ins in morning fog.',
    scenarioId: 'scen-hwy-fog',
    status: 'COMPLETED',
    createdAt: '2026-12-01 14:15',
    updatedAt: '2026-12-01 16:12',
    author: 'Dareen Emam',
    approvedBy: 'Dareen Emam',
    approvedAt: '2026-12-01 14:18',
    targetRuns: 30,
    completedRuns: 30,
    parameters: {
      speedKmh: { name: 'speedKmh', label: 'Highway Cruise Speed', unit: 'km/h', min: 65, max: 90, step: 5, defaultValue: 78 },
      friction: { name: 'friction', label: 'Dry/Damp Friction', unit: 'μ', min: 0.6, max: 0.8, step: 0.05, defaultValue: 0.65 },
      vehicleMassKg: 1840,
      weather: 'fog',
      trafficDensity: 'high',
      pedestrianCrossing: false,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2', 'Autoware*'],
      carlaMap: 'Town04',
      maxDurationSec: 25,
      fixedDeltaSec: 0.02,
    },
    drivingAgentConfig: {
      interfaceVersion: 'DrivingAgentInterface v1.2',
      methodology: 'vision_action',
      modelLabel: 'VA-BrakingPolicy (Feasibility Candidate)',
      latencyBudgetMs: 45,
    },
    vsiConfig: {
      enabled: false,
      fabricServerHost: 'vsi-fabric.local:9001',
      stepSizeMs: 20,
      clients: [],
      connections: [],
    },
    validationChecks: [
      { id: 'v1', label: 'Schema & parameter validation', layer: 'Schema', passed: true, detail: 'Valid highway speed envelope.' },
    ],
    aiGeneratedDraft: false,
    aiAnalysis: {
      summary:
        '28 of 30 runs passed with zero collisions; 2 warning events occurred at 90 km/h with max lane deviation 0.34 m.',
      contributingFactors: [
        'High pavement friction (0.65 μ) preserved sufficient deceleration margin despite 38 m fog visibility.',
      ],
      evidenceRefs: ['RUN-022-027 (90 km/h, 0.60 μ, Warning)'],
      similarExperimentIds: [],
      recommendedNextExperiment: null,
    },
    tags: ['highway', 'fog', 'completed'],
    isDemoData: true,
  },
  {
    id: 'exp-026',
    code: 'EXP-026',
    title: 'VSI Multi-Client Hydraulic Brake Coupling (Amesim Candidate)',
    objective: 'Evaluate synchronized VSI Fabric Server co-simulation when adding Simcenter Amesim hydraulic brake dynamics as a third client.',
    scenarioId: 'scen-low-fric',
    status: 'DRAFT',
    createdAt: '2026-12-03 08:55',
    updatedAt: '2026-12-03 08:55',
    author: 'Rana El-Mahdy',
    approvedBy: null,
    approvedAt: null,
    targetRuns: 15,
    completedRuns: 0,
    parameters: {
      speedKmh: { name: 'speedKmh', label: 'Entry Speed', unit: 'km/h', min: 55, max: 80, step: 5, defaultValue: 70 },
      friction: { name: 'friction', label: 'Standing Water Friction', unit: 'μ', min: 0.22, max: 0.35, step: 0.03, defaultValue: 0.25 },
      vehicleMassKg: 1960,
      weather: 'heavy_rain',
      trafficDensity: 'low',
      pedestrianCrossing: false,
    },
    simulationConfig: {
      adapters: ['CARLA', 'ROS2', 'VSI', 'Amesim*'],
      carlaMap: 'Town04',
      maxDurationSec: 20,
      fixedDeltaSec: 0.01,
    },
    drivingAgentConfig: {
      interfaceVersion: 'DrivingAgentInterface v1.2',
      methodology: 'vla_candidate',
      modelLabel: 'VLA-ReasoningDriver (Feasibility Study)',
      latencyBudgetMs: 95,
    },
    vsiConfig: {
      enabled: true,
      fabricServerHost: 'vsi-fabric.local:9001',
      stepSizeMs: 10,
      clients: [
        { name: 'CARLA Client (C++)', role: 'sense_actuate', gateway: 'Ethernet Gateway', status: 'configured' },
        { name: 'ROS2 Autonomy Node', role: 'compute', gateway: 'CAN/ROS2 Gateway', status: 'configured' },
        { name: 'Simcenter Amesim* Brake FMU', role: 'physics_candidate', gateway: 'FMU Gateway', status: 'candidate_unconnected' },
      ],
      connections: [
        { sourceClient: 'ROS2 Autonomy Node', sourceSignal: 'controlCmd', targetClient: 'Simcenter Amesim* Brake FMU', targetSignal: 'brakePressureReq', protocol: 'CAN', dataType: 'Float64' },
        { sourceClient: 'Simcenter Amesim* Brake FMU', sourceSignal: 'wheelTorque', targetClient: 'CARLA Client (C++)', targetSignal: 'axleTorqueIn', protocol: 'VSI-Packet', dataType: 'TorqueVec4' },
      ],
    },
    validationChecks: [
      { id: 'v1', label: 'Schema validation', layer: 'Schema', passed: true, detail: 'Parameter ranges valid.' },
      { id: 'v2', label: 'Simcenter Amesim* FMU availability', layer: 'VSI Config', passed: false, detail: 'Optional candidate Amesim FMU model not yet attached in workspace.' },
    ],
    aiGeneratedDraft: false,
    tags: ['vsi', 'amesim-candidate', 'draft'],
    isDemoData: true,
  },
];

export const INITIAL_RUNS: SimulationRun[] = [
  {
    id: 'RUN-024-037',
    experimentId: 'exp-024',
    runNumber: 37,
    timestamp: '2026-12-03 09:11:42',
    scenarioId: 'scen-eb-wet',
    speedKmh: 62,
    friction: 0.35,
    weather: 'wet_rain',
    drivingMethodology: 'vision_action',
    vsiSynced: true,
    status: 'RUNNING',
    durationSec: 5.0,
    kpis: {
      safetyScorePct: 82,
      collisionDetected: false,
      minDistanceM: 3.1,
      minTtcSec: 1.4,
      stoppingDistanceM: 44.2,
      targetStoppingDistanceM: 41.0,
      maxLaneDeviationM: 0.22,
      brakeResponseMs: 185,
      outcome: 'WARNING',
    },
    telemetry: buildBrakingTelemetry(62, 0.35, false),
    reproducibilityHash: 'sha256:9f4a21c8e7b031a4',
    isDemoData: true,
  },
  {
    id: 'RUN-024-031',
    experimentId: 'exp-024',
    runNumber: 31,
    timestamp: '2026-12-03 08:54:18',
    scenarioId: 'scen-eb-wet',
    speedKmh: 68,
    friction: 0.28,
    weather: 'wet_rain',
    drivingMethodology: 'vision_action',
    vsiSynced: true,
    status: 'FAILED',
    durationSec: 5.0,
    kpis: {
      safetyScorePct: 34,
      collisionDetected: true,
      minDistanceM: 0.0,
      minTtcSec: 0.42,
      stoppingDistanceM: 53.8,
      targetStoppingDistanceM: 42.0,
      maxLaneDeviationM: 0.39,
      brakeResponseMs: 210,
      outcome: 'FAIL',
    },
    telemetry: buildBrakingTelemetry(68, 0.28, true),
    failureTimeline: [
      {
        timestampSec: 0.0,
        phase: 'NORMAL',
        title: 'Nominal Cruise on Wet Asphalt',
        vehicleState: 'Speed 68.0 km/h · Lane offset 0.04 m · Nominal tracking',
        environmentState: 'Wet rain · Friction μ = 0.28 · Lead vehicle 42.0 m ahead',
        controlCmd: 'throttle 22% · brake 0% · steer +0.1°',
      },
      {
        timestampSec: 0.95,
        phase: 'ABNORMAL',
        title: 'Delayed Perception Lock & ABS Saturation',
        vehicleState: 'Speed 66.8 km/h · TTC dropped to 1.18 s · Wheel slip 19%',
        environmentState: 'Lead vehicle braking at -6.4 m/s² · Surface spray noise',
        controlCmd: 'throttle 0% · brake 96% · ABS modulation active',
        kpiViolation: 'Brake response latency 210 ms (> 150 ms target)',
      },
      {
        timestampSec: 3.65,
        phase: 'FAILURE',
        title: 'Forward Collision Detected with Lead Vehicle',
        vehicleState: 'Impact speed 18.4 km/h · Stopping distance deficit 11.8 m',
        environmentState: 'Friction μ = 0.28 insufficient for 68 km/h closure',
        controlCmd: 'brake 96% · Emergency halt post-contact',
        kpiViolation: 'Collision = TRUE · Min Distance 0.00 m · Min TTC 0.42 s (< 1.20 s)',
      },
    ],
    reproducibilityHash: 'sha256:3c7e19d4a2f809b1',
    isDemoData: true,
  },
  {
    id: 'RUN-024-024',
    experimentId: 'exp-024',
    runNumber: 24,
    timestamp: '2026-12-03 08:41:09',
    scenarioId: 'scen-eb-wet',
    speedKmh: 50,
    friction: 0.45,
    weather: 'wet_rain',
    drivingMethodology: 'vision_action',
    vsiSynced: true,
    status: 'COMPLETED',
    durationSec: 5.0,
    kpis: {
      safetyScorePct: 95,
      collisionDetected: false,
      minDistanceM: 10.4,
      minTtcSec: 2.35,
      stoppingDistanceM: 31.6,
      targetStoppingDistanceM: 42.0,
      maxLaneDeviationM: 0.14,
      brakeResponseMs: 140,
      outcome: 'PASS',
    },
    telemetry: buildBrakingTelemetry(50, 0.45, false),
    reproducibilityHash: 'sha256:7b11c0f5e8a299d3',
    isDemoData: true,
  },
  {
    id: 'RUN-023-018',
    experimentId: 'exp-023',
    runNumber: 18,
    timestamp: '2026-12-02 19:08:51',
    scenarioId: 'scen-ped-occ',
    speedKmh: 50,
    friction: 0.4,
    weather: 'wet_rain',
    drivingMethodology: 'baseline_rule',
    vsiSynced: false,
    status: 'FAILED',
    durationSec: 5.0,
    kpis: {
      safetyScorePct: 28,
      collisionDetected: true,
      minDistanceM: 0.0,
      minTtcSec: 0.35,
      stoppingDistanceM: 45.1,
      targetStoppingDistanceM: 36.0,
      maxLaneDeviationM: 0.28,
      brakeResponseMs: 245,
      outcome: 'FAIL',
    },
    telemetry: buildBrakingTelemetry(50, 0.4, true),
    failureTimeline: [
      {
        timestampSec: 0.0,
        phase: 'NORMAL',
        title: 'Approach Toward Parked Delivery Van',
        vehicleState: 'Speed 50.0 km/h · Lane center 0.05 m',
        environmentState: 'Urban crosswalk · Occlusion zone active on right curb',
        controlCmd: 'throttle 18% · brake 0%',
      },
      {
        timestampSec: 1.4,
        phase: 'ABNORMAL',
        title: 'Pedestrian Emerges from Occlusion',
        vehicleState: 'Distance 19.2 m · Baseline detector triggers 245 ms later',
        environmentState: 'Wet asphalt μ = 0.40 · Pedestrian velocity 1.4 m/s',
        controlCmd: 'brake 85% (delayed)',
        kpiViolation: 'TTC threshold 1.5 s breached before full brake pressure',
      },
      {
        timestampSec: 3.85,
        phase: 'FAILURE',
        title: 'Pedestrian Contact Event',
        vehicleState: 'Residual speed 11.2 km/h at crosswalk line',
        environmentState: 'Collision recorded by CARLA collision sensor',
        controlCmd: 'brake 100%',
        kpiViolation: 'Collision = TRUE · Min Distance 0.00 m',
      },
    ],
    reproducibilityHash: 'sha256:5e88a41b9d2c7710',
    isDemoData: true,
  },
  {
    id: 'RUN-022-027',
    experimentId: 'exp-022',
    runNumber: 27,
    timestamp: '2026-12-01 15:58:02',
    scenarioId: 'scen-hwy-fog',
    speedKmh: 90,
    friction: 0.6,
    weather: 'fog',
    drivingMethodology: 'vision_action',
    vsiSynced: false,
    status: 'COMPLETED',
    durationSec: 5.0,
    kpis: {
      safetyScorePct: 86,
      collisionDetected: false,
      minDistanceM: 4.8,
      minTtcSec: 1.55,
      stoppingDistanceM: 48.9,
      targetStoppingDistanceM: 52.0,
      maxLaneDeviationM: 0.34,
      brakeResponseMs: 162,
      outcome: 'WARNING',
    },
    telemetry: buildBrakingTelemetry(90, 0.6, false),
    reproducibilityHash: 'sha256:1d90f32a6c4e8122',
    isDemoData: true,
  },
];

export const INITIAL_RED_TEAM_SESSION: RedTeamSession = {
  id: 'rt-024',
  experimentId: 'exp-024',
  strategy: 'Adaptive Boundary-Refinement Search (Speed × Road Friction)',
  searchBudgetRuns: 50,
  executedRuns: 37,
  status: 'COMPLETED',
  escalationChain: [
    { step: 1, label: 'Wet Rain Baseline', conditionSummary: '50 km/h · μ = 0.55 · No pedestrian', outcome: 'SAFE' },
    { step: 2, label: '+ Reduced Friction', conditionSummary: '55 km/h · μ = 0.38 · Wet asphalt', outcome: 'SAFE' },
    { step: 3, label: '+ Elevated Speed', conditionSummary: '62 km/h · μ = 0.35 · Warning TTC 1.4 s', outcome: 'WARNING' },
    { step: 4, label: '+ High Speed / Low Friction', conditionSummary: '68 km/h · μ = 0.28 · Stopping deficit', outcome: 'FAILURE' },
  ],
  discoveredBoundarySummary:
    'Safety transition lies along a diagonal frontier: braking remains safe below 55 km/h down to μ=0.28, enters a warning margin (TTC < 1.5 s) around 60–70 km/h at μ=0.30–0.42, and fails consistently above 65 km/h when μ ≤ 0.35.',
  boundaryPoints: (() => {
    const raw: Array<[number, number, string]> = [
      [38, 0.60, 'Baseline'], [42, 0.54, 'Baseline'], [45, 0.48, 'Baseline'], [48, 0.61, 'Baseline'],
      [52, 0.55, 'Baseline'], [56, 0.58, 'Baseline'], [60, 0.52, 'Elevated Speed'], [64, 0.59, 'Elevated Speed'],
      [70, 0.56, 'High Speed'], [74, 0.62, 'High Speed'], [40, 0.42, 'Low Friction'], [46, 0.36, 'Low Friction'],
      [50, 0.45, 'Low Friction'], [53, 0.32, 'Low Friction'], [58, 0.44, 'Boundary Probe'], [62, 0.48, 'Boundary Probe'],
      [44, 0.27, 'Low Friction'], [49, 0.25, 'Low Friction'], [55, 0.28, 'Boundary Probe'], [61, 0.41, 'Boundary Probe'],
      [62, 0.35, 'Boundary Probe'], [65, 0.39, 'Boundary Probe'], [68, 0.43, 'High Speed'], [72, 0.46, 'High Speed'],
      [78, 0.51, 'High Speed'], [82, 0.54, 'High Speed'], [57, 0.24, 'Adversarial'], [63, 0.31, 'Adversarial'],
      [66, 0.33, 'Adversarial'], [68, 0.28, 'Adversarial'], [71, 0.35, 'Adversarial'], [74, 0.29, 'Adversarial'],
      [77, 0.38, 'Adversarial'], [79, 0.26, 'Adversarial'], [81, 0.40, 'Adversarial'], [83, 0.32, 'Adversarial'],
      [84, 0.22, 'Adversarial'],
    ];
    return raw.map(([speed, friction, esc], idx): RedTeamBoundaryPoint => {
      const demand = (speed - 35) / 50;
      const grip = (friction - 0.2) / 0.45;
      const margin = grip - demand * 0.88;
      let classification: 'SAFE' | 'WARNING' | 'FAILURE' = 'SAFE';
      if (margin < -0.1) classification = 'FAILURE';
      else if (margin < 0.14) classification = 'WARNING';

      return {
        id: `rt-pt-${idx + 1}`,
        runId: idx === 20 ? 'RUN-024-037' : idx === 29 ? 'RUN-024-031' : `RUN-024-${String(idx + 1).padStart(3, '0')}`,
        speedKmh: speed,
        friction,
        classification,
        minDistanceM: classification === 'FAILURE' ? 0 : classification === 'WARNING' ? Number((1.8 + margin * 8).toFixed(1)) : Number((6.5 + margin * 12).toFixed(1)),
        minTtcSec: classification === 'FAILURE' ? 0.42 : classification === 'WARNING' ? 1.38 : 2.45,
        escalationLabel: esc,
      };
    });
  })(),
  candidateScenarios: [
    {
      id: 'cand-1',
      label: 'Wet Boundary Probe · 64 km/h · μ = 0.33',
      speedKmh: 64,
      friction: 0.33,
      weather: 'wet_rain',
      pedestrian: false,
      rationale: 'Targets highest entropy point along the safe/failure diagonal frontier.',
      approvalStatus: 'PENDING_REVIEW',
    },
    {
      id: 'cand-2',
      label: 'Heavy Rain + Occluded Pedestrian · 54 km/h · μ = 0.30',
      speedKmh: 54,
      friction: 0.3,
      weather: 'heavy_rain',
      pedestrian: true,
      rationale: 'Tests whether adding pedestrian crossing shifts the unsafe speed threshold below 55 km/h.',
      approvalStatus: 'PENDING_REVIEW',
    },
    {
      id: 'cand-3',
      label: 'High-Speed Wet Recovery · 70 km/h · μ = 0.38',
      speedKmh: 70,
      friction: 0.38,
      weather: 'wet_rain',
      pedestrian: false,
      rationale: 'Verifies upper friction margin needed to avoid collision at 70 km/h.',
      approvalStatus: 'APPROVED_FOR_QUEUE',
    },
  ],
};

export const INITIAL_AGENT_MESSAGES: AgentMessage[] = [
  {
    id: 'msg-1',
    role: 'engineer',
    timestamp: '08:09',
    content: 'Find the conditions where emergency braking becomes unsafe on wet roads across realistic urban and arterial speeds.',
  },
  {
    id: 'msg-2',
    role: 'agent',
    timestamp: '08:09',
    reasoningStage: 'Plan Validator → Engineer Review & Approval Gate',
    content:
      'I retrieved prior wet-road braking telemetry from Engineering Memory (EXP-023) and formulated a bounded 50-run sweep across approach speed (35–85 km/h) and tire-road friction (0.20–0.65 μ). All Simulation Hub tool requests are validated and paused at the Approval Gate — nothing is queued until you approve.',
    toolCalls: [
      { tool: 'create_scenario()', args: 'base="SCN-EB-01", weather="wet_rain", traffic="medium"', status: 'VALIDATED', note: 'Mapped to CARLA Town03' },
      { tool: 'configure_experiment()', args: 'speed=[35..85], friction=[0.20..0.65], runs=50', status: 'VALIDATED', note: 'VSI Fabric sync enabled (20 ms step)' },
      { tool: 'validate_experiment()', args: 'experiment="EXP-024"', status: 'VALIDATED', note: 'All 4 schema & hub checks passed' },
      { tool: 'run_simulation()', args: 'experiment="EXP-024"', status: 'BLOCKED_REQUIRES_APPROVAL', note: 'Paused at Engineer Review Gate' },
    ],
    memoryCitations: [
      { experimentCode: 'EXP-023', finding: 'Pedestrian occlusion braking degraded sharply at μ ≤ 0.42 and speed ≥ 45 km/h.' },
    ],
  },
  {
    id: 'msg-3',
    role: 'engineer',
    timestamp: '09:12',
    content: 'Why did EXP-024 run #31 fail, and what should we test next?',
  },
  {
    id: 'msg-4',
    role: 'agent',
    timestamp: '09:12',
    reasoningStage: 'Result Interpretation → Recommendation',
    content:
      'Run RUN-024-031 (68 km/h, μ = 0.28) exceeded the 42.0 m target stopping clearance by 11.8 m, resulting in contact at 18.4 km/h (Min TTC 0.42 s). The primary contributing factors were physical friction saturation (3.1 m/s² max deceleration) combined with a 210 ms wet-camera perception delay. I recommend a focused 24-run sweep between 60–70 km/h and μ = 0.30–0.40 to map the exact transition boundary.',
    toolCalls: [
      { tool: 'retrieve_results()', args: 'run_id="RUN-024-031"', status: 'EXECUTED_DEMO', note: 'Loaded KPIs & telemetry stream' },
      { tool: 'analyze_failure()', args: 'run_id="RUN-024-031"', status: 'EXECUTED_DEMO', note: 'Identified deceleration deficit & perception latency' },
      { tool: 'create_followup_experiment()', args: 'speed=[60..70], friction=[0.30..0.40], runs=24', status: 'BLOCKED_REQUIRES_APPROVAL', note: 'Created EXP-025 draft awaiting approval' },
    ],
    proposedExperimentDraft: {
      title: 'Focused Wet-Braking Transition Sweep (60–70 km/h)',
      objective: 'Pinpoint the exact pass/fail transition boundary between 60–70 km/h and friction 0.30–0.40.',
      scenarioId: 'scen-eb-wet',
      speedMin: 60,
      speedMax: 70,
      frictionMin: 0.3,
      frictionMax: 0.4,
      weather: 'wet_rain',
      traffic: 'medium',
      targetRuns: 24,
      drivingMethodology: 'vision_action',
    },
  },
];

export const INITIAL_ALERTS: WorkspaceAlert[] = [
  {
    id: 'alert-1',
    severity: 'warning',
    title: 'Approval Gate Pending · EXP-025',
    detail: 'AI-recommended follow-up sweep (60–70 km/h, μ 0.30–0.40) is validated and awaiting engineer approval.',
    experimentId: 'exp-025',
    targetPath: '/experiments',
  },
  {
    id: 'alert-2',
    severity: 'critical',
    title: 'Collision Threshold Breached · RUN-024-031',
    detail: '68 km/h at μ=0.28 resulted in stopping distance deficit of 11.8 m. Failure timeline ready.',
    experimentId: 'exp-024',
    targetPath: '/failure-analysis',
  },
  {
    id: 'alert-3',
    severity: 'info',
    title: 'Candidate Physics Client Unconnected · EXP-026',
    detail: 'Simcenter Amesim* brake FMU model is marked candidate_unconnected in VSI Fabric configuration.',
    experimentId: 'exp-026',
    targetPath: '/experiments',
  },
];

export const INITIAL_ENGINEERING_MEMORY: EngineeringMemoryEntry[] = [
  {
    id: 'mem-1',
    experimentCode: 'EXP-024',
    title: 'Wet-Road Emergency Braking Safety Frontier',
    category: 'Safety Boundary',
    recordedAt: '2026-12-03 09:12',
    keyFinding: 'Braking fails consistently above 65 km/h when tire friction μ ≤ 0.35; warning zone clusters at 60–70 km/h and μ 0.30–0.42.',
    parameterSummary: 'Speed 35–85 km/h · Friction 0.20–0.65 μ · VA-BrakingPolicy',
    linkedRunId: 'RUN-024-031',
  },
  {
    id: 'mem-2',
    experimentCode: 'EXP-023',
    title: 'Pedestrian Occlusion Latency Bottleneck',
    category: 'Failure Pattern',
    recordedAt: '2026-12-02 19:22',
    keyFinding: 'Rule-based TTC controller triggers 245 ms after pedestrian exits parked van occlusion, exceeding stopping margin at ≥ 45 km/h.',
    parameterSummary: 'Speed 30–60 km/h · Friction 0.35–0.65 μ · Baseline TTC',
    linkedRunId: 'RUN-023-018',
  },
  {
    id: 'mem-3',
    experimentCode: 'EXP-022',
    title: 'Highway Fog Lateral Stability Margin',
    category: 'Verification',
    recordedAt: '2026-12-01 16:12',
    keyFinding: '28 of 30 runs passed in 38 m fog visibility when dry/damp friction remained ≥ 0.60 μ; max lane offset 0.34 m at 90 km/h.',
    parameterSummary: 'Speed 65–90 km/h · Friction 0.60–0.80 μ · VA-BrakingPolicy',
    linkedRunId: 'RUN-022-027',
  },
];

export const INITIAL_LOOP_ACTIVITY: LoopActivityEvent[] = [
  {
    id: 'loop-1',
    time: '08:09',
    stage: 'Goal → Draft',
    detail: 'Engineering AI formulated EXP-024 (50-run wet braking sweep) from Engineering Memory.',
    actionLabel: 'Inspect AI',
    targetPath: '/assistant',
  },
  {
    id: 'loop-2',
    time: '08:14',
    stage: 'Approval Gate',
    detail: 'Engineer approved EXP-024; Simulation Hub configured CARLA Town03 + ROS2 + VSI.',
    actionLabel: 'Open Studio',
    targetPath: '/experiments',
    experimentId: 'exp-024',
  },
  {
    id: 'loop-3',
    time: '08:54',
    stage: 'Failure Detected',
    detail: 'RUN-024-031 collided at 68 km/h, μ=0.28 (stopping deficit 11.8 m).',
    actionLabel: 'Investigate',
    targetPath: '/failure-analysis',
    runId: 'RUN-024-031',
  },
  {
    id: 'loop-4',
    time: '09:05',
    stage: 'Next Experiment',
    detail: 'AI recommended focused sweep EXP-025 (60–70 km/h, μ 0.30–0.40), now awaiting approval.',
    actionLabel: 'Review Gate',
    targetPath: '/experiments',
    experimentId: 'exp-025',
  },
];

export function generateMockAgentResponse(prompt: string): AgentMessage {
  const lower = prompt.toLowerCase();
  const isPedestrian = lower.includes('pedestrian') || lower.includes('cross');
  const isFog = lower.includes('fog') || lower.includes('highway') || lower.includes('cut');
  const isLowFriction = lower.includes('ice') || lower.includes('slip') || lower.includes('friction') || lower.includes('wet');

  const weather: WeatherCondition = isFog ? 'fog' : isLowFriction || !lower.includes('clear') ? 'wet_rain' : 'clear';
  const scenarioId = isPedestrian ? 'scen-ped-occ' : isFog ? 'scen-hwy-fog' : 'scen-eb-wet';
  const speedMin = isPedestrian ? 35 : isFog ? 70 : 50;
  const speedMax = isPedestrian ? 58 : isFog ? 95 : 80;
  const frictionMin = isLowFriction ? 0.22 : 0.32;
  const frictionMax = isLowFriction ? 0.42 : 0.60;
  const traffic: TrafficDensity = isFog ? 'high' : 'medium';
  const methodology: DrivingAgentMethodology = lower.includes('vla')
    ? 'vla_candidate'
    : lower.includes('baseline')
      ? 'baseline_rule'
      : 'vision_action';

  return {
    id: `msg-${Date.now()}`,
    role: 'agent',
    timestamp: new Date().toTimeString().slice(0, 5),
    reasoningStage: 'Intent Understanding → Experiment Planner → Plan Validator',
    content: `I parsed your objective into a structured Experiment Draft targeting ${isPedestrian ? 'occluded pedestrian crossing' : isFog ? 'highway cut-in in fog' : 'wet-road emergency braking'}. Review the parameter ranges below and send to the Experiment Studio Approval Gate when ready.`,
    toolCalls: [
      {
        tool: 'create_scenario()',
        args: `base="${scenarioId}", weather="${weather}", traffic="${traffic}"`,
        status: 'VALIDATED',
        note: 'Scenario template resolved',
      },
      {
        tool: 'configure_experiment()',
        args: `speed=[${speedMin}..${speedMax}], friction=[${frictionMin}..${frictionMax}], runs=30`,
        status: 'VALIDATED',
        note: 'Parameter sweep bounded',
      },
      {
        tool: 'run_simulation()',
        args: 'status="gated"',
        status: 'BLOCKED_REQUIRES_APPROVAL',
        note: 'Requires explicit engineer review & approval',
      },
    ],
    proposedExperimentDraft: {
      title: isPedestrian
        ? 'AI Draft: Pedestrian Occlusion Braking Sweep'
        : isFog
          ? 'AI Draft: Highway Fog Cut-In Margin Test'
          : 'AI Draft: Wet-Road Braking Envelope Discovery',
      objective: prompt.trim(),
      scenarioId,
      speedMin,
      speedMax,
      frictionMin,
      frictionMax,
      weather,
      traffic,
      targetRuns: 30,
      drivingMethodology: methodology,
    },
    memoryCitations: [
      { experimentCode: 'EXP-024', finding: 'High-speed braking sensitivity increases sharply below μ = 0.38.' },
    ],
  };
}
