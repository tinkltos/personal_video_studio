import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Container,
  Grid,
  Paper,
  Typography,
  Button,
  Chip,
  CircularProgress,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  TextField,
} from '@mui/material';
import {
  PlayCircleOutline,
  FolderOpen,
  VideoLibrary,
  History,
  Settings,
  Add,
  CheckCircle,
  Error,
  PendingActions,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Project, GenerationJob } from '../types';

export default function Dashboard() {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<Project[]>([]);
  const [recentJobs, setRecentJobs] = useState<GenerationJob[]>([]);
  const [comfyUIStatus, setComfyUIStatus] = useState<import('../types').ComfyUIStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [createProjectOpen, setCreateProjectOpen] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDescription, setNewProjectDescription] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch projects
      const projectsData = await api.listProjects();
      setProjects(projectsData);

      // Fetch recent jobs from first project
      if (projectsData.length > 0) {
        const jobsData = await api.listGenerationJobs(projectsData[0].id);
        setRecentJobs(jobsData);
      }

      // Fetch ComfyUI status
      const comfyUIStatus = await api.getComfyUIStatus();
      setComfyUIStatus(comfyUIStatus);
    } catch (err) {
      setError('Failed to load dashboard data');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateProject = async () => {
    if (!newProjectName.trim()) return;
    try {
      await api.createProject({
        name: newProjectName.trim(),
        description: newProjectDescription.trim() || undefined,
      });
      setNewProjectName('');
      setNewProjectDescription('');
      setCreateProjectOpen(false);
      await loadData();
    } catch (err) {
      console.error('Failed to create project:', err);
    }
  };

  if (loading) {
    return (
      <Container maxWidth="xl" style={{ padding: '2rem' }}>
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="60vh">
          <CircularProgress size={48} />
        </Box>
      </Container>
    );
  }

  if (error) {
    return (
      <Container maxWidth="xl" style={{ padding: '2rem' }}>
        <Alert severity="error">{error}</Alert>
      </Container>
    );
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'running':
        return 'info';
      case 'failed':
        return 'error';
      case 'cancelled':
        return 'warning';
      default:
        return 'default';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle style={{ color: '#4caf50' }} />;
      case 'running':
        return <CircularProgress size={20} color="info" />;
      case 'failed':
        return <Error style={{ color: '#f44336' }} />;
      case 'cancelled':
        return <PendingActions style={{ color: '#ff9800' }} />;
      default:
        return <PendingActions style={{ color: '#9e9e9e' }} />;
    }
  };

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      {/* Header */}
      <Box mb={4}>
        <Typography variant="h4" gutterBottom>
          Dashboard
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Welcome to Local AI Video Studio
        </Typography>
      </Box>

      {/* GPU Server Status */}
      <Paper sx={{ p: 3, mb: 3, border: '1px solid #e0e0e0', boxShadow: '0 1px 3px rgba(0,0,0,0.05)' }}>
        <Box display="flex" alignItems="center" justifyContent="space-between">
          <Box display="flex" alignItems="center" gap={2}>
            <Settings style={{ fontSize: 32, color: '#6200ea' }} />
            <Box>
              <Typography variant="h6">GPU Server Status</Typography>
              <Box display="flex" alignItems="center" gap={1}>
                {comfyUIStatus?.connected ? (
                  <Chip icon={<CheckCircle />} label="Connected" color="success" size="small" />
                ) : (
                  <Chip icon={<Error />} label="Disconnected" color="error" size="small" />
                )}
                {comfyUIStatus?.server_info && comfyUIStatus.server_info.system_info?.gpu_count !== undefined && (
                  <Typography variant="body2" color="text.secondary">
                    {comfyUIStatus.server_info.system_info.gpu_count} GPU{' '}
                    {comfyUIStatus.server_info.system_info.gpu_count > 1 ? 's' : ''} available
                  </Typography>
                )}
              </Box>
            </Box>
          </Box>
          <Button
            variant="contained"
            startIcon={<Settings />}
            onClick={loadData}
            size="small"
          >
            Refresh
          </Button>
        </Box>
      </Paper>

      <Grid container spacing={3}>
        {/* Quick Actions */}
        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #e0e0e0', boxShadow: '0 1px 3px rgba(0,0,0,0.05)' }}>
            <Typography variant="h6" gutterBottom>
              Quick Actions
            </Typography>
            <Box display="flex" gap={2}>
              <Button
                variant="contained"
                startIcon={<Add />}
                onClick={() => setCreateProjectOpen(true)}
                sx={{ bgcolor: '#6200ea', '&:hover': { bgcolor: '#3700b3' } }}
              >
                New Project
              </Button>
              <Button
                variant="outlined"
                startIcon={<PlayCircleOutline />}
              >
                Start New Generation
              </Button>
            </Box>
          </Paper>
        </Grid>

      {/* Create Project Modal */}
      <Dialog
        open={createProjectOpen}
        onClose={() => {
          setCreateProjectOpen(false);
          setNewProjectName('');
          setNewProjectDescription('');
        }}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Create New Project</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Enter project details
          </DialogContentText>
          <TextField
            autoFocus
            margin="dense"
            label="Name"
            fullWidth
            value={newProjectName}
            onChange={(e) => setNewProjectName(e.target.value)}
            required
          />
          <TextField
            margin="dense"
            label="Description"
            fullWidth
            multiline
            rows={2}
            value={newProjectDescription}
            onChange={(e) => setNewProjectDescription(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setCreateProjectOpen(false);
            setNewProjectName('');
            setNewProjectDescription('');
          }}>
            Cancel
          </Button>
          <Button onClick={handleCreateProject} variant="contained" disabled={!newProjectName.trim()}>
            {newProjectName.trim() ? 'Create' : 'Enter name'}
          </Button>
        </DialogActions>
      </Dialog>

        {/* Recent Projects */}
        <Grid item xs={12} md={6}>
          <Paper sx={{ p: 3, border: '1px solid #e0e0e0', boxShadow: '0 1px 3px rgba(0,0,0,0.05)' }}>
            <Box display="flex" alignItems="center" justifyContent="space-between" mb={2}>
              <Typography variant="h6">
                <FolderOpen style={{ verticalAlign: 'middle', marginRight: 8 }} />
                Recent Projects
              </Typography>
              <Button size="small" variant="outlined">
                View All
              </Button>
            </Box>
            {projects.length > 0 ? (
              <Box display="flex" flexDirection="column" gap={2}>
                {projects.slice(0, 5).map((project) => (
                  <Box
                    key={project.id}
                    sx={{
                      p: 2,
                      border: '1px solid #e0e0e0',
                      borderRadius: '4px',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      bgcolor: '#fafafa',
                      '&:hover': {
                        bgcolor: '#f5f5f5',
                      },
                    }}
                  >
                    <Box>
                      <Typography variant="body1" gutterBottom>
                        {project.name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {new Date(project.created_at).toLocaleDateString()}
                      </Typography>
                    </Box>
                    <Button 
                      size="small" 
                      variant="contained"
                      onClick={() => navigate(`/projects/${project.id}`)}
                      sx={{ bgcolor: '#6200ea', '&:hover': { bgcolor: '#3700b3' } }}
                    >
                      Open
                    </Button>
                  </Box>
                ))}
              </Box>
            ) : (
              <Box textAlign="center" py={4}>
                <Typography variant="body2" color="text.secondary">
                  No projects yet
                </Typography>
              </Box>
            )}
          </Paper>
        </Grid>

        {/* Current Generation Jobs */}
        <Grid item xs={12} md={6}>
          <Paper sx={{ p: 3, border: '1px solid #e0e0e0', boxShadow: '0 1px 3px rgba(0,0,0,0.05)' }}>
            <Box display="flex" alignItems="center" justifyContent="space-between" mb={2}>
              <Typography variant="h6">
                <History style={{ verticalAlign: 'middle', marginRight: 8 }} />
                Current Jobs
              </Typography>
              <Button size="small" variant="outlined">
                View Queue
              </Button>
            </Box>
            {recentJobs.length > 0 ? (
              <Box display="flex" flexDirection="column" gap={2}>
                {recentJobs.slice(0, 5).map((job) => (
                  <Box
                    key={job.id}
                    sx={{
                      p: 2,
                      border: '1px solid #e0e0e0',
                      borderRadius: '4px',
                      bgcolor: '#fafafa',
                    }}
                  >
                    <Box display="flex" alignItems="center" gap={2}>
                      {getStatusIcon(job.status)}
                      <Box flex={1}>
                        <Typography variant="body2" gutterBottom>
                          {job.prompt || 'No prompt'}
                        </Typography>
                        <Box display="flex" alignItems="center" gap={1}>
                          <Chip
                            size="small"
                            label={job.status}
                            color={getStatusColor(job.status)}
                          />
                          <Typography variant="caption" color="text.secondary">
                            {job.progress}%
                          </Typography>
                        </Box>
                      </Box>
                    </Box>
                  </Box>
                ))}
              </Box>
            ) : (
              <Box textAlign="center" py={4}>
                <Typography variant="body2" color="text.secondary">
                  No active jobs
                </Typography>
              </Box>
            )}
          </Paper>
        </Grid>

        {/* Recent Media */}
        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #e0e0e0', boxShadow: '0 1px 3px rgba(0,0,0,0.05)' }}>
            <Box display="flex" alignItems="center" justifyContent="space-between" mb={2}>
              <Typography variant="h6">
                <VideoLibrary style={{ verticalAlign: 'middle', marginRight: 8 }} />
                Recent Media
              </Typography>
              <Button size="small" variant="outlined">
                View Gallery
              </Button>
            </Box>
            <Box textAlign="center" py={4}>
              <Typography variant="body2" color="text.secondary">
                Generate content to see recent media
              </Typography>
            </Box>
          </Paper>
        </Grid>
      </Grid>
    </Container>
  );
}
