import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material';
import CssBaseline from '@mui/material/CssBaseline';
import { ProjectContextProvider } from './context/ProjectContext';
import { AppShell } from './components/layout/AppShell';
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
import MotionTransfer from './pages/MotionTransfer';
import { ErrorBoundary } from './ErrorBoundary';
import { getThemeOptions } from './theme';

const theme = createTheme(getThemeOptions());

function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <ProjectContextProvider>
        <BrowserRouter>
          <ErrorBoundary>
            <AppShell>
              <Routes>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/projects" element={<Projects />} />
                <Route path="/projects/:projectId" element={<ProjectDetail />} />
                <Route path="/characters" element={<Characters />} />
                <Route path="/scenes" element={<Scenes />} />
                <Route path="/reference-videos" element={<ReferenceVideos />} />
                <Route path="/storyboard" element={<Storyboard />} />
                <Route path="/generation-queue" element={<GenerationQueue />} />
                <Route path="/generation-configuration" element={<GenerationConfiguration />} />
                <Route path="/motion-transfer" element={<MotionTransfer />} />
                <Route path="/media-gallery" element={<MediaGallery />} />
                <Route path="/comfyui-status" element={<ComfyUIStatus />} />
              </Routes>
            </AppShell>
          </ErrorBoundary>
        </BrowserRouter>
      </ProjectContextProvider>
    </ThemeProvider>
  );
}

export default App;
