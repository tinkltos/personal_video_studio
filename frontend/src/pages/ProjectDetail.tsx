import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  CircularProgress,
  Alert,
  Grid,
  Avatar,
} from '@mui/material';
import {
  Edit,
  Delete,
  ArrowBack,
  Person,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character } from '../types';
import { useParams, useNavigate } from 'react-router-dom';
import { useProject } from '../context/ProjectContext';

export default function ProjectDetail() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { setCurrentProject } = useProject();
  const [project, setProject] = useState<Project | null>(null);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    loadData();
  }, [projectId]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch project details
      const projectData = await api.getProject(Number(projectId));
      setProject(projectData);
      setCurrentProject(projectData);

      // Fetch characters for this project
      const charactersData = await api.listCharacters(Number(projectId));
      setCharacters(charactersData);
    } catch (err) {
      setError('Failed to load project details');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  if (!projectId) {
    return (
      <Container maxWidth={false} disableGutters>
        <Alert severity="error">Project ID not specified</Alert>
      </Container>
    );
  }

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

  if (!project) {
    return (
      <Container maxWidth={false} disableGutters>
        <Alert severity="error">Project not found</Alert>
      </Container>
    );
  }

  return (
    <Container maxWidth={false} disableGutters>
      {/* Header with back button */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Button
          variant="outlined"
          startIcon={<ArrowBack />}
          onClick={() => navigate('/projects', { replace: true })}
        >
          Back to Projects
        </Button>
        <Typography variant="h4" gutterBottom>
          {project.name}
        </Typography>
      </Box>

      {/* Project Info */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Project Details
        </Typography>
        <Box display="flex" gap={2} mb={2}>
          <Typography variant="body2" color="text.secondary">
            ID: {project.id}
          </Typography>
        </Box>
        {project.description && (
          <Typography variant="body2" color="text.secondary" mb={2}>
            {project.description}
          </Typography>
        )}
        <Typography variant="body2" color="text.secondary">
          Created: {new Date(project.created_at).toLocaleDateString()}
        </Typography>
      </Paper>

      {/* Characters Section */}
      {project.id !== undefined && characters.length > 0 ? (
        <Paper sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Characters ({characters.length})
          </Typography>
          <Grid container spacing={3}>
            {characters.map((character) => (
              <Grid item xs={12} md={6} lg={4} key={character.id}>
                <Paper
                  sx={{
                    p: 2,
                    border: '1px solid #333',
                    display: 'flex',
                    flexDirection: 'column',
                  }}
                >
                  <Box sx={{ p: 3, display: 'flex', alignItems: 'center', gap: 2 }}>
                    <Avatar sx={{ width: 48, height: 48, bgcolor: '#6200ea' }}>
                      <Person />
                    </Avatar>
                    <Typography variant="body2" gutterBottom>
                      {character.name}
                    </Typography>
                  </Box>
                  <Box display="flex" gap={1} mt={2}>
                    <Button
                      size="small"
                      variant="outlined"
                      startIcon={<Edit />}
                      onClick={() => {
                        // TODO: Navigate to edit character or open edit dialog
                        console.log('Edit character:', character.id);
                      }}
                    >
                      Edit
                    </Button>
                    <Button
                      size="small"
                      variant="outlined"
                      startIcon={<Delete />}
                      color="error"
                      onClick={() => {
                        // TODO: Delete character
                        console.log('Delete character:', character.id);
                      }}
                    >
                      Delete
                    </Button>
                  </Box>
                </Paper>
              </Grid>
            ))}
          </Grid>
        </Paper>
      ) : (
        !project.id || characters.length === 0 ? (
          <Box textAlign="center" py={4}>
            <Typography variant="body2" color="text.secondary">
              No characters yet. Create some to get started.
            </Typography>
          </Box>
        ) : null
      )}
    </Container>
  );
}