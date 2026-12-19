import type { ExperimentDraft, ExperimentResponse } from '../../../lib/experimentApi';
import { apiClient, ApiError } from '../../../services/api.ts';
import { errorText, readExperiment, toForm, toSpecification } from './liveDrafts.ts';

const path = '/engineering-agent/draft';
const proposalIdPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
export type Planner = 'deterministic' | 'gemini';
export interface Capabilities {
  gemini: 'available' | 'disabled' | 'credentials_missing';
  model: string;
}

export async function getCapabilities(signal?: AbortSignal) {
  const info = await apiClient.get<Capabilities>('/engineering-agent/capabilities', { signal });
  if (!['available', 'disabled', 'credentials_missing'].includes(info?.gemini) ||
      typeof info.model !== 'string' || !info.model.trim()) throw new Error('Invalid capabilities');
  return info;
}

const units = new Map([
  ['speedKmh', 'km/h'], ['initialSpeedKmh', 'km/h'], ['targetSpeedKmh', 'km/h'],
  ['leadVehicleSpeedKmh', 'km/h'], ['approachSpeedKmh', 'km/h'],
  ['friction', 'dimensionless'], ['followingDistanceMeters', 'm'],
  ['targetFollowingDistanceMeters', 'm'], ['visibilityMeters', 'm'],
  ['obstacleDistanceMeters', 'm'], ['lateralWindSpeedMps', 'm/s'],
  ['lidarPointCloudNoiseStdDevMeters', 'm'],
]);

export function parameterUnit(name: string) {
  return units.get(name) ?? 'unit unspecified';
}

interface Proposal {
  proposalId: string;
  draft: ExperimentDraft;
  validation: { valid: boolean; errors: string[] };
  planner: Planner;
  model: string | null;
}

export type ReviewState =
  | { phase: 'empty' | 'generating' }
  | { phase: 'error'; message: string }
  | ({ phase: 'review' | 'saving'; message?: string } & Proposal)
  | { phase: 'saved'; id: string };

function message(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 409) return 'The proposal expired or changed. Generate and review a new proposal.';
    if (error.status === 502) return 'Generation failed. Check provider availability before trying again.';
    if (error.status === 408 || error.status === 504) return 'The request timed out. Check your connection and try again.';
    let code: unknown;
    try {
      code = JSON.parse(error.detail)?.code;
    } catch {
      // Never render arbitrary gateway or provider text.
    }
    if (code === 'gemini_disabled') return 'Gemini is disabled on this server.';
    if (code === 'gemini_credentials_missing') return 'Gemini credentials are missing on the server.';
    if (code === 'unsupported_parameter') return 'Unsupported parameter or ambiguous unit. Clarify the objective.';
    if (code === 'duplicate_parameter') return 'The proposal contains duplicate parameters. Revise the objective.';
    if (error.status === 422) return 'Validation failed. Check the objective, parameter names and units.';
    if (error.status === 503 || error.status === 0) return errorText(error);
  }
  return 'The request could not be completed.';
}

type Update = (state: ReviewState) => void;

export async function generateDraft(
  objective: string, update: Update, planner: Planner = 'deterministic', signal?: AbortSignal,
) {
  if (signal?.aborted) return;
  const text = objective.trim();
  if (!text) {
    update({ phase: 'error', message: 'Enter an engineering objective.' });
    return;
  }
  update({ phase: 'generating' });
  try {
    const request = planner === 'gemini' ? { objective: text, planner } : { objective: text };
    const proposal = await apiClient.post<Proposal>(path, request, { timeoutMs: 45_000, signal });
    if (signal?.aborted) return;
    const spec = proposal?.draft?.specification;
    if (
      typeof proposal?.proposalId !== 'string' || !proposalIdPattern.test(proposal.proposalId) ||
      proposal.planner !== planner ||
      (planner === 'gemini' ? typeof proposal.model !== 'string' || !proposal.model.trim() : proposal.model !== null) ||
      proposal.validation?.valid !== true || !Array.isArray(proposal.validation.errors) ||
      proposal.validation.errors.length || !Array.isArray(spec?.scenarios) || !spec.scenarios.length ||
      !spec.scenarios.every((scenario) =>
        [scenario.name, scenario.environment, scenario.weather, scenario.roadSurface, scenario.trafficLevel]
          .every((field) => field === undefined || (typeof field === 'string' && field.trim()))) ||
      !Array.isArray(spec.evaluationMetrics) || !spec.evaluationMetrics.length ||
      !spec.evaluationMetrics.every((metric) => typeof metric === 'string' && metric.trim()) ||
      !spec.executionPlan || !Number.isSafeInteger(spec.executionPlan.runCount) ||
      spec.executionPlan.runCount < 1 || spec.objective !== text
    ) throw new Error();
    // Check Studio compatibility without normalizing or recreating the reviewed snapshot.
    toSpecification(toForm(spec));
    const { proposalId, draft, validation, model } = proposal;
    update({ phase: 'review', proposalId, draft, validation, planner: proposal.planner, model });
  } catch (error) {
    if (!signal?.aborted) update({ phase: 'error', message: error instanceof ApiError
      ? message(error) : 'The proposal did not pass structural or planner validation.' });
  }
}

const saving = new Set<string>();

export async function acceptDraft(state: ReviewState, update: Update) {
  if (state.phase !== 'review' || saving.has(state.proposalId)) return;
  const { proposalId, draft } = state;
  saving.add(proposalId);
  try {
    update({ ...state, phase: 'saving' });
    const row = readExperiment(
      await apiClient.post<ExperimentResponse>(path + '/accept', { accepted: true, proposalId, draft }),
    );
    if (row.sourceType !== 'ai_drafted' || row.status !== 'DRAFT') throw new Error();
    update({ phase: 'saved', id: row.id });
  } catch (error) {
    if (error instanceof ApiError && [409, 422].includes(error.status)) {
      update({ phase: 'error', message: message(error) });
    } else {
      update({ ...state, message: message(error) + ' Save unconfirmed. Retry this same proposal or check the Registry.' });
    }
  } finally {
    saving.delete(proposalId);
  }
}
