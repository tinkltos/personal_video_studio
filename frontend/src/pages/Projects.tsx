import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Grid,
  Paper,
  Typography,
  Button,
  TextField,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  Chip,
  IconButton,
  Tooltip,
  CircularProgress,
  Alert,
} from '@mui/material';
import {
  Add,
  Edit,
  Delete,
  FolderOpen,
  CheckCircle,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Project } from '../types';
import { useNavigate } from 'react-router-dom';

export default function Projects() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  // Create project dialog
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDescription, setNewProjectDescription] = useState('');

  // Edit project dialog
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [editProjectName, setEditProjectName] = useState('');
  const [editProjectDescription, setEditProjectDescription] = useState('');

  // Delete confirmation dialog
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingProject, setDeletingProject] = useState<Project | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      const projectsData = await api.listProjects();
      setProjects(projectsData);
    } catch (err) {
      setError('Failed to load projects');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const [createError, setCreateError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<boolean>(false);

  const handleCreateProject = async () => {
    if (!newProjectName.trim()) return;

    setCreateError(null);
    setCreateSuccess(false);

    try {
      await api.createProject({
        name: newProjectName.trim(),
        description: newProjectDescription.trim() || undefined,
      });
      setNewProjectName('');
      setNewProjectDescription('');
      setCreateDialogOpen(false);
      setCreateSuccess(true);
      loadData();
    } catch (err) {
      setCreateError('Failed to create project. Please try again.');
      console.error('Failed to create project:', err);
    }
  };

  const handleEditProject = async () => {
    if (!editingProject || !editProjectName.trim()) return;

    try {
      // Note: Edit endpoint not implemented in current API
      setEditProjectName('');
      setEditProjectDescription('');
      setEditDialogOpen(false);
      loadData();
    } catch (err) {
      console.error('Failed to edit project:', err);
    }
  };

  const handleDeleteProject = async () => {
    if (!deletingProject) return;

    try {
      await api.deleteProject(deletingProject.id);
      setDeleteDialogOpen(false);
      setDeletingProject(null);
      loadData();
    } catch (err) {
      console.error('Failed to delete project:', err);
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

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      {/* Header */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h4" gutterBottom>
            Projects
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Manage your video projects
          </Typography>
        </Box>
        <Button
          variant="contained"
          startIcon={<Add />}
          onClick={() => setCreateDialogOpen(true)}
        >
          New Project
        </Button>
      </Box>

      {/* Projects List */}
      <Grid container spacing={3}>
        {projects.length > 0 ? (
          projects.map((project) => (
            <Grid item xs={12} md={6} lg={4} key={project.id}>
              <Paper
                sx={{
                  p: 3,
                  border: '1px solid #333',
                  display: 'flex',
                  flexDirection: 'column',
                  height: '100%',
                }}
              >
                <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
                  <Box
                    sx={{
                      width: 48,
                      height: 48,
                      borderRadius: '8px',
                      backgroundColor: '#6200ea',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: 'white',
                    }}
                  >
                    <FolderOpen />
                  </Box>
                  <Box display="flex" gap={1}>
                    <Tooltip title="Edit">
                      <IconButton size="small" onClick={() => {
                        setEditingProject(project);
                        setEditProjectName(project.name);
                        setEditProjectDescription(project.description || '');
                        setEditDialogOpen(true);
                      }}>
                        <Edit fontSize="small" />
                      </IconButton>
                    </Tooltip>
                    <Tooltip title="Delete">
                      <IconButton size="small" color="error" onClick={() => {
                        setDeletingProject(project);
                        setDeleteDialogOpen(true);
                      }}>
                        <Delete fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                </Box>

                <Typography variant="h6" gutterBottom>
                  {project.name}
                </Typography>

                {project.description && (
                  <Typography variant="body2" color="text.secondary" mb={2} sx={{ flex: 1 }}>
                    {project.description}
                  </Typography>
                )}

                <Box display="flex" gap={1} mb={2} flexWrap="wrap">
                  <Chip
                    size="small"
                    label={new Date(project.created_at).toLocaleDateString()}
                    variant="outlined"
                  />
                  <Chip
                    size="small"
                    icon={<CheckCircle />}
                    label="Active"
                    color="success"
                  />
                </Box>

                <Box mt="auto">
                  <Button
                    variant="contained"
                    fullWidth
                    startIcon={<FolderOpen />}
                    onClick={() => {
                      // Navigate to project detail
                      navigate(`/projects/${project.id}`, { replace: true });
                    }}
                  >
                    Open Project
                  </Button>
                </Box>
              </Paper>
            </Grid>
          ))
        ) : (
          <Grid item xs={12}>
            <Paper sx={{ p: 6, border: '1px solid #333', textAlign: 'center' }}>
              <Box display="flex" flexDirection="column" alignItems="center" gap={2}>
                <FolderOpen style={{ fontSize: 64, color: '#424242' }} />
                <Typography variant="h6" gutterBottom>
                  No projects yet
                </Typography>
                <Typography variant="body2" color="text.secondary" mb={3}>
                  Create your first project to get started
                </Typography>
                <Button
                  variant="contained"
                  startIcon={<Add />}
                  onClick={() => setCreateDialogOpen(true)}
                >
                  New Project
                </Button>
              </Box>
            </Paper>
          </Grid>
        )}
      </Grid>

      {/* Create Project Dialog */}
      <Dialog
        open={createDialogOpen}
        onClose={() => setCreateDialogOpen(false)}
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
            label="Project Name"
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
            rows={3}
            value={newProjectDescription}
            onChange={(e) => setNewProjectDescription(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setCreateDialogOpen(false);
            setNewProjectName('');
            setNewProjectDescription('');
          }}>
            Cancel
          </Button>
          {createSuccess && (
            <Box sx={{ my: 1 }}>
              <Alert severity="success" sx={{ marginBottom: 1 }}>
                Project created successfully!
              </Alert>
            </Box>
          )}
          {createError && (
            <Box sx={{ my: 1 }}>
              <Alert severity="error" sx={{ marginBottom: 1 }}>
                {createError}
              </Alert>
            </Box>
          )}
          <Button onClick={handleCreateProject} variant="contained" disabled={!!(createError || createSuccess)}>
            Create
          </Button>
        </DialogActions>
      </Dialog>

      {/* Edit Project Dialog */}
      <Dialog
        open={editDialogOpen}
        onClose={() => {
          setEditDialogOpen(false);
          setEditingProject(null);
        }}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Edit Project</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Update project details
          </DialogContentText>
          <TextField
            autoFocus
            margin="dense"
            label="Project Name"
            fullWidth
            value={editProjectName}
            onChange={(e) => setEditProjectName(e.target.value)}
            required
          />
          <TextField
            margin="dense"
            label="Description"
            fullWidth
            multiline
            rows={3}
            value={editProjectDescription}
            onChange={(e) => setEditProjectDescription(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setEditDialogOpen(false);
            setEditingProject(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleEditProject} variant="contained">
            Save
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteDialogOpen}
        onClose={() => {
          setDeleteDialogOpen(false);
          setDeletingProject(null);
        }}
      >
        <DialogTitle>Delete Project</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Are you sure you want to delete "{deletingProject?.name}"?
            This action cannot be undone and will delete all associated data.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setDeleteDialogOpen(false);
            setDeletingProject(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleDeleteProject} variant="contained" color="error">
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
