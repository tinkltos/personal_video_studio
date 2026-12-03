import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material';
import CssBaseline from '@mui/material/CssBaseline';
import AppShell from './components/layout/AppShell';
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
import { ErrorBoundary } from './ErrorBoundary';

const theme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: '#6200ea',
      light: '#7c4dff',
      dark: '#3700b3',
    },
    secondary: {
      main: '#00b0ff',
      light: '#40c4ff',
      dark: '#0091ea',
    },
    background: {
      default: '#f5f5f5',
      paper: '#ffffff',
    },
    text: {
      primary: '#212121',
      secondary: '#757575',
    },
  },
  typography: {
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    h4: {
      fontWeight: 600,
    },
    h6: {
      fontWeight: 500,
    },
  },
});

function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <ErrorBoundary>
          <AppShell />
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
            <Route path="/media-gallery" element={<MediaGallery />} />
            <Route path="/comfyui-status" element={<ComfyUIStatus />} />
          </Routes>
        </ErrorBoundary>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
