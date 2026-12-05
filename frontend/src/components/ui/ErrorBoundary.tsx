import React from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';
import { Button, SurfacePanel } from './Primitives';

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error.message || 'Unexpected rendering failure' };
  }

  private handleReset = () => {
    this.setState({ hasError: false, message: '' });
  };

  render() {
    if (this.state.hasError) {
      return (
        <SurfacePanel className="p-8 my-6 bg-[#0B101A] border-rose-800/60 max-w-xl mx-auto text-center space-y-4">
          <div className="inline-flex items-center justify-center w-10 h-10 rounded-full bg-rose-950/60 border border-rose-800/70 text-rose-400">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-100">Workspace View Interrupted</h2>
            <p className="text-xs text-slate-400 mt-1 leading-relaxed">{this.state.message}</p>
          </div>
          <Button variant="secondary" size="sm" onClick={this.handleReset}>
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reload View</span>
          </Button>
        </SurfacePanel>
      );
    }
    return this.props.children;
  }
}
