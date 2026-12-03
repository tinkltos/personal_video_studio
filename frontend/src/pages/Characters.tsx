import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  TextField,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  IconButton,
  Tooltip,
  CircularProgress,
  Alert,
  Grid,
  Card,
  CardContent,
  CardActions,
  Avatar,
  Divider,
  Select,
  MenuItem,
} from '@mui/material';
import {
  Add,
  Edit,
  Delete,
  Person,
  Image,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character } from '../types';

export default function Characters() {
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);

  // Create character dialog
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [appearance, setAppearance] = useState('');
  const [visualStyle, setVisualStyle] = useState('');

  // Edit character dialog
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [editName, setEditName] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editAppearance, setEditAppearance] = useState('');
  const [editVisualStyle, setEditVisualStyle] = useState('');

  // Delete confirmation dialog
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);

  useEffect(() => {
    loadData();
  }, [selectedProjectId]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch projects
      const projectsData = await api.listProjects();
      setProjects(projectsData);

      // If no projects selected, select first one
      if (projectsData.length > 0 && selectedProjectId === null) {
        setSelectedProjectId(projectsData[0].id);
      }

      // Always fetch characters for selected project
      if (selectedProjectId !== null) {
        const charactersData = await api.listCharacters(selectedProjectId);
        setCharacters(charactersData);
      }
    } catch (err) {
      setError('Failed to load characters');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateCharacter = async () => {
    if (!name.trim()) return;

    try {
      setCreating(true);
      const formData = new FormData();
      formData.append('name', name.trim());
      formData.append('description', description.trim());
      formData.append('appearance', appearance.trim());
      formData.append('visual_style', visualStyle.trim());

      // Use selected project ID for character creation
      await api.createCharacter(selectedProjectId || 1, formData);
      setName('');
      setDescription('');
      setAppearance('');
      setVisualStyle('');
      setCreateDialogOpen(false);
      loadData();
    } catch (err) {
      console.error('Failed to create character:', err);
    } finally {
      setCreating(false);
    }
  };

  const handleEditCharacter = async () => {
    if (!editingCharacter || !editName.trim()) return;

    try {
      // Note: Edit endpoint not implemented in current API
      // Would call: await api.updateCharacter(editingCharacter.id, { name: editName.trim(), description: editDescription.trim(), appearance: ..., visual_style: ... });
      setEditName('');
      setEditDescription('');
      setEditAppearance('');
      setEditVisualStyle('');
      setEditDialogOpen(false);
      loadData();
    } catch (err) {
      console.error('Failed to edit character:', err);
    }
  };

  const handleDeleteCharacter = async () => {
    if (!deletingCharacter) return;

    try {
      // Note: Delete endpoint not implemented
      setDeleteDialogOpen(false);
      setDeletingCharacter(null);
      loadData();
    } catch (err) {
      console.error('Failed to delete character:', err);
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

  const safeParseJSON = (str: string | null): Record<string, any> | null => {
    if (!str) return null;
    try {
      return JSON.parse(str);
    } catch {
      return null;
    }
  };

  const appearanceData = safeParseJSON(appearance);
  const visualStyleData = safeParseJSON(visualStyle);

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      {/* Header */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h4" gutterBottom>
            Characters
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Create and manage character profiles
          </Typography>
        </Box>
        <Box display="flex" gap={2}>
          <Select
            labelId="project-select-label"
            id="project-select"
            label="Project"
            value={selectedProjectId ?? undefined}
            onChange={(e) => {
              const val = e.target.value;
              setSelectedProjectId(val ? Number(val) : null);
            }}
            style={{ minWidth: 150 }}
          >
            <MenuItem value="">
              <em>None</em>
            </MenuItem>
            {projects.map((project) => (
              <MenuItem key={project.id} value={project.id}>
                {project.name}
              </MenuItem>
            ))}
          </Select>
          <Button
            variant="contained"
            startIcon={<Add />}
            onClick={() => setCreateDialogOpen(true)}
          >
            New Character
          </Button>
        </Box>
      </Box>

      {/* Characters Grid */}
      <Grid container spacing={3}>
        {characters.length > 0 ? (
          characters.map((character) => (
            <Grid item xs={12} md={6} lg={4} key={character.id}>
              <Card sx={{ border: '1px solid #333', display: 'flex', flexDirection: 'column' }}>
                <Box sx={{ p: 3, display: 'flex', alignItems: 'center', gap: 2 }}>
                  <Avatar sx={{ width: 64, height: 64, bgcolor: '#6200ea' }}>
                    <Person />
                  </Avatar>
                  <Box flex={1}>
                    <Typography variant="h6" gutterBottom>
                      {character.name}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      ID: {character.id}
                    </Typography>
                  </Box>
                  <Box display="flex" gap={1}>
                    <Tooltip title="Edit">
                      <IconButton size="small" onClick={() => {
                        setEditingCharacter(character);
                        setEditName(character.name);
                        setEditDescription(character.description || '');
                        setEditAppearance(character.appearance ? JSON.stringify(character.appearance) : '');
                        setEditVisualStyle(character.visual_style ? JSON.stringify(character.visual_style) : '');
                        setEditDialogOpen(true);
                      }}>
                        <Edit fontSize="small" />
                      </IconButton>
                    </Tooltip>
                    <Tooltip title="Delete">
                      <IconButton size="small" color="error" onClick={() => {
                        setDeletingCharacter(character);
                        setDeleteDialogOpen(true);
                      }}>
                        <Delete fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                </Box>

                <Divider />

                <CardContent sx={{ flex: 1 }}>
                  {character.description && (
                    <Typography variant="body2" color="text.secondary" mb={2}>
                      {character.description}
                    </Typography>
                  )}

                  {appearanceData && (
                    <Box mb={2}>
                      <Typography variant="subtitle2" gutterBottom color="text.secondary">
                        Appearance
                      </Typography>
                      <Typography variant="body2">
                        {JSON.stringify(appearanceData, null, 2)}
                      </Typography>
                    </Box>
                  )}

                  {visualStyleData && (
                    <Box>
                      <Typography variant="subtitle2" gutterBottom color="text.secondary">
                        Visual Style
                      </Typography>
                      <Typography variant="body2">
                        {JSON.stringify(visualStyleData, null, 2)}
                      </Typography>
                    </Box>
                  )}
                </CardContent>

                <CardActions sx={{ p: 2 }}>
                  <Button
                    size="small"
                    startIcon={<Image />}
                    onClick={() => console.log('View character details:', character.id)}
                  >
                    Details
                  </Button>
                  <Button
                    size="small"
                    color="error"
                    startIcon={<Delete />}
                    onClick={() => {
                      setDeletingCharacter(character);
                      setDeleteDialogOpen(true);
                    }}
                  >
                    Delete
                  </Button>
                </CardActions>
              </Card>
            </Grid>
          ))
        ) : (
          <Grid item xs={12}>
            <Paper sx={{ p: 6, border: '1px solid #333', textAlign: 'center' }}>
              <Box display="flex" flexDirection="column" alignItems="center" gap={2}>
                <Person style={{ fontSize: 64, color: '#424242' }} />
                <Typography variant="h6" gutterBottom>
                  No characters yet
                </Typography>
                <Typography variant="body2" color="text-secondary" mb={3}>
                  Create character profiles to use in your scenes
                </Typography>
                <Button
                  variant="contained"
                  startIcon={<Add />}
                  onClick={() => setCreateDialogOpen(true)}
                >
                  New Character
                </Button>
              </Box>
            </Paper>
          </Grid>
        )}
      </Grid>

      {/* Create Character Dialog */}
      <Dialog
        open={createDialogOpen}
        onClose={() => {
          setCreateDialogOpen(false);
          setName('');
          setDescription('');
          setAppearance('');
          setVisualStyle('');
        }}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Create New Character</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Enter character details
          </DialogContentText>
          <TextField
            autoFocus
            margin="dense"
            label="Name"
            fullWidth
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <TextField
            margin="dense"
            label="Description"
            fullWidth
            multiline
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Appearance (JSON)"
            fullWidth
            multiline
            rows={2}
            placeholder='{"eyes": "blue", "hair": "brown"}'
            value={appearance}
            onChange={(e) => setAppearance(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Visual Style (JSON)"
            fullWidth
            multiline
            rows={2}
            placeholder='{"style": "realistic", "mood": "happy"}'
            value={visualStyle}
            onChange={(e) => setVisualStyle(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setCreateDialogOpen(false);
            setName('');
            setDescription('');
            setAppearance('');
            setVisualStyle('');
          }}>
            Cancel
          </Button>
          <Button onClick={handleCreateCharacter} variant="contained" disabled={creating}>
            {creating ? <CircularProgress size={20} /> : 'Create'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Edit Character Dialog */}
      <Dialog
        open={editDialogOpen}
        onClose={() => {
          setEditDialogOpen(false);
          setEditingCharacter(null);
        }}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Edit Character</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Update character details
          </DialogContentText>
          <TextField
            autoFocus
            margin="dense"
            label="Name"
            fullWidth
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
            required
          />
          <TextField
            margin="dense"
            label="Description"
            fullWidth
            multiline
            rows={2}
            value={editDescription}
            onChange={(e) => setEditDescription(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Appearance (JSON)"
            fullWidth
            multiline
            rows={2}
            value={editAppearance}
            onChange={(e) => setEditAppearance(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Visual Style (JSON)"
            fullWidth
            multiline
            rows={2}
            value={editVisualStyle}
            onChange={(e) => setEditVisualStyle(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setEditDialogOpen(false);
            setEditingCharacter(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleEditCharacter} variant="contained">
            Save
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteDialogOpen}
        onClose={() => {
          setDeleteDialogOpen(false);
          setDeletingCharacter(null);
        }}
      >
        <DialogTitle>Delete Character</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Are you sure you want to delete "{deletingCharacter?.name}"?
            This action cannot be undone.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setDeleteDialogOpen(false);
            setDeletingCharacter(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleDeleteCharacter} variant="contained" color="error">
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
