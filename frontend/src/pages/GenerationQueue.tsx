import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  Chip,
  CircularProgress,
  Alert,
  Grid,
  Card,
  CardContent,
  CardActions,
  LinearProgress,
} from '@mui/material';
import {
  PlayCircleOutline,
  Cancel,
  CheckCircle,
  Error as ErrorIcon,
  PendingActions,
  Refresh,
  Visibility,
  Delete,
} from '@mui/icons-material';
import { api } from '../api/client';
import { GenerationJob } from '../types';
import { useNavigate } from 'react-router-dom';
import { useProject } from '../context/ProjectContext';

export default function GenerationQueue() {
  const navigate = useNavigate();
  const { currentProject } = useProject();
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
    // Poll for updates
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentProject?.id]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      // The backend exposes generation jobs per project; there is no global
      // /api/jobs route. Prefer the project the user selected, and fall back
      // to every project so the queue is never silently empty.
      const projectIds: number[] = [];
      if (currentProject) {
        projectIds.push(currentProject.id);
      } else {
        const projects = await api.listProjects();
        projectIds.push(...projects.map((p) => p.id));
      }

      if (projectIds.length === 0) {
        setJobs([]);
        return;
      }

      const perProject = await Promise.all(
        projectIds.map((id) => api.listGenerationJobs(id).catch(() => []))
      );
      // Newest first; a job id is monotonic across projects.
      const merged = perProject
        .flat()
        .sort((a, b) => (b.id ?? 0) - (a.id ?? 0));
      setJobs(merged);
    } catch (err) {
      setError('Failed to load generation queue');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCancelJob = async (jobId: number) => {
    try {
      await api.cancelGenerationJob(jobId);
      loadData();
    } catch (err) {
      console.error('Failed to cancel job:', err);
    }
  };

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
        return <CheckCircle sx={{ color: '#4caf50' }} />;
      case 'running':
        return <CircularProgress size={20} color="info" />;
      case 'failed':
        return <ErrorIcon sx={{ color: '#f44336' }} />;
      case 'cancelled':
        return <PendingActions sx={{ color: '#ff9800' }} />;
      default:
        return <PendingActions sx={{ color: '#9e9e9e' }} />;
    }
  };

  const getQueueStatus = () => {
    const runningJobs = jobs.filter(j => j.status === 'running');
    const queuedJobs = jobs.filter(j => j.status === 'queued');
    return {
      running: runningJobs.length,
      queued: queuedJobs.length,
      completed: jobs.filter(j => j.status === 'completed').length,
      failed: jobs.filter(j => j.status === 'failed').length,
      cancelled: jobs.filter(j => j.status === 'cancelled').length,
    };
  };

  if (loading) {
    return (
      <Container maxWidth={false} disableGutters>
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="60vh">
          <CircularProgress size={48} />
        </Box>
      </Container>
    );
  }

  if (error) {
    return (
      <Container maxWidth={false} disableGutters>
        <Alert severity="error">{error}</Alert>
      </Container>
    );
  }

  const queueStatus = getQueueStatus();
  const totalJobs = jobs.length;

  return (
    <Container maxWidth={false} disableGutters>
      {/* Header */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h4" gutterBottom>
            Generation Queue
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Monitor and manage generation jobs
          </Typography>
        </Box>
        <Box display="flex" gap={1}>
          <Button
            variant="contained"
            startIcon={<PlayCircleOutline />}
            onClick={() => navigate('/generation-configuration')}
          >
            New Generation
          </Button>
          <Button
            variant="outlined"
            startIcon={<Refresh />}
            onClick={loadData}
          >
            Refresh
          </Button>
        </Box>
      </Box>

      {/* Queue Summary */}
      <Paper sx={{ p: 3, mb: 3, border: '1px solid #333' }}>
        <Typography variant="h6" gutterBottom>
          Queue Status
        </Typography>
        <Grid container spacing={2}>
          <Grid item xs={6} md={3}>
            <Box textAlign="center">
              <Typography variant="h4" color="#4caf50">
                {queueStatus.completed}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Completed
              </Typography>
            </Box>
          </Grid>
          <Grid item xs={6} md={3}>
            <Box textAlign="center">
              <Typography variant="h4" color="#2196f3">
                {queueStatus.running}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Running
              </Typography>
            </Box>
          </Grid>
          <Grid item xs={6} md={3}>
            <Box textAlign="center">
              <Typography variant="h4" color="#ff9800">
                {queueStatus.queued}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Queued
              </Typography>
            </Box>
          </Grid>
          <Grid item xs={6} md={3}>
            <Box textAlign="center">
              <Typography variant="h4" color="#f44336">
                {queueStatus.failed + queueStatus.cancelled}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Failed/Cancelled
              </Typography>
            </Box>
          </Grid>
        </Grid>
      </Paper>

      {/* Jobs List */}
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <Typography variant="h6" gutterBottom>
            Jobs ({totalJobs})
          </Typography>

          {jobs.length > 0 ? (
            <Box display="flex" flexDirection="column" gap={2}>
              {jobs.map((job) => (
                <Card
                  key={job.id}
                  sx={{ border: '1px solid #333', display: 'flex', flexDirection: 'column' }}
                >
                  <CardContent>
                    <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
                      <Box flex={1}>
                        <Box display="flex" alignItems="center" gap={2} mb={1}>
                          {getStatusIcon(job.status)}
                          <Typography variant="subtitle1">
                            Job #{job.id}
                          </Typography>
                        </Box>

                        {job.prompt && (
                          <Typography variant="body2" color="text.secondary" mb={2}>
                            {job.prompt}
                          </Typography>
                        )}

                        {job.workflow_id && (
                          <Box display="flex" alignItems="center" gap={1} mb={2}>
                            <Chip size="small" label={job.workflow_id} />
                          </Box>
                        )}

                        {job.progress > 0 && job.progress < 100 && (
                          <Box mb={2}>
                            <Box display="flex" justifyContent="space-between" mb={1}>
                              <Typography variant="caption" color="text.secondary">
                                Progress
                              </Typography>
                              <Typography variant="caption" color="text.secondary">
                                {job.progress}%
                              </Typography>
                            </Box>
                            <LinearProgress
                              variant="determinate"
                              value={job.progress}
                              sx={{
                                height: 8,
                                borderRadius: 4,
                                bgcolor: '#333',
                              }}
                            />
                          </Box>
                        )}

                        {job.error_message && (
                          <Alert severity="error" sx={{ mt: 2 }}>
                            {job.error_message}
                          </Alert>
                        )}

                        {job.created_at && (
                          <Typography variant="caption" color="text.secondary">
                            Created: {new Date(job.created_at).toLocaleString()}
                          </Typography>
                        )}
                      </Box>

                      <Box>
                        <Chip
                          size="small"
                          label={job.status}
                          color={getStatusColor(job.status)}
                          sx={{ mb: 1 }}
                        />
                        {job.scene_id && (
                          <Typography variant="caption" color="text.secondary" display="block">
                            Scene #{job.scene_id}
                          </Typography>
                        )}
                      </Box>
                    </Box>
                  </CardContent>

                  <CardActions sx={{ p: 2, borderTop: '1px solid #333' }}>
                    <Button
                      size="small"
                      startIcon={<Visibility />}
                      onClick={() => console.error('View job details:', job.id)}
                    >
                      Details
                    </Button>
                    {job.status === 'running' && (
                      <Button
                        size="small"
                        color="error"
                        startIcon={<Cancel />}
                        onClick={() => handleCancelJob(job.id)}
                      >
                        Cancel
                      </Button>
                    )}
                    <Button
                      size="small"
                      color="error"
                      startIcon={<Delete />}
                      onClick={() => console.error('Delete job:', job.id)}
                    >
                      Delete
                    </Button>
                  </CardActions>
                </Card>
              ))}
            </Box>
          ) : (
            <Paper sx={{ p: 6, border: '1px solid #333', textAlign: 'center' }}>
              <Typography variant="body2" color="text-secondary">
                No generation jobs yet. Start a new generation to see jobs here.
              </Typography>
            </Paper>
          )}
        </Grid>
      </Grid>
    </Container>
  );
}
