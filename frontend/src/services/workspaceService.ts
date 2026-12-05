import type {
  EngineeringMemoryEntry,
  LoopActivityEvent,
  RedTeamCandidateReviewResponse,
  RedTeamSession,
  WorkspaceAlert,
} from '../lib/types';
import { ApiError, apiClient, USE_MOCK_DATA } from './api';
import {
  INITIAL_ALERTS,
  INITIAL_ENGINEERING_MEMORY,
  INITIAL_LOOP_ACTIVITY,
  INITIAL_RED_TEAM_SESSION,
} from './mockData';

export const workspaceService = {
  async getRedTeamSession(experimentId: string, signal?: AbortSignal): Promise<RedTeamSession | null> {
    if (USE_MOCK_DATA) {
      return experimentId === INITIAL_RED_TEAM_SESSION.experimentId
        ? Promise.resolve(INITIAL_RED_TEAM_SESSION)
        : Promise.resolve(null);
    }
    try {
      return await apiClient.get<RedTeamSession>(`/red-team/${encodeURIComponent(experimentId)}`, { signal });
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        return null;
      }
      throw err;
    }
  },

  async reviewRedTeamCandidate(
    sessionId: string,
    candidateId: string,
    decision: 'APPROVED_FOR_QUEUE' | 'DISMISSED',
    signal?: AbortSignal
  ): Promise<RedTeamCandidateReviewResponse | undefined> {
    if (USE_MOCK_DATA) {
      return Promise.resolve({
        candidate: undefined,
      });
    }
    return apiClient.patch<RedTeamCandidateReviewResponse | undefined>(
      `/red-team/sessions/${encodeURIComponent(sessionId)}/candidates/${encodeURIComponent(candidateId)}`,
      { decision },
      { signal }
    );
  },

  async listEngineeringMemory(signal?: AbortSignal): Promise<EngineeringMemoryEntry[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_ENGINEERING_MEMORY);
    return apiClient.get<EngineeringMemoryEntry[]>('/engineering-memory', { signal });
  },

  async listAlerts(signal?: AbortSignal): Promise<WorkspaceAlert[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_ALERTS);
    return apiClient.get<WorkspaceAlert[]>('/workspace/alerts', { signal });
  },

  async listLoopActivity(signal?: AbortSignal): Promise<LoopActivityEvent[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_LOOP_ACTIVITY);
    return apiClient.get<LoopActivityEvent[]>('/workspace/activity', { signal });
  },
};
