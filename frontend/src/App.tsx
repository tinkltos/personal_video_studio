import { BrowserRouter, Routes, Route, Link, Navigate } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material';
import CssBaseline from '@mui/material/CssBaseline';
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
import { useState } from 'react';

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
  const [currentPath, setCurrentPath] = useState('/dashboard');

  const handleNavigation = (path: string) => {
    setCurrentPath(path);
    window.scrollTo(0, 0);
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <ErrorBoundary>
          <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
            {/* Header */}
            <header style={{
              backgroundColor: '#ffffff',
              padding: '1rem 2rem',
              position: 'sticky',
              top: 0,
              zIndex: 100,
              borderBottom: '1px solid #e0e0e0',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              boxShadow: '0 2px 4px rgba(0,0,0,0.05)',
            }}>
              <Link
                to="/dashboard"
                onClick={() => handleNavigation('/dashboard')}
                style={{
                  textDecoration: 'none',
                  color: '#212121',
                  fontSize: '1.5rem',
                  fontWeight: 'bold',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                }}
              >
                <span style={{ color: '#6200ea' }}>🎬</span>
                Local AI Video Studio
              </Link>
              <nav style={{ display: 'flex', gap: '1rem' }}>
                <Link
                  to="/dashboard"
                  onClick={() => handleNavigation('/dashboard')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/dashboard' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/dashboard' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Dashboard
                </Link>
                <Link
                  to="/projects"
                  onClick={() => handleNavigation('/projects')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/projects' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/projects' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Projects
                </Link>
                <Link
                  to="/reference-videos"
                  onClick={() => handleNavigation('/reference-videos')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/reference-videos' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/reference-videos' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Reference Videos
                </Link>
                <Link
                  to="/characters"
                  onClick={() => handleNavigation('/characters')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/characters' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/characters' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Characters
                </Link>
                <Link
                  to="/scenes"
                  onClick={() => handleNavigation('/scenes')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/scenes' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/scenes' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Scenes
                </Link>
                <Link
                  to="/storyboard"
                  onClick={() => handleNavigation('/storyboard')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/storyboard' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/storyboard' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Storyboard
                </Link>
                <Link
                  to="/generation-queue"
                  onClick={() => handleNavigation('/generation-queue')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/generation-queue' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/generation-queue' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Generation Queue
                </Link>
                <Link
                  to="/media-gallery"
                  onClick={() => handleNavigation('/media-gallery')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/media-gallery' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/media-gallery' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  Media Gallery
                </Link>
                <Link
                  to="/comfyui-status"
                  onClick={() => handleNavigation('/comfyui-status')}
                  style={{
                    textDecoration: 'none',
                    color: currentPath === '/comfyui-status' ? '#6200ea' : '#757575',
                    padding: '0.5rem 1rem',
                    borderRadius: '4px',
                    fontWeight: currentPath === '/comfyui-status' ? 600 : 400,
                    transition: 'all 0.2s',
                  }}
                >
                  ComfyUI Status
                </Link>
              </nav>
            </header>

            {/* Main content */}
            <main style={{ flex: 1, padding: '2rem' }}>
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
            </main>

            {/* Footer */}
            <footer style={{
              backgroundColor: '#ffffff',
              padding: '1rem 2rem',
              textAlign: 'center',
              borderTop: '1px solid #e0e0e0',
              color: '#757575',
              fontSize: '0.9rem',
            }}>
              Local AI Video Studio © 2024 | Built with FastAPI + React
            </footer>
          </div>
        </ErrorBoundary>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
