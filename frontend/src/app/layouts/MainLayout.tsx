import React, { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { isLiveWorkspace } from '../../services/api';
import { EngineeringAgentDrawer } from '../../components/layout/EngineeringAgentDrawer';
import { Header } from '../../components/layout/Header';
import { Sidebar } from '../../components/layout/Sidebar';
import { ErrorBoundary } from '../../components/ui/ErrorBoundary';
import { Button, SurfacePanel } from '../../components/ui/Primitives';

const PATH_TITLES: Record<string, string> = {
  '/': 'Engineering Command Center',
  '/experiments': 'Experiments Registry & Studio',
  '/scenarios': 'Scenario Library',
  '/simulation': 'Simulation Workspace',
  '/analytics': 'Analytics & Run Comparison',
  '/failure-analysis': 'Evaluation & Failure Analysis',
  '/safety-boundaries': 'Safety Boundaries & Red-Team',
  '/engineering-memory': 'Engineering Memory & History',
  '/assistant': 'Engineering AI Assistant',
};

export const MainLayout: React.FC = () => {
  const location = useLocation();
  const {
    feedback,
    dismissFeedback,
    agentDrawerOpen,
    setAgentDrawerOpen,
    isLoading,
    loadError,
    reloadWorkspace,
  } = useTwinLab();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const currentTitle = PATH_TITLES[location.pathname] ?? 'TwinLab Studio';
  const live = isLiveWorkspace(location);

  useEffect(() => {
    if (live && agentDrawerOpen) setAgentDrawerOpen(false);
  }, [live, agentDrawerOpen, setAgentDrawerOpen]);

  useEffect(() => {
    if (!mobileMenuOpen && !agentDrawerOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (mobileMenuOpen) setMobileMenuOpen(false);
        if (agentDrawerOpen) setAgentDrawerOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileMenuOpen, agentDrawerOpen, setAgentDrawerOpen]);

  return (
    <div className="min-h-screen flex bg-engineering-grid text-slate-100">
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        <Sidebar />
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative w-72 max-w-[85vw] h-full z-10">
            <Sidebar onCloseMobile={() => setMobileMenuOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <Header currentTitle={currentTitle} onOpenMobileMenu={() => setMobileMenuOpen(true)} />

        {!live && feedback && (
          <div className="px-4 sm:px-6 pt-4">
            <div
              role="status"
              className={`flex items-start justify-between gap-3 px-4 py-3 rounded-md border text-sm ${
                feedback.tone === 'success'
                  ? 'bg-emerald-950/40 border-emerald-800/70 text-emerald-100'
                  : feedback.tone === 'error'
                    ? 'bg-rose-950/40 border-rose-800/70 text-rose-100'
                    : feedback.tone === 'warning'
                      ? 'bg-amber-950/40 border-amber-800/70 text-amber-100'
                      : 'bg-[#101A2B] border-cyan-800/70 text-slate-100'
              }`}
            >
              <div className="flex items-start gap-2.5">
                {feedback.tone === 'success' && <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />}
                {feedback.tone === 'error' && <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />}
                {feedback.tone === 'warning' && <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />}
                {feedback.tone === 'info' && <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />}
                <div>
                  <div className="font-medium">{feedback.title}</div>
                  {feedback.detail && <div className="text-xs opacity-85 mt-0.5">{feedback.detail}</div>}
                </div>
              </div>
              <button
                type="button"
                onClick={dismissFeedback}
                className="p-1 text-slate-400 hover:text-white rounded cursor-pointer"
                aria-label="Dismiss notification"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        <div className="flex-1 flex min-w-0">
          <main className="flex-1 min-w-0 px-4 sm:px-6 py-6 max-w-[1440px] w-full mx-auto">
            {!live && isLoading ? (
              <SurfacePanel className="p-8 bg-[#0B101A] text-center text-sm text-slate-400">
                Loading TwinLab engineering workspace...
              </SurfacePanel>
            ) : !live && loadError ? (
              <SurfacePanel className="p-8 bg-[#0B101A] border-rose-800/60 text-center space-y-3">
                <p className="text-sm font-medium text-rose-300">Failed to load TwinLab workspace</p>
                <p className="text-xs text-slate-400">{loadError}</p>
                <Button variant="secondary" size="sm" onClick={() => void reloadWorkspace()}>
                  Retry Connection
                </Button>
              </SurfacePanel>
            ) : (
              <ErrorBoundary>
                <Outlet />
              </ErrorBoundary>
            )}
          </main>

          {!live && agentDrawerOpen && (
            <>
              <div className="hidden xl:block w-[390px] shrink-0 sticky top-14 h-[calc(100vh-3.5rem)]">
                <EngineeringAgentDrawer currentViewTitle={currentTitle} />
              </div>

              <div
                className="fixed inset-0 z-50 xl:hidden flex justify-end"
                role="dialog"
                aria-modal="true"
                aria-label="Engineering AI Agent Drawer"
              >
                <div
                  className="fixed inset-0 bg-black/65"
                  onClick={() => setAgentDrawerOpen(false)}
                  aria-hidden="true"
                />
                <div className="relative w-full max-w-md h-full z-10">
                  <EngineeringAgentDrawer currentViewTitle={currentTitle} />
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
