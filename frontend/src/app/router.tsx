import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AnalyticsPage } from '../features/analytics/AnalyticsPage';
import { DashboardPage } from '../features/dashboard/DashboardPage';
import { EngineeringMemoryPage } from '../features/engineering-memory/EngineeringMemoryPage';
import { ExperimentsPage } from '../features/experiments/ExperimentsPage';
import { FailureAnalysisPage } from '../features/failure-analysis/FailureAnalysisPage';
import { SafetyBoundariesPage } from '../features/safety-boundaries/SafetyBoundariesPage';
import { ScenariosPage } from '../features/scenarios/ScenariosPage';
import { SimulationPage } from '../features/simulation/SimulationPage';
import { MainLayout } from './layouts/MainLayout';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <MainLayout />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'experiments', element: <ExperimentsPage /> },
      { path: 'scenarios', element: <ScenariosPage /> },
      { path: 'simulation', element: <SimulationPage /> },
      { path: 'analytics', element: <AnalyticsPage /> },
      { path: 'failure-analysis', element: <FailureAnalysisPage /> },
      { path: 'safety-boundaries', element: <SafetyBoundariesPage /> },
      { path: 'engineering-memory', element: <EngineeringMemoryPage /> },
      {
        path: 'assistant',
        lazy: async () => ({ Component: (await import('../features/assistant/AssistantPage')).AssistantPage }),
      },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]);
