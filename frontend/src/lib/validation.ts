import type { Experiment, ValidationCheck } from './types';

export function evaluateValidationChecks(exp: Experiment): ValidationCheck[] {
  const speedValid =
    exp.parameters.speedKmh.min >= 10 &&
    exp.parameters.speedKmh.max <= 140 &&
    exp.parameters.speedKmh.min <= exp.parameters.speedKmh.max;
  const frictionValid =
    exp.parameters.friction.min >= 0.1 &&
    exp.parameters.friction.max <= 1.0 &&
    exp.parameters.friction.min <= exp.parameters.friction.max;
  const objectiveValid = exp.objective.trim().length >= 12;
  const runsValid = exp.targetRuns >= 1 && exp.targetRuns <= 200;
  const hasAmesimCandidate = exp.simulationConfig.adapters.includes('Amesim*');

  return [
    {
      id: 'chk-obj',
      label: 'Engineering objective & experiment metadata',
      layer: 'Schema',
      passed: objectiveValid,
      detail: objectiveValid
        ? 'Clear engineering objective specified.'
        : 'Objective must be at least 12 characters so Evaluation & AI layers have a measurable target.',
    },
    {
      id: 'chk-param',
      label: 'Parameter ranges & physical feasibility',
      layer: 'Parameters',
      passed: speedValid && frictionValid && runsValid,
      detail:
        speedValid && frictionValid && runsValid
          ? `Speed [${exp.parameters.speedKmh.min}–${exp.parameters.speedKmh.max} km/h], friction [${exp.parameters.friction.min}–${exp.parameters.friction.max} μ], ${exp.targetRuns} runs.`
          : 'Check speed bounds (10–140 km/h), friction bounds (0.10–1.00), or run count (1–200).',
    },
    {
      id: 'chk-hub',
      label: 'Simulation Hub adapter contract',
      layer: 'Simulation Hub',
      passed: exp.simulationConfig.adapters.includes('CARLA'),
      detail: exp.simulationConfig.adapters.includes('CARLA')
        ? `Adapters configured: ${exp.simulationConfig.adapters.join(', ')}.`
        : 'CARLA environment adapter is required for autonomous vehicle runs.',
    },
    {
      id: 'chk-vsi',
      label: 'VSI Digital Twin & candidate components',
      layer: 'VSI Config',
      passed: !hasAmesimCandidate,
      detail: hasAmesimCandidate
        ? 'Simcenter Amesim* candidate FMU selected; verify availability before live execution or remove optional candidate.'
        : exp.vsiConfig.enabled
          ? `VSI Fabric Server step synchronized at ${exp.vsiConfig.stepSizeMs} ms.`
          : '2-client CARLA + ROS2 direct loop (VSI synchronization disabled).',
    },
  ];
}
