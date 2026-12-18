import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import type { AgentMessage } from '../lib/types';
import { useTwinLab } from './useTwinLab';

export function useTwinLabNavigation() {
  const navigate = useNavigate();
  const {
    runs,
    setActiveExperimentId,
    selectRun,
    setStudioFocusMode,
    createDraftExperiment,
  } = useTwinLab();

  const openExperimentInStudio = useCallback(
    (experimentId: string) => {
      setActiveExperimentId(experimentId);
      setStudioFocusMode(true);
      navigate('/experiments?mode=demo');
    },
    [navigate, setActiveExperimentId, setStudioFocusMode]
  );

  const openExperimentInSimulation = useCallback(
    (experimentId: string) => {
      setActiveExperimentId(experimentId);
      const matchingRun = runs.find((r) => r.experimentId === experimentId);
      if (matchingRun) selectRun(matchingRun.id);
      navigate('/simulation');
    },
    [navigate, runs, selectRun, setActiveExperimentId]
  );

  const openRunInFailureAnalysis = useCallback(
    (runId: string) => {
      selectRun(runId);
      navigate('/failure-analysis');
    },
    [navigate, selectRun]
  );

  const submitDraftToStudio = useCallback(
    async (draft: NonNullable<AgentMessage['proposedExperimentDraft']>) => {
      const created = await createDraftExperiment({
        title: draft.title,
        objective: draft.objective,
        scenarioId: draft.scenarioId,
        speedMin: draft.speedMin,
        speedMax: draft.speedMax,
        frictionMin: draft.frictionMin,
        frictionMax: draft.frictionMax,
        targetRuns: draft.targetRuns,
        aiGenerated: true,
      });
      if (!created) return;
      setActiveExperimentId(created.id);
      setStudioFocusMode(true);
      navigate('/experiments?mode=demo');
    },
    [createDraftExperiment, navigate, setActiveExperimentId, setStudioFocusMode]
  );

  return {
    openExperimentInStudio,
    openExperimentInSimulation,
    openRunInFailureAnalysis,
    submitDraftToStudio,
  };
}
