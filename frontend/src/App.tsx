/**
 * Main App Component
 * 
 * Wires together:
 - ProjectContextProvider for global project state
 - AppShell for responsive layout with sidebar
 - GlobalHeader for header with project selector and status
 */

import * as React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { CssBaseline } from '@mui/material';
import { AppShell } from './components/layout/AppShell';
import { GlobalHeader } from './components/header/GlobalHeader';
import { ProjectContextProvider } from './context/ProjectContext';
import Dashboard from './pages/Dashboard';
import Projects from './pages/Projects';
import ReferenceVideos from './pages/ReferenceVideos';
import Characters from './pages/Characters';
import Scenes from './pages/Scenes';
import Storyboard from './pages/Storyboard';
import GenerationQueue from './pages/GenerationQueue';
import MediaGallery from './pages/MediaGallery';
import GenerationConfiguration from './pages/GenerationConfiguration';
import ProjectDetail from './pages/ProjectDetail';
import ComfyUIStatus from './pages/ComfyUIStatus';

// Import test components
import './index.css';

function App() {
  return (
    <BrowserRouter>
      {/* Project Context Provider for global project state */}
      <ProjectContextProvider>
        {/* Application Shell with responsive sidebar */}
        <AppShell>
          {/* Global Header with project selector and status indicators */}
          <GlobalHeader
            title="Local AI Video Studio"
            showProjectSelector={true}
            showComfyUIStatus={true}
            showGenerationQueue={true}
          />

          {/* Routes */}
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/projects/:projectId" element={<ProjectDetail />} />
            <Route path="/characters" element={<Characters />} />
            <Route path="/scenes" element={<Scenes />} />
            <Route path="/storyboard" element={<Storyboard />} />
            <Route path="/generation-queue" element={<GenerationQueue />} />
            <Route path="/generation-configuration" element={<GenerationConfiguration />} />
            <Route path="/media-gallery" element={<MediaGallery />} />
            <Route path="/reference-videos" element={<ReferenceVideos />} />
            <Route path="/comfyui-status" element={<ComfyUIStatus />} />
          </Routes>
        </AppShell>
      </ProjectContextProvider>
    </BrowserRouter>
  );
}

export default App;