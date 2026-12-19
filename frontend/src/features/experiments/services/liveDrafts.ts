import type {
  ExperimentDraft,
  ExperimentResponse,
  ExperimentSpecification,
  ParameterDefinition,
  ReplaceExperimentDraft,
  ScenarioDraft,
} from '../../../lib/experimentApi';
import { apiClient, ApiError } from '../../../services/api.ts';

export const pageSize = 10;

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
function resource(id: string) {
  if (!uuid.test(id)) throw new Error('Only a saved experiment UUID can be opened here.');
  return '/experiments/' + id;
}

export function errorText(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 404) return 'This experiment could not be found.';
    if (error.status === 503)
      return error.detail.includes('development_identity_unavailable')
        ? 'Configure an existing development engineer in the backend before using live drafts.'
        : 'Experiment storage is unavailable. Check the backend and database.';
    if (error.status === 0) return 'Cannot reach the Experiment API. Check the backend connection.';
    return error.detail;
  }
  return error instanceof Error ? error.message : 'Could not load the experiment.';
}

export function isConflict(error: unknown) {
  return error instanceof ApiError && error.status === 409;
}

export function readExperiment(row: ExperimentResponse, expectedId?: string) {
  if (
    !row ||
    !uuid.test(row.id) ||
    (expectedId && row.id !== expectedId) ||
    row.schemaVersion !== 'schema:experiment@1' ||
    !Number.isSafeInteger(row.specificationVersion) ||
    row.specificationVersion < 1 ||
    typeof row.specification?.objective !== 'string' ||
    !Array.isArray(row.specification.scenarios) ||
    !uuid.test(row.createdBy) ||
    !Number.isFinite(Date.parse(row.updatedAt))
  ) {
    throw new Error('Unexpected Experiment v1 response. Reload the registry before continuing.');
  }
  return row;
}

export const liveDrafts = {
  async list(offset: number, signal?: AbortSignal) {
    // Look ahead by one because the API returns an array without a total count.
    const rows = await apiClient.get<ExperimentResponse[]>(
      '/experiments?limit=' + (pageSize + 1) + '&offset=' + offset,
      { signal },
    );
    if (!Array.isArray(rows)) throw new Error('Expected an experiment list.');
    return { rows: rows.slice(0, pageSize).map((row) => readExperiment(row)), more: rows.length > pageSize };
  },
  async get(id: string, signal?: AbortSignal) {
    return readExperiment(await apiClient.get<ExperimentResponse>(resource(id), { signal }), id);
  },
  async save(form: DraftForm, base: ExperimentResponse | null) {
    const specification = toSpecification(form);
    if (!base) {
      const create: ExperimentDraft = { specification };
      return readExperiment(await apiClient.post<ExperimentResponse>('/experiments', create));
    }
    const replace: ReplaceExperimentDraft = {
      expectedSpecificationVersion: base.specificationVersion,
      specification,
    };
    return readExperiment(await apiClient.put<ExperimentResponse>(resource(base.id), replace), base.id);
  },
};

export type ScenarioForm = Omit<ScenarioDraft, 'parameterDefinition'> & { parameters: string };
export interface DraftForm {
  title: string;
  objective: string;
  description?: string;
  family: string;
  metrics: string[];
  runs: string;
  method: '' | 'grid' | 'random';
  scenarios: ScenarioForm[];
}

export function toForm(spec: ExperimentSpecification = { objective: '', scenarios: [] }): DraftForm {
  return {
    title: spec.name ?? '',
    objective: spec.objective,
    description: spec.description,
    family: spec.scenarioFamily ?? '',
    metrics: [...(spec.evaluationMetrics ?? [])],
    runs: spec.executionPlan?.runCount.toString() ?? '',
    method: spec.executionPlan?.variationMethod ?? '',
    scenarios: spec.scenarios.map(({ parameterDefinition, ...fields }) => ({
      ...fields,
      parameters: JSON.stringify(parameterDefinition, null, 2),
    })),
  };
}

function parseParameters(json: string, index: number): ParameterDefinition {
  const message =
    'Scenario ' + (index + 1) + ': use a nonempty JSON object of numeric lists or min/max ranges.';
  let parsed: unknown;
  try {
    parsed = JSON.parse(json);
  } catch {
    throw new Error(message);
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || !Object.keys(parsed).length)
    throw new Error(message);
  for (const [key, value] of Object.entries(parsed)) {
    const valid = Array.isArray(value)
      ? value.length > 0 && value.every(Number.isFinite)
      : value && Object.keys(value).length === 2 && Number.isFinite(value.min) && Number.isFinite(value.max);
    if (!key.trim() || !valid) throw new Error(message);
  }
  return parsed as ParameterDefinition;
}

export function toSpecification(form: DraftForm): ExperimentSpecification {
  if (!form.objective.trim()) throw new Error('Enter an objective.');
  const spec: ExperimentSpecification = {
    objective: form.objective,
    scenarios: form.scenarios.map((item, i) => {
      if (!item.name.trim()) throw new Error('Enter a name for scenario ' + (i + 1) + '.');
      const scenario: ScenarioDraft = {
        name: item.name,
        parameterDefinition: parseParameters(item.parameters, i),
      };
      for (const key of ['environment', 'weather', 'roadSurface', 'trafficLevel'] as const) {
        if (item[key]?.trim()) scenario[key] = item[key];
      }
      return scenario;
    }),
  };
  if (form.title.trim()) spec.name = form.title;
  if (form.description !== undefined) spec.description = form.description;
  if (form.family.trim()) spec.scenarioFamily = form.family;
  const [first, ...rest] = form.metrics.filter((metric) => metric.trim());
  if (first) spec.evaluationMetrics = [first, ...rest];
  if (form.runs || form.method) {
    const runCount = Number(form.runs);
    if (!Number.isSafeInteger(runCount) || runCount < 1) throw new Error('Enter a positive whole run count.');
    spec.executionPlan = { runCount };
    if (form.method) spec.executionPlan.variationMethod = form.method;
  }
  return spec;
}

// Start from the server revision and restore only edits deliberately selected by the user.
export function reconcile(latest: DraftForm, local: DraftForm, keys: (keyof DraftForm)[]): DraftForm {
  return { ...latest, ...Object.fromEntries(keys.map((key) => [key, local[key]])) };
}
