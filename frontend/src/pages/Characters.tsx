import { useEffect, useRef, useState } from 'react';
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
  Chip,
  Snackbar,
} from '@mui/material';
import {
  Add,
  Edit,
  Delete,
  Person,
  Image,
  DeleteOutline,
  Star,
} from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character, CharacterReference } from '../types';
import { imageUrl, PLACEHOLDER_IMAGE } from '../utils/media';

const MAX_REFERENCE_FILES = 8;
const ACCEPTED_IMAGE_TYPES = 'image/png,image/jpeg,image/jpg,image/webp';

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
  const [createReferenceFiles, setCreateReferenceFiles] = useState<File[]>([]);
  const createFileInputRef = useRef<HTMLInputElement>(null);

  // Edit character dialog
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<Character | null>(null);
  const [editName, setEditName] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editAppearance, setEditAppearance] = useState('');
  const [editVisualStyle, setEditVisualStyle] = useState('');
  const [editReferenceFiles, setEditReferenceFiles] = useState<File[]>([]);
  const [savingEdit, setSavingEdit] = useState(false);
  const editFileInputRef = useRef<HTMLInputElement>(null);

  // Delete confirmation dialog
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingCharacter, setDeletingCharacter] = useState<Character | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Reference-level actions
  const [deletingReference, setDeletingReference] = useState<{ character: Character; reference: CharacterReference } | null>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, [selectedProjectId]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      const projectsData = await api.listProjects();
      setProjects(projectsData);

      // Resolve the project id locally: reading `selectedProjectId` from the
      // closure would return `null` on the first render and skip the fetch.
      let projectId = selectedProjectId;
      if (projectId === null && projectsData.length > 0) {
        projectId = projectsData[0].id;
        setSelectedProjectId(projectId);
      }

      if (projectId !== null) {
        const charactersData = await api.listCharacters(projectId);
        setCharacters(charactersData);
      } else {
        setCharacters([]);
      }
    } catch (err) {
      setError('Failed to load characters');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const showToast = (message: string) => setToast(message);

  const parseField = (value: string): string | undefined => {
    const trimmed = value.trim();
    if (!trimmed) return '';
    try {
      JSON.parse(trimmed);
      return trimmed;
    } catch {
      // Not valid JSON: the backend stores a plain string, so pass it through.
      return trimmed;
    }
  };

  const resetCreateDialog = () => {
    setCreateDialogOpen(false);
    setName('');
    setDescription('');
    setAppearance('');
    setVisualStyle('');
    setCreateReferenceFiles([]);
    if (createFileInputRef.current) createFileInputRef.current.value = '';
  };

  const handleCreateCharacter = async () => {
    if (!name.trim()) return;

    try {
      setCreating(true);
      const formData = new FormData();
      formData.append('name', name.trim());
      formData.append('description', description.trim());
      formData.append('appearance', parseField(appearance) ?? '');
      formData.append('visual_style', parseField(visualStyle) ?? '');

      // Repeatable field: every file becomes a separate reference photo.
      createReferenceFiles.forEach((file) => formData.append('reference_photos', file));

      const created = await api.createCharacter(selectedProjectId || 1, formData);

      // Uploading as part of create can be rejected server-side; surface it
      // clearly rather than silently dropping the photos.
      if (createReferenceFiles.length > 0 && (created?.reference_photos?.length ?? 0) === 0) {
        await api.addCharacterReferences(created.id, createReferenceFiles);
      }

      showToast(`Character "${created.name}" created`);
      resetCreateDialog();
      await loadData();
    } catch (err) {
      console.error('Failed to create character:', err);
      showToast('Failed to create character');
    } finally {
      setCreating(false);
    }
  };

  const openEditDialog = (character: Character) => {
    setEditingCharacter(character);
    setEditName(character.name);
    setEditDescription(character.description || '');
    setEditAppearance(character.appearance ? JSON.stringify(character.appearance, null, 2) : '');
    setEditVisualStyle(character.visual_style ? JSON.stringify(character.visual_style, null, 2) : '');
    setEditReferenceFiles([]);
    if (editFileInputRef.current) editFileInputRef.current.value = '';
    setEditDialogOpen(true);
  };

  const handleEditCharacter = async () => {
    if (!editingCharacter || !editName.trim()) return;

    try {
      setSavingEdit(true);
      // Multipart keeps the reference photos attached; the backend appends them
      // without discarding the ones already stored.
      const formData = new FormData();
      formData.append('name', editName.trim());
      formData.append('description', editDescription.trim());
      const parsedAppearance = parseField(editAppearance);
      const parsedStyle = parseField(editVisualStyle);
      if (parsedAppearance) formData.append('appearance', parsedAppearance);
      if (parsedStyle) formData.append('visual_style', parsedStyle);

      editReferenceFiles.forEach((file) => formData.append('reference_photos', file));

      const updated = await api.updateCharacter(editingCharacter.id, formData);
      setEditingCharacter(updated);
      showToast(`Character "${updated.name}" updated`);
      setEditDialogOpen(false);
      await loadData();
    } catch (err) {
      console.error('Failed to edit character:', err);
      showToast('Failed to update character');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDeleteCharacter = async () => {
    if (!deletingCharacter) return;

    try {
      setDeleting(true);
      await api.deleteCharacter(deletingCharacter.id);
      showToast(`Character "${deletingCharacter.name}" deleted`);
      setDeleteDialogOpen(false);
      setDeletingCharacter(null);
      await loadData();
    } catch (err) {
      console.error('Failed to delete character:', err);
      showToast('Failed to delete character');
    } finally {
      setDeleting(false);
    }
  };

  const handleDeleteReference = async () => {
    if (!deletingReference) return;

    const { character, reference } = deletingReference;
    try {
      setBusy(true);
      await api.deleteCharacterReference(character.id, reference.id);
      showToast('Reference photo deleted');
      setDeletingReference(null);
      await loadData();
    } catch (err) {
      console.error('Failed to delete reference:', err);
      showToast('Failed to delete reference photo');
    } finally {
      setBusy(false);
    }
  };

  const onFilesSelected = (
    event: React.ChangeEvent<HTMLInputElement>,
    setFiles: React.Dispatch<React.SetStateAction<File[]>>
  ) => {
    const picked = Array.from(event.target.files ?? []);
    if (picked.length === 0) return;

    const valid = picked.filter((file) => file.type.startsWith('image/'));
    if (valid.length < picked.length) {
      showToast('Some files were skipped: only images are allowed');
    }
    setFiles((current) => [...current, ...valid].slice(0, MAX_REFERENCE_FILES));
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
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center" flexWrap="wrap" gap={2}>
        <Box>
          <Typography variant="h4" gutterBottom>
            Characters
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Create and manage character profiles and their reference photographs
          </Typography>
        </Box>
        <Box display="flex" gap={2}>
          <Select
            labelId="project-select-label"
            id="project-select"
            label="Project"
            value={selectedProjectId ?? ''}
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
              <Card sx={{ border: '1px solid #333', display: 'flex', flexDirection: 'column', height: '100%' }}>
                <Box sx={{ p: 3, display: 'flex', alignItems: 'center', gap: 2 }}>
                  <Avatar
                    sx={{ width: 64, height: 64, bgcolor: '#6200ea' }}
                    src={character.reference_photos?.[0] ? imageUrl(character.reference_photos[0].file_path) : undefined}
                  >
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
                      <IconButton size="small" onClick={() => openEditDialog(character)}>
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

                  {/* Reference photographs */}
                  <Box mb={2}>
                    <Box display="flex" justifyContent="space-between" alignItems="center" mb={1}>
                      <Typography variant="subtitle2" color="text.secondary">
                        Reference photos
                      </Typography>
                      <Chip
                        size="small"
                        label={character.reference_photos?.length ?? 0}
                        color={(character.reference_photos?.length ?? 0) > 0 ? 'primary' : 'default'}
                      />
                    </Box>

                    {(character.reference_photos?.length ?? 0) > 0 ? (
                      <Grid container spacing={1}>
                        {character.reference_photos.map((ref) => (
                          <Grid item xs={4} key={ref.id}>
                            <Box
                              sx={{
                                position: 'relative',
                                paddingTop: '100%',
                                borderRadius: 1,
                                overflow: 'hidden',
                                border: '1px solid #333',
                                bgcolor: '#111',
                              }}
                            >
                              <img
                                src={imageUrl(ref.file_path) || PLACEHOLDER_IMAGE}
                                alt={ref.filename}
                                loading="lazy"
                                style={{
                                  position: 'absolute',
                                  inset: 0,
                                  width: '100%',
                                  height: '100%',
                                  objectFit: 'cover',
                                }}
                              />
                              <IconButton
                                size="small"
                                sx={{
                                  position: 'absolute',
                                  top: 2,
                                  right: 2,
                                  bgcolor: 'rgba(0,0,0,0.6)',
                                  '&:hover': { bgcolor: 'rgba(180,0,0,0.8)' },
                                }}
                                onClick={() => setDeletingReference({ character, reference: ref })}
                              >
                                <DeleteOutline fontSize="small" color="error" />
                              </IconButton>
                              {ref.is_primary && (
                                <Star
                                  fontSize="small"
                                  sx={{
                                    position: 'absolute',
                                    bottom: 2,
                                    left: 2,
                                    color: '#ffd700',
                                  }}
                                />
                              )}
                            </Box>
                          </Grid>
                        ))}
                      </Grid>
                    ) : (
                      <Typography variant="caption" color="text.secondary">
                        No reference photos yet. Add photos so generation can use this character's identity.
                      </Typography>
                    )}
                  </Box>

                  {character.appearance && Object.keys(character.appearance).length > 0 && (
                    <Box mb={2}>
                      <Typography variant="subtitle2" gutterBottom color="text.secondary">
                        Appearance
                      </Typography>
                      <Typography variant="body2">
                        {JSON.stringify(character.appearance, null, 2)}
                      </Typography>
                    </Box>
                  )}

                  {character.visual_style && Object.keys(character.visual_style).length > 0 && (
                    <Box>
                      <Typography variant="subtitle2" gutterBottom color="text.secondary">
                        Visual Style
                      </Typography>
                      <Typography variant="body2">
                        {JSON.stringify(character.visual_style, null, 2)}
                      </Typography>
                    </Box>
                  )}
                </CardContent>

                <CardActions sx={{ p: 2, gap: 1 }}>
                  <Button size="small" startIcon={<Image />} onClick={() => openEditDialog(character)}>
                    Add photos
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
                <Typography variant="body2" color="text.secondary" mb={3}>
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
      <Dialog open={createDialogOpen} onClose={resetCreateDialog} maxWidth="sm" fullWidth>
        <DialogTitle>Create New Character</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Enter character details. Reference photographs can be attached below.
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

          {/* Reference photo upload */}
          <Box mt={2}>
            <Typography variant="subtitle2" gutterBottom>
              Reference photographs
            </Typography>
            <Button variant="outlined" component="label" size="small" startIcon={<Image />}>
              Choose images
              <input
                ref={createFileInputRef}
                type="file"
                accept={ACCEPTED_IMAGE_TYPES}
                multiple
                hidden
                onChange={(e) => onFilesSelected(e, setCreateReferenceFiles)}
              />
            </Button>
            <Typography variant="caption" display="block" color="text.secondary" mt={0.5}>
              Up to {MAX_REFERENCE_FILES} images. Used to keep the character's identity during generation.
            </Typography>

            {createReferenceFiles.length > 0 && (
              <Box mt={1} display="flex" flexWrap="wrap" gap={0.5}>
                {createReferenceFiles.map((file, index) => (
                  <Chip
                    key={`${file.name}-${index}`}
                    size="small"
                    label={file.name}
                    onDelete={() =>
                      setCreateReferenceFiles((files) => files.filter((_, i) => i !== index))
                    }
                  />
                ))}
              </Box>
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={resetCreateDialog}>Cancel</Button>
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
            Update character details. New reference photographs are appended to the existing ones.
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

          {/* Existing reference photos */}
          <Box mt={2}>
            <Typography variant="subtitle2" gutterBottom>
              Existing reference photographs
            </Typography>
            {(editingCharacter?.reference_photos?.length ?? 0) > 0 ? (
              <Grid container spacing={1}>
                {editingCharacter!.reference_photos.map((ref) => (
                  <Grid item xs={4} key={ref.id}>
                    <Box
                      sx={{
                        position: 'relative',
                        paddingTop: '100%',
                        borderRadius: 1,
                        overflow: 'hidden',
                        border: '1px solid #333',
                        bgcolor: '#111',
                      }}
                    >
                      <img
                        src={imageUrl(ref.file_path) || PLACEHOLDER_IMAGE}
                        alt={ref.filename}
                        loading="lazy"
                        style={{
                          position: 'absolute',
                          inset: 0,
                          width: '100%',
                          height: '100%',
                          objectFit: 'cover',
                        }}
                      />
                      <IconButton
                        size="small"
                        sx={{
                          position: 'absolute',
                          top: 2,
                          right: 2,
                          bgcolor: 'rgba(0,0,0,0.6)',
                          '&:hover': { bgcolor: 'rgba(180,0,0,0.8)' },
                        }}
                        onClick={() => setDeletingReference({ character: editingCharacter!, reference: ref })}
                      >
                        <DeleteOutline fontSize="small" color="error" />
                      </IconButton>
                    </Box>
                  </Grid>
                ))}
              </Grid>
            ) : (
              <Typography variant="caption" color="text.secondary">
                None uploaded yet.
              </Typography>
            )}
          </Box>

          {/* Append new reference photos */}
          <Box mt={2}>
            <Typography variant="subtitle2" gutterBottom>
              Add reference photographs
            </Typography>
            <Button variant="outlined" component="label" size="small" startIcon={<Image />}>
              Choose images
              <input
                ref={editFileInputRef}
                type="file"
                accept={ACCEPTED_IMAGE_TYPES}
                multiple
                hidden
                onChange={(e) => onFilesSelected(e, setEditReferenceFiles)}
              />
            </Button>
            {editReferenceFiles.length > 0 && (
              <Box mt={1} display="flex" flexWrap="wrap" gap={0.5}>
                {editReferenceFiles.map((file, index) => (
                  <Chip
                    key={`${file.name}-${index}`}
                    size="small"
                    label={file.name}
                    onDelete={() =>
                      setEditReferenceFiles((files) => files.filter((_, i) => i !== index))
                    }
                  />
                ))}
              </Box>
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setEditDialogOpen(false);
            setEditingCharacter(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleEditCharacter} variant="contained" disabled={savingEdit}>
            {savingEdit ? <CircularProgress size={20} /> : 'Save'}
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
            Its reference photographs will be removed too. This action cannot be undone.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => {
            setDeleteDialogOpen(false);
            setDeletingCharacter(null);
          }}>
            Cancel
          </Button>
          <Button onClick={handleDeleteCharacter} variant="contained" color="error" disabled={deleting}>
            {deleting ? <CircularProgress size={20} /> : 'Delete'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete single reference Dialog */}
      <Dialog
        open={deletingReference !== null}
        onClose={() => setDeletingReference(null)}
      >
        <DialogTitle>Delete Reference Photo</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Delete "{deletingReference?.reference.filename}"? This action cannot be undone.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeletingReference(null)}>Cancel</Button>
          <Button onClick={handleDeleteReference} variant="contained" color="error" disabled={busy}>
            {busy ? <CircularProgress size={20} /> : 'Delete'}
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar
        open={toast !== null}
        autoHideDuration={4000}
        onClose={() => setToast(null)}
        message={toast}
      />
    </Container>
  );
}