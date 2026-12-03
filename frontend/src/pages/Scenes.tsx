import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  CircularProgress,
  Grid,
  Card,
  CardContent,
  CardActions,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  MenuItem,
  Chip,
} from '@mui/material';
import {
  Add as AddIcon,
  Refresh as RefreshIcon,
  Edit as EditIcon,
  Delete as DeleteIcon,
  Videocam as VideocamIcon,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Scene, Character, Project } from '../types';

export default function Scenes() {
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingScene, setEditingScene] = useState<Scene | null>(null);
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    action: '',
    camera_direction: '',
    duration: 10,
    characters: [] as number[],
  });

  useEffect(() => {
    console.log('✅ useEffect triggered!');
    loadProjects();
  }, []);

  // Debug: log projects whenever they change
  useEffect(() => {
    console.log('Projects state changed:', projects.length);
  }, [projects]);

  const loadProjects = async () => {
    try {
      console.log('📡 Loading projects from API...');
      console.log('📡 Current projects state:', projects);
      const response = await fetch('http://localhost:8000/api/projects');
      if (!response.ok) {
        throw new Error('Failed to load projects');
      }
      const data = await response.json();
      console.log('Projects loaded:', data.length, data);
      setProjects(data);
      setProjectsLoaded(true);
    } catch (err) {
      console.error('Failed to load projects:', err);
      setProjects([]);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedProject]);

  // Force Select to update when projects are loaded
  useEffect(() => {
    if (projectsLoaded && projects.length > 0) {
      console.log('Projects loaded, Select should update');
    }
  }, [projectsLoaded, projects.length]);

  const loadData = async () => {
    try {
      setLoading(true);

      // Convert string to number for API calls (use undefined instead of null)
      const projectId = selectedProject ? Number(selectedProject) : undefined;

      // Fetch all scenes for selected project
      const scenesData = await api.listScenes(projectId);
      setScenes(scenesData);

      // Fetch characters if project selected
      if (projectId) {
        const charsData = await api.listCharacters(projectId);
        setCharacters(charsData);
      }
    } catch (err) {
      console.error('Load error:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenCreate = () => {
    setEditingScene(null);
    setFormData({
      name: '',
      description: '',
      action: '',
      camera_direction: '',
      duration: 10,
      characters: [],
    });
    setDialogOpen(true);
  };

  const handleOpenEdit = (scene: Scene) => {
    setEditingScene(scene);
    setFormData({
      name: scene.name || '',
      description: scene.description || '',
      action: scene.action || '',
      camera_direction: scene.camera_direction || '',
      duration: scene.duration || 10,
      characters: scene.characters || [],
    });
    setDialogOpen(true);
  };

  const handleCloseDialog = () => {
    setDialogOpen(false);
    setEditingScene(null);
  };

  const handleSave = async () => {
    try {
      if (editingScene) {
        // Update existing scene
        await api.updateScene(editingScene.id, {
          projectId: editingScene.project_id,
          description: formData.description,
          action: formData.action,
          cameraDirection: formData.camera_direction,
          duration: formData.duration,
          characters: formData.characters,
        });
      } else {
        // Create new scene
        const projectId = selectedProject ? Number(selectedProject) : undefined;
        if (!projectId) {
          console.error('Please select a project');
          return;
        }
        await api.createScene({
          projectId,
          description: formData.description || '',
          action: formData.action,
          camera_direction: formData.camera_direction,
          duration: formData.duration,
          characters: formData.characters,
        });
      }
      await loadData();
      handleCloseDialog();
    } catch (err) {
      console.error('Save error:', err);
    }
  };

  const handleDelete = async (sceneId: number) => {
    if (!confirm('Are you sure you want to delete this scene?')) return;

    try {
      await api.deleteScene(sceneId);
      await loadData();
    } catch (err) {
      console.error('Delete error:', err);
    }
  };

  const handleProjectChange = (projectId: string) => {
    console.log('Project changed to:', projectId);
    // Prevent setting to empty string, use 'all' instead
    const value = projectId === '' ? 'all' : projectId;
    setSelectedProject(value);
    loadData();
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'generating':
        return 'warning';
      case 'failed':
        return 'error';
      default:
        return 'default';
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

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      {/* Header */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h4" gutterBottom>
            Scenes
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Manage scenes for your projects
          </Typography>
        </Box>
        <Box display="flex" gap={1}>
          <Button
            variant="outlined"
            startIcon={<RefreshIcon />}
            onClick={loadData}
          >
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            onClick={handleOpenCreate}
            disabled={!selectedProject}
          >
            Create Scene
          </Button>
        </Box>
      </Box>

      {/* Project Selector */}
      <Paper sx={{ p: 2, mb: 3 }}>
        <Typography variant="subtitle2" gutterBottom>
          Select Project:
        </Typography>
        <TextField
          select
          value={selectedProject}
          onChange={(e) => handleProjectChange(e.target.value)}
          sx={{ minWidth: 300 }}
          placeholder="Choose a project"
        >
          <MenuItem value="all" disabled>
            All Projects
          </MenuItem>
          {/* Debug: show projects count */}
          <Typography variant="caption" sx={{ display: 'block', mb: 1 }}>
            Projects count: {projects.length}
          </Typography>
          
          {projects.length > 0 ? (
            projects.map((project) => (
              <MenuItem key={project.id} value={project.id}>
                {project.name || `Project #${project.id}`}
              </MenuItem>
            ))
          ) : (
            <MenuItem value="none" disabled>
              No projects available
            </MenuItem>
          )}
        </TextField>
      </Paper>

      {/* Scenes Grid */}
      {scenes.length > 0 ? (
        <Grid container spacing={3}>
          {scenes
            .filter((scene) => selectedProject === 'all' || scene.project_id === Number(selectedProject))
            .map((scene) => (
              <Grid item xs={12} md={6} lg={4} key={scene.id}>
                <Card
                  sx={{
                    border: '1px solid #e0e0e0',
                    display: 'flex',
                    flexDirection: 'column',
                    transition: 'all 0.2s',
                    '&:hover': {
                      borderColor: '#6200ea',
                      boxShadow: '0 4px 12px rgba(98, 0, 234, 0.15)',
                    },
                  }}
                >
                  <CardContent sx={{ flex: 1 }}>
                    <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
                      <Box>
                        <Typography variant="h6" gutterBottom>
                          {scene.name || `Scene #${scene.id}`}
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                          {scene.description}
                        </Typography>
                      </Box>
                      <Chip
                        size="small"
                        label={scene.generation_status || 'pending'}
                        color={getStatusColor(scene.generation_status || 'pending')}
                      />
                    </Box>

                    <Box mb={2}>
                      <Typography variant="caption" color="text.secondary" display="block">
                        <VideocamIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                        Action: {scene.action || 'N/A'}
                      </Typography>
                      <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        Camera: {scene.camera_direction || 'N/A'}
                      </Typography>
                      <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        Duration: {scene.duration || 10}s
                      </Typography>
                    </Box>

                    {scene.characters && scene.characters.length > 0 && (
                      <Box mt={2}>
                        <Typography variant="caption" color="text.secondary" display="block" mb={1}>
                          Characters:
                        </Typography>
                        <Box display="flex" gap={0.5} flexWrap="wrap">
                          {scene.characters.map((charId) => (
                            <Chip key={charId} size="small" label={`#${charId}`} />
                          ))}
                        </Box>
                      </Box>
                    )}
                  </CardContent>

                  <CardActions sx={{ p: 2, borderTop: '1px solid #e0e0e0' }}>
                    <Button
                      size="small"
                      startIcon={<EditIcon />}
                      onClick={() => handleOpenEdit(scene)}
                    >
                      Edit
                    </Button>
                    <Button
                      size="small"
                      color="error"
                      startIcon={<DeleteIcon />}
                      onClick={() => handleDelete(scene.id)}
                    >
                      Delete
                    </Button>
                  </CardActions>
                </Card>
              </Grid>
            ))}
        </Grid>
      ) : (
        <Paper sx={{ p: 6, border: '1px solid #e0e0e0', textAlign: 'center' }}>
          <Box display="flex" flexDirection="column" alignItems="center" gap={2}>
            <VideocamIcon style={{ fontSize: 64, color: '#424242' }} />
            <Typography variant="h6" gutterBottom>
              No scenes yet
            </Typography>
            <Typography variant="body2" color="text-secondary" mb={3}>
              Create your first scene to get started
            </Typography>
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={handleOpenCreate}
              disabled={!selectedProject}
            >
              Create Scene
            </Button>
          </Box>
        </Paper>
      )}

      {/* Create/Edit Dialog */}
      <Dialog
        open={dialogOpen}
        onClose={handleCloseDialog}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>
          {editingScene ? 'Edit Scene' : 'Create New Scene'}
        </DialogTitle>
        <DialogContent>
          <Box component="form" sx={{ mt: 2, display: 'flex', flexDirection: 'column', gap: 2 }}>
            <TextField
              label="Name"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              fullWidth
              placeholder="Optional scene name"
            />
            <TextField
              label="Description"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              fullWidth
              multiline
              rows={3}
              required
            />
            <TextField
              label="Action"
              value={formData.action}
              onChange={(e) => setFormData({ ...formData, action: e.target.value })}
              fullWidth
              placeholder="What happens in this scene?"
            />
            <TextField
              label="Camera Direction"
              value={formData.camera_direction}
              onChange={(e) => setFormData({ ...formData, camera_direction: e.target.value })}
              fullWidth
              placeholder="e.g., Close up, Wide shot, Tracking shot"
            />
            <TextField
              label="Duration (seconds)"
              type="number"
              value={formData.duration}
              onChange={(e) => setFormData({ ...formData, duration: Number(e.target.value) })}
              fullWidth
              InputProps={{ inputProps: { min: 1 } }}
              sx={{ maxWidth: 200 }}
            />
            {characters.length > 0 && (
              <TextField
                label="Characters"
                value={formData.characters[0] || ''}
                onChange={(e) => setFormData({
                  ...formData,
                  characters: e.target.value ? [Number(e.target.value)] : []
                })}
                fullWidth
                select
              >
                {characters.map((char) => (
                  <MenuItem key={char.id} value={char.id}>
                    {char.name}
                  </MenuItem>
                ))}
              </TextField>
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleCloseDialog}>Cancel</Button>
          <Button onClick={handleSave} variant="contained">
            {editingScene ? 'Save Changes' : 'Create Scene'}
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
