import { Box, Container } from '@mui/material';
import { Sidebar } from '@/components/navigation/Sidebar';
import { GlobalHeader } from '@/components/header/GlobalHeader';
import { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api } from '@/api/client';
import { COLORS, SPACING, BORDER_RADIUS } from '@/theme';

export const AppShell: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);
  const [projectName, setProjectName] = useState<string>('');
  const [comfyUIStatus, setComfyUIStatus] = useState<any>(null);
  const [queuedJobsCount, setQueuedJobsCount] = useState<number>(0);

  // Load sidebar preference from localStorage
  useEffect(() => {
    const saved = localStorage.getItem('sidebarCollapsed');
    if (saved !== null) {
      setIsCollapsed(JSON.parse(saved));
    }
  }, []);

  // Save sidebar preference to localStorage on change
  useEffect(() => {
    localStorage.setItem('sidebarCollapsed', JSON.stringify(isCollapsed));
  }, [isCollapsed]);

  // Fetch ComfyUI status
  useEffect(() => {
    const loadComfyUIStatus = async () => {
      try {
        const status = await api.getComfyUIStatus();
        setComfyUIStatus(status);
      } catch (err) {
        console.error('Failed to load ComfyUI status:', err);
        setComfyUIStatus({ connected: false, server_info: null, error: 'Failed to load' });
      }
    };
    loadComfyUIStatus();
  }, []);

  // Fetch queued jobs count
  useEffect(() => {
    const loadQueuedJobs = async () => {
      try {
        // Get projects and count queued jobs
        const projects = await api.listProjects();
        let totalQueued = 0;
        for (const project of projects) {
          const jobs = await api.listGenerationJobs(project.id);
          const queued = jobs.filter(j => j.status === 'queued');
          totalQueued += queued.length;
        }
        setQueuedJobsCount(totalQueued);
      } catch (err) {
        console.error('Failed to load queued jobs:', err);
        setQueuedJobsCount(0);
      }
    };
    loadQueuedJobs();
  }, []);

  // Update project name from location when navigating
  useEffect(() => {
    const updateProjectName = () => {
      const path = location.pathname;
      if (path.startsWith('/projects/')) {
        setProjectName('Project');
      } else if (path === '/dashboard' || path === '/') {
        setProjectName('Workspace');
      } else {
        setProjectName('Local AI Video Studio');
      }
    };
    updateProjectName();
  }, [location.pathname]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      {/* Global Header */}
      <GlobalHeader
        projectName={projectName}
        setProjectName={setProjectName}
        comfyUIStatus={comfyUIStatus}
        queuedJobsCount={queuedJobsCount}
        setQueuedJobsCount={setQueuedJobsCount}
      />

      {/* Main content area */}
      <Container maxWidth="lg" sx={{ flex: 1, py: 2, px: 3 }}>
        {/* Sidebar */}
        <Sidebar
          isCollapsed={isCollapsed}
          setIsCollapsed={setIsCollapsed}
          currentPath={location.pathname}
        />

        {/* Main content */}
        <Box sx={{ pl: isCollapsed ? SPACING[8] : 0, pr: isCollapsed ? SPACING[8] : 0 }}>
          {location.pathname === '/dashboard' && <span>Dashboard Content</span>}
          {location.pathname === '/scenes' && <span>Scenes Content</span>}
          {location.pathname === '/generation-queue' && <span>Generation Queue Content</span>}
          {location.pathname === '/comfyui-status' && <span>ComfyUI Status Content</span>}
          {/* Routes will be rendered here */}
        </Box>
      </Container>

      {/* Footer */}
      <footer style={{
        backgroundColor: '#ffffff',
        padding: '1rem 2rem',
        textAlign: 'center',
        borderTop: '1px solid #e0e0e0',
        color: '#757575',
        fontSize: '0.9rem',
        marginTop: 1,
      }}>
        Local AI Video Studio © 2024 | Built with FastAPI + React
      </footer>
    </Box>
  );
};

export default AppShell;
