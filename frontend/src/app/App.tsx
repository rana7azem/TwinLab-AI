import React from 'react';
import { RouterProvider } from 'react-router-dom';
import { TwinLabProvider } from '../hooks/useTwinLab';
import { router } from './router';

export const App: React.FC = () => {
  return (
    <TwinLabProvider>
      <RouterProvider router={router} />
    </TwinLabProvider>
  );
};

export default App;
