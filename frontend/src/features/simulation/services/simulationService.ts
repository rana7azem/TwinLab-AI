import type { DemoRunResult, DemoScenario, SimulationRun } from '../../../lib/types';
import { apiClient, USE_MOCK_DATA } from '../../../services/api';
import { INITIAL_RUNS } from '../../../services/mockData';

export const simulationService = {
  async listRuns(signal?: AbortSignal): Promise<SimulationRun[]> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_RUNS);
    return apiClient.get<SimulationRun[]>('/runs', { signal });
  },

  async getRun(runId: string, signal?: AbortSignal): Promise<SimulationRun | undefined> {
    if (USE_MOCK_DATA) return Promise.resolve(INITIAL_RUNS.find((r) => r.id === runId));
    return apiClient.get<SimulationRun>(`/runs/${encodeURIComponent(runId)}`, { signal });
  },

  async runDemoSimulation(scenario: DemoScenario, signal?: AbortSignal): Promise<DemoRunResult> {
    return apiClient.post<DemoRunResult>('/simulation/demo-run', { scenario }, { signal });
  },
};
