import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Avatar,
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
  Chip,
  CircularProgress,
  Alert,
  Grid,
  Card,
  CardContent,
  CardActions,
  List,
  ListItem,
  ListItemText,
  Select,
  MenuItem,
} from '@mui/material';
import {
  Delete,
  Add,
  PersonOutline,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Scene, Character, Project } from '../types';

export default function Storyboard() {
  const navigate = useNavigate();
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);

  // Create scene dialog
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [description, setDescription] = useState('');
  const [action, setAction] = useState('');
  const [cameraDirection, setCameraDirection] = useState('');
  const [duration, setDuration] = useState('');
  const [selectedCharacters, setSelectedCharacters] = useState<number[]>([]);

  // Scene deletion / navigation
  const [deletingScene, setDeletingScene] = useState<Scene | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    loadData();
    // Re-fetch when the project changes. `loadData` resolves the project id
    // locally, so the first render also fetches correctly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedProjectId]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch projects
      const projectsData = await api.listProjects();
      setProjects(projectsData);

      // Resolve locally so the initial load does not query `null`.
      let projectId = selectedProjectId;
      if (projectId === null && projectsData.length > 0) {
        projectId = projectsData[0].id;
        setSelectedProjectId(projectId);
      }

      // Fetch scenes and characters for selected project
      if (projectId !== null) {
        const [scenesData, charactersData] = await Promise.all([
          api.listScenes(projectId),
          api.listCharacters(projectId),
        ]);

        setScenes(scenesData);
        setCharacters(charactersData);
      }
    } catch (err) {
      setError('Failed to load storyboard');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateScene = async () => {
    if (!description.trim()) return;

    try {
      setCreating(true);
      await api.createScene({
        projectId: selectedProjectId || 1,
        description: description.trim(),
        action: action.trim() || undefined,
        camera_direction: cameraDirection.trim() || undefined,
        duration: duration ? parseFloat(duration) : undefined,
        characters: selectedCharacters.length > 0 ? selectedCharacters : undefined,
      });
      setDescription('');
      setAction('');
      setCameraDirection('');
      setDuration('');
      setSelectedCharacters([]);
      setCreateDialogOpen(false);
      loadData();
    } catch (err) {
      console.error('Failed to create scene:', err);
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteScene = async (scene: Scene) => {
    try {
      setDeleting(true);
      await api.deleteScene(scene.id);
      setScenes((current) => current.filter((item) => item.id !== scene.id));
    } catch (err) {
      console.error('Failed to delete scene:', err);
      setError('Failed to delete scene');
    } finally {
      setDeleting(false);
      setDeletingScene(null);
    }
  };

  const handleCharacterToggle = (characterId: number) => {
    if (selectedCharacters.includes(characterId)) {
      setSelectedCharacters(selectedCharacters.filter(id => id !== characterId));
    } else {
      setSelectedCharacters([...selectedCharacters, characterId]);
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
            Storyboard
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Plan and manage your scenes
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
            New Scene
          </Button>
        </Box>
      </Box>

      <Grid container spacing={3}>
        {/* Scenes */}
        <Grid item xs={12}>
          <Typography variant="h6" gutterBottom>
            Scenes
          </Typography>
          {scenes.length > 0 ? (
            <Box display="flex" flexDirection="column" gap={2}>
              {scenes.map((scene) => (
                <Card
                  key={scene.id}
                  sx={{ border: '1px solid #333', display: 'flex', flexDirection: 'column' }}
                >
                  <CardContent>
                    <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
                      <Box>
                        <Typography variant="h6" gutterBottom>
                          Scene {scene.id}
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                          {scene.description}
                        </Typography>
                      </Box>
                      <Box display="flex" gap={1}>
                        <Chip
                          size="small"
                          label={scene.generation_status}
                          color={scene.generation_status === 'completed' ? 'success' : scene.generation_status === 'running' ? 'info' : 'default'}
                        />
                        {scene.duration && (
                          <Chip size="small" label={`${scene.duration}s`} variant="outlined" />
                        )}
                      </Box>
                    </Box>

                    {scene.action && (
                      <Box mb={2}>
                        <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                          Action
                        </Typography>
                        <Typography variant="body2">{scene.action}</Typography>
                      </Box>
                    )}

                    {scene.camera_direction && (
                      <Box mb={2}>
                        <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                          Camera Direction
                        </Typography>
                        <Typography variant="body2">{scene.camera_direction}</Typography>
                      </Box>
                    )}

                    {scene.characters && scene.characters.length > 0 && (
                      <Box>
                        <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                          Characters
                        </Typography>
                        <Box display="flex" gap={1} flexWrap="wrap">
                          {scene.characters.map((charId) => {
                            const character = characters.find(c => c.id === charId);
                            return character ? (
                              <Chip
                                key={charId}
                                size="small"
                                label={character.name}
                                variant="outlined"
                              />
                            ) : null;
                          })}
                        </Box>
                      </Box>
                    )}
                  </CardContent>

                  <CardActions sx={{ p: 2, borderTop: '1px solid #333' }}>
                    <Button
                      size="small"
                      startIcon={<PersonOutline />}
                      onClick={() => {
                        // Send the user to the generation form with this scene
                        // pre-connected so parameters can be set there.
                        navigate(`/generation-configuration?scene=${scene.id}&project=${scene.project_id}`);
                      }}
                    >
                      Generate
                    </Button>
                    <Button
                      size="small"
                      color="error"
                      startIcon={<Delete />}
                      onClick={() => setDeletingScene(scene)}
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
                No scenes yet. Create your first scene to start storyboarding.
              </Typography>
            </Paper>
          )}
        </Grid>

        {/* Characters Panel */}
        <Grid item xs={12} md={4}>
          <Typography variant="h6" gutterBottom>
            Characters
          </Typography>
          {characters.length > 0 ? (
            <List sx={{ border: '1px solid #333', borderRadius: '4px' }}>
              {characters.map((character) => (
                <ListItem
                  key={character.id}
                  sx={{
                    borderBottom: '1px solid #333',
                    '&:last-child': { borderBottom: 'none' },
                  }}
                >
                  <Box display="flex" alignItems="center" gap={2} width="100%">
                    <Avatar sx={{ width: 32, height: 32, bgcolor: '#6200ea' }}>
                      {character.name.charAt(0).toUpperCase()}
                    </Avatar>
                    <ListItemText
                      primary={character.name}
                      secondary={character.description || 'No description'}
                      primaryTypographyProps={{ variant: 'body2' }}
                      secondaryTypographyProps={{ variant: 'caption' }}
                    />
                  </Box>
                </ListItem>
              ))}
            </List>
          ) : (
            <Typography variant="body2" color="text-secondary">
              No characters yet. Create characters first.
            </Typography>
          )}
        </Grid>
      </Grid>

      {/* Create Scene Dialog */}
      <Dialog
        open={createDialogOpen}
        onClose={() => {
          setCreateDialogOpen(false);
          setDescription('');
          setAction('');
          setCameraDirection('');
          setDuration('');
          setSelectedCharacters([]);
        }}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>Create New Scene</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Enter scene details
          </DialogContentText>
          <TextField
            autoFocus
            margin="dense"
            label="Description"
            fullWidth
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
          />
          <TextField
            margin="dense"
            label="Action"
            fullWidth
            multiline
            rows={2}
            value={action}
            onChange={(e) => setAction(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Camera Direction"
            fullWidth
            multiline
            rows={2}
            value={cameraDirection}
            onChange={(e) => setCameraDirection(e.target.value)}
          />
          <TextField
            margin="dense"
            label="Duration (seconds)"
            fullWidth
            type="number"
            value={duration}
            onChange={(e) => setDuration(e.target.value)}
          />
          <Box mt={2}>
            <Typography variant="subtitle2" gutterBottom color="text.secondary">
              Select Characters
            </Typography>
            <Box display="flex" gap={1} flexWrap="wrap">
              {characters.map((character) => (
                <Chip
                  key={character.id}
                  label={character.name}
                  onClick={() => handleCharacterToggle(character.id)}
                  color={selectedCharacters.includes(character.id) ? 'primary' : 'default'}
                  variant={selectedCharacters.includes(character.id) ? 'filled' : 'outlined'}
                />
              ))}
            </Box>
            {selectedCharacters.length > 0 && (
              <Typography variant="caption" color="text-secondary" display="block" mt={1}>
                Selected: {selectedCharacters.join(', ')}
              </Typography>
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setCreateDialogOpen(false);
            setDescription('');
            setAction('');
            setCameraDirection('');
            setDuration('');
            setSelectedCharacters([]);
          }}>
            Cancel
          </Button>
          <Button onClick={handleCreateScene} variant="contained" disabled={creating}>
            {creating ? <CircularProgress size={20} /> : 'Create'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete Scene Confirmation */}
      <Dialog open={deletingScene !== null} onClose={() => setDeletingScene(null)}>
        <DialogTitle>Delete Scene</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Are you sure you want to delete "
            {deletingScene?.name || `Scene ${deletingScene?.id}`}"?
            This action cannot be undone.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeletingScene(null)}>Cancel</Button>
          <Button
            onClick={() => deletingScene && handleDeleteScene(deletingScene)}
            variant="contained"
            color="error"
            disabled={deleting}
          >
            {deleting ? <CircularProgress size={20} /> : 'Delete'}
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
