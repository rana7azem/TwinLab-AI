import type { Experiment } from '../../../lib/types';
import { apiClient, USE_MOCK_DATA } from '../../../services/api';
import { INITIAL_EXPERIMENTS } from '../../../services/mockData';

export const experimentsService = {
  async list(signal?: AbortSignal): Promise<Experiment[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_EXPERIMENTS);
    return apiClient.get<Experiment[]>('/experiments', { signal });
  },

  async create(payload: Experiment, signal?: AbortSignal): Promise<Experiment> {
    if (USE_MOCK_DATA) return Promise.resolve({ ...payload, isPersisted: true });
    const created = await apiClient.post<Experiment | undefined>('/experiments', payload, { signal });
    return { ...(created ?? payload), isPersisted: true };
  },

  async update(experimentId: string, payload: Experiment, signal?: AbortSignal): Promise<Experiment> {
    if (USE_MOCK_DATA) return Promise.resolve({ ...payload, isPersisted: true });
    const updated = await apiClient.put<Experiment | undefined>(
      `/experiments/${encodeURIComponent(experimentId)}`,
      payload,
      { signal }
    );
    return { ...(updated ?? payload), isPersisted: true };
  },

  async approveAndQueue(experimentId: string, updated: Experiment, signal?: AbortSignal): Promise<Experiment> {
    if (USE_MOCK_DATA) return Promise.resolve({ ...updated, isPersisted: true });
    const approved = await apiClient.post<Experiment | undefined>(
      `/experiments/${encodeURIComponent(experimentId)}/approve`,
      { approvedAt: updated.approvedAt, approvedBy: updated.approvedBy },
      { signal }
    );
    return { ...(approved ?? updated), isPersisted: true };
  },
};
