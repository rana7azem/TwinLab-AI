import type { ExperimentDraft, ExperimentResponse } from '../../../lib/experimentApi';
import { apiClient, ApiError } from '../../../services/api.ts';
import { errorText, readExperiment, toForm, toSpecification } from './liveDrafts.ts';

const path = '/engineering-agent/draft';
interface Proposal {
  proposalId: string;
  draft: ExperimentDraft;
  validation: { valid: boolean; errors: string[] };
}

export type ReviewState =
  | { phase: 'empty' | 'generating' }
  | { phase: 'error'; message: string }
  | { phase: 'review' | 'saving'; proposalId: string; draft: ExperimentDraft; message?: string }
  | { phase: 'saved'; id: string };

function message(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 409) return 'The proposal changed. Generate and review a new proposal.';
    if (error.status === 502) return 'Generation failed. Try again.';
    if (error.status === 422) {
      try {
        const detail = JSON.parse(error.detail);
        if (Array.isArray(detail.errors)) return detail.errors.join(' ');
      } catch {
        return 'Check the objective and proposal fields.';
      }
    }
    if (error.status === 503 || error.status === 0) return errorText(error);
  }
  return 'The request could not be completed. Check the Registry before retrying a save.';
}

type Update = (state: ReviewState) => void;

export async function generateDraft(objective: string, update: Update) {
  if (!objective.trim()) {
    update({ phase: 'error', message: 'Enter an engineering objective.' });
    return;
  }
  update({ phase: 'generating' });
  try {
    const proposal = await apiClient.post<Proposal>(path, { objective: objective.trim() });
    const spec = proposal?.draft?.specification;
    if (
      typeof proposal?.proposalId !== 'string' ||
      !proposal.proposalId ||
      !proposal.validation?.valid ||
      proposal.validation.errors.length ||
      !spec?.scenarios.length ||
      !spec.evaluationMetrics?.length ||
      !spec.executionPlan ||
      spec.objective !== objective.trim()
    ) {
      update({ phase: 'error', message: 'The proposal did not pass structural validation.' });
      return;
    }
    // Check representability in Studio without rewriting the reviewed wire content.
    toSpecification(toForm(spec));
    update({ phase: 'review', proposalId: proposal.proposalId, draft: proposal.draft });
  } catch (error) {
    update({ phase: 'error', message: message(error) });
  }
}

export async function acceptDraft(state: ReviewState, update: Update) {
  if (state.phase !== 'review') return;
  const { proposalId, draft } = state;
  update({ phase: 'saving', proposalId, draft });
  try {
    const row = readExperiment(
      await apiClient.post<ExperimentResponse>(path + '/accept', { accepted: true, proposalId, draft }),
    );
    if (row.sourceType !== 'ai_drafted' || row.status !== 'DRAFT') throw new Error();
    update({ phase: 'saved', id: row.id });
  } catch (error) {
    if (error instanceof ApiError && [409, 422].includes(error.status)) {
      update({ phase: 'error', message: message(error) });
    } else {
      update({ phase: 'review', proposalId, draft, message: message(error) });
    }
  }
}
