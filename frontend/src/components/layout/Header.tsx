import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { isLiveRegistry, isLiveWorkspace } from '../../services/api';
import { Bot, Menu, Plus } from 'lucide-react';
import { useTwinLab } from '../../hooks/useTwinLab';
import { Button } from '../ui/Primitives';

interface HeaderProps {
  currentTitle: string;
  onOpenMobileMenu: () => void;
}

export const Header: React.FC<HeaderProps> = ({ currentTitle, onOpenMobileMenu }) => {
  const navigate = useNavigate();
  const { pathname, search } = useLocation();
  const live = isLiveWorkspace({ pathname, search });
  const { activeExperiment, agentDrawerOpen, toggleAgentDrawer, setStudioFocusMode } = useTwinLab();

  return (
    <header className="sticky top-0 z-30 h-14 px-4 sm:px-6 bg-[#070A10]/90 backdrop-blur border-b border-slate-800/90 flex items-center justify-between gap-6">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="lg:hidden p-2 -ml-2 text-slate-300 hover:text-white rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="flex items-center gap-2 text-sm min-w-0">
          <span className="hidden sm:inline text-slate-400 whitespace-nowrap">TwinLab Studio</span>
          <span className="hidden sm:inline text-slate-600" aria-hidden="true">
            /
          </span>
          <h1 className="font-semibold text-slate-100 truncate">{currentTitle}</h1>
        </div>
      </div>

      {!live && <div className="hidden md:flex items-center gap-5 text-xs text-slate-400 shrink-0">
        <span className="whitespace-nowrap">
          Context: <strong className="text-slate-200 font-mono">{activeExperiment?.code ?? '—'}</strong>
        </span>
        <span aria-hidden="true" className="text-slate-700">
          ·
        </span>
        <span className="whitespace-nowrap">CARLA / VSI: Disconnected</span>
      </div>}

      <div className="flex items-center gap-2.5 shrink-0">
        {!pathname.startsWith('/assistant') && <Button
          variant={agentDrawerOpen ? 'primary' : 'secondary'}
          size="sm"
          onClick={live ? () => navigate('/assistant') : toggleAgentDrawer}
          aria-expanded={live ? undefined : agentDrawerOpen}
          aria-label={live ? 'Open Engineering AI Assistant' : 'Toggle Engineering AI demo panel'}
        >
          <Bot className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Engineering AI</span>
        </Button>}
        <Button
          variant="primary"
          size="sm"
          onClick={() => {
            if (live || isLiveRegistry(new URLSearchParams(search))) {
              navigate('/experiments?mode=live&draft=new');
              return;
            }
            setStudioFocusMode(true);
            navigate('/experiments?mode=demo');
          }}
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Experiment Studio</span>
        </Button>
      </div>
    </header>
  );
};
