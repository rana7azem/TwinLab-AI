import type { AgentMessage } from '../../../lib/types';
import { apiClient, USE_MOCK_DATA } from '../../../services/api';
import { generateMockAgentResponse, INITIAL_AGENT_MESSAGES } from '../../../services/mockData';

export const assistantService = {
  async listMessages(signal?: AbortSignal): Promise<AgentMessage[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_AGENT_MESSAGES);
    return apiClient.get<AgentMessage[]>('/assistant/messages', { signal });
  },

  async submitObjective(
    prompt: string,
    context?: { experimentId?: string; runId?: string },
    signal?: AbortSignal
  ): Promise<AgentMessage> {
    if (USE_MOCK_DATA) return Promise.resolve(generateMockAgentResponse(prompt));
    return apiClient.post<AgentMessage>(
      '/assistant/draft',
      { prompt, experimentId: context?.experimentId, runId: context?.runId },
      { signal }
    );
  },
};
