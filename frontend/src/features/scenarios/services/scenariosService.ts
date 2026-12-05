import type { ScenarioDefinition } from '../../../lib/types';
import { apiClient, USE_MOCK_DATA } from '../../../services/api';
import { INITIAL_SCENARIOS } from '../../../services/mockData';

export const scenariosService = {
  async list(signal?: AbortSignal): Promise<ScenarioDefinition[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_SCENARIOS);
    return apiClient.get<ScenarioDefinition[]>('/scenarios', { signal });
  },

  async createVariant(variant: ScenarioDefinition, signal?: AbortSignal): Promise<ScenarioDefinition> {
    if (USE_MOCK_DATA) return Promise.resolve(variant);
    const created = await apiClient.post<ScenarioDefinition | undefined>('/scenarios', variant, { signal });
    return created ?? variant;
  },
};
