import { useEffect, useState } from 'react';
import { Box } from '@mui/material';
import { Container } from '@mui/material';
import { Grid } from '@mui/material';
import { Paper } from '@mui/material';
import { Typography } from '@mui/material';
import { Button } from '@mui/material';
import { TextField } from '@mui/material';
import { Select } from '@mui/material';
import { MenuItem } from '@mui/material';
import { CircularProgress } from '@mui/material';
import { Alert } from '@mui/material';
import { api } from '../api/client';
import { Project } from '../types';

export default function GenerationConfiguration() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProject, setSelectedProject] = useState<Project | null>(null);
  const [selectedWorkflow, setSelectedWorkflow] = useState<string | null>(null);
  const [prompt, setPrompt] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    try {
      setLoadingProjects(true);
      setError(null);
      const projectsData = await api.listProjects();
      setProjects(projectsData);
    } catch (err) {
      setError('Failed to load projects');
      console.error(err);
    } finally {
      setLoadingProjects(false);
    }
  };

  const handleCreateJob = async () => {
    if (!selectedProject || !prompt.trim()) return;

    setErrorMessage(null);
    setSubmitting(true);

    try {
      await api.createGenerationJob({
        projectId: selectedProject.id,
        workflowId: selectedWorkflow || '',
        prompt: prompt.trim(),
      });
      setSuccess(true);
      setPrompt('');
      setSelectedProject(null);
      setSelectedWorkflow(null);
    } catch (err) {
      setErrorMessage('Failed to create generation job. Please try again.');
      console.error('Failed to create generation job:', err);
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingProjects) {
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

  if (success) {
    return (
      <Container maxWidth="xl" style={{ padding: '2rem' }}>
        <Alert severity="success">
          Generation job created successfully!
        </Alert>
        <Button
          variant="contained"
          onClick={() => {
            setSuccess(false);
            setSelectedProject(null);
            setSelectedWorkflow(null);
            setPrompt('');
          }}
        >
          Create Another
        </Button>
        <Button
          variant="outlined"
          onClick={() => window.history.back()}
        >
          Go Back
        </Button>
      </Container>
    );
  }

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Typography variant="h4" gutterBottom>
          Generation Configuration
        </Typography>
      </Box>
      {/* Project Selection */}
      <Paper sx={{ p: 3, mb: 3, border: '1px solid #333' }}>
        <Typography variant="h6" gutterBottom>
          Select Project
        </Typography>
        <Grid container spacing={2}>
          {projects.length > 0 ? (
            projects.map((project) => (
              <Grid item xs={12} md={4} key={project.id}>
                <Box
                  sx={{
                    p: 2,
                    border: '1px solid #555',
                    borderRadius: '4px',
                    cursor: 'pointer',
                    backgroundColor: selectedProject?.id === project.id ? '#3700ea20' : 'transparent',
                  }}
                  onClick={() => setSelectedProject(project)}
                >
                  <Typography variant="body1">{project.name}</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {project.description || 'No description'}
                  </Typography>
                </Box>
              </Grid>
            ))
          ) : (
            <Grid item xs={12}>
              <Typography variant="body2" color="text-secondary">
                No projects found. Create a project first.
              </Typography>
            </Grid>
          )}
        </Grid>
      </Paper>

      {/* Generation Form */}
      {selectedProject && (
        <Paper sx={{ p: 3, mb: 3, border: '1px solid #333' }}>
          <Typography variant="h6" gutterBottom>
            Create Generation Job
          </Typography>

          {errorMessage && (
            <Alert severity="error">{errorMessage}</Alert>
          )}

          <TextField
            autoFocus
            margin="dense"
            label="Prompt"
            fullWidth
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            multiline
            rows={3}
            placeholder="Enter generation prompt..."
            required
          />

          <Select
            label="Workflow"
            fullWidth
            value={selectedWorkflow || ''}
            onChange={(e) => setSelectedWorkflow(e.target.value)}
            disabled={!selectedWorkflow && !projects.length}
          >
            <MenuItem value="">
              <em>Select workflow</em>
            </MenuItem>
            {selectedProject && (
              <MenuItem value={selectedProject.id.toString()}>Default workflow for {selectedProject.name}</MenuItem>
            )}
            {/* TODO: Fetch available workflows per project */}
          </Select>

          <Button
            variant="contained"
            disabled={submitting || !prompt.trim()}
            startIcon={submitting ? <CircularProgress size={20} /> : null}
            onClick={handleCreateJob}
          >
            {submitting ? 'Creating...' : 'Create Generation'}
          </Button>
        </Paper>
      )}

      {/* Help text when no project selected */}
      {!selectedProject && (
        <Box sx={{ my: 4, textAlign: 'center' }}>
          <Typography variant="body2" color="text.secondary">
            Select a project from the list above to configure generation
          </Typography>
        </Box>
      )}
    </Container>
  );
}