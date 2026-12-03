import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  TextField,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  CircularProgress,
  Alert,
  Grid,
  Chip,
  Avatar,
  Snackbar,
} from '@mui/material';
import { PlayArrow } from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character, Scene, Workflow } from '../types';
import { imageUrl } from '../utils/media';

/**
 * Defaults mirror the Wan 2.2 TI2V-5B builder in
 * `src/local_ai_video_studio/workflows/wan22_ti2v.py`.
 *
 * The two controls that matter for clip length are now expressed separately:
 * a duration in *seconds* and a frame rate in *frames per second*. The frame
 * count sent to the sampler is derived from them and snapped to the closest
 * Wan-legal value (4n+1), because the Wan temporal VAE decodes
 * ((T - 1) / 4) latent frames per clip. 5 s at 16 fps = 80 raw frames -> 81
 * Wan frames -> 5.06 s actual output.
 */
const DEFAULTS = {
  width: 832,
  height: 480,
  length: 81,
  fps: 16,
  steps: 20,
  cfg: 5.0,
  duration: 5,
};

/**
 * Resolution presets, cheapest first. `832x480` is the production default:
 * the 5B fp16 model is ~10 GB of weights and a 48-channel 81-frame latent
 * leaves almost no headroom on a 12 GB RTX 5070, so 1280x704 will OOM at 81
 * frames on that card. Values are multiples of 32 as Wan requires.
 */
const RESOLUTION_PRESETS = [
  { label: '512 x 288 (fast)', width: 512, height: 288 },
  { label: '576 x 320', width: 576, height: 320 },
  { label: '704 x 384', width: 704, height: 384 },
  { label: '832 x 480 (recommended)', width: 832, height: 480 },
  { label: '960 x 544', width: 960, height: 544 },
  { label: '1280 x 704 (may OOM on 12 GB)', width: 1280, height: 704 },
] as const;

/** Snap a frame count to the closest Wan-legal 4n+1 value. */
function normalizeFrames(frames: number): number {
  const value = Math.max(5, Math.round(frames));
  const remainder = (value - 1) % 4;
  return remainder ? value + 4 - remainder : value;
}

const WAN_WORKFLOW_ID = 'wan22_ti2v';

export default function GenerationConfiguration() {
  const [searchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [selectedWorkflow, setSelectedWorkflow] = useState<string>(WAN_WORKFLOW_ID);
  const [selectedCharacterId, setSelectedCharacterId] = useState<number | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<number | null>(null);

  const [prompt, setPrompt] = useState('');
  const [negativePrompt, setNegativePrompt] = useState('');
  const [width, setWidth] = useState<number>(DEFAULTS.width);
  const [height, setHeight] = useState<number>(DEFAULTS.height);
  // Duration is expressed in seconds; the frame count is derived from it and
  // never edited directly by the user. See framesForDuration below.
  const [duration, setDuration] = useState<number>(DEFAULTS.duration);
  const [fps, setFps] = useState<number>(DEFAULTS.fps);
  const [steps, setSteps] = useState<number>(DEFAULTS.steps);
  const [cfg, setCfg] = useState<number>(DEFAULTS.cfg);
  const [seed, setSeed] = useState<string>('');
  const [resolutionPreset, setResolutionPreset] = useState<string>('');

  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submittedJob, setSubmittedJob] = useState<{ id: number; promptId: string | null } | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    loadInitial();
    // Search params are read once on mount: the Storyboard deep-links here with
    // ?scene=&project=, and re-running on param change would reload the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (selectedProjectId !== null) loadProjectData(selectedProjectId);
  }, [selectedProjectId]);

  const loadInitial = async () => {
    try {
      setLoading(true);
      setError(null);
      const [projectsData, workflowsData] = await Promise.all([
        api.listProjects(),
        api.listWorkflows().catch(() => []),
      ]);
      setProjects(projectsData);
      setWorkflows(Array.isArray(workflowsData) ? workflowsData : []);

      // Deep link from the Storyboard "Generate" button.
      const sceneParam = Number(searchParams.get('scene'));
      const projectParam = Number(searchParams.get('project'));

      if (Number.isFinite(projectParam) && projectParam > 0) {
        setSelectedProjectId(projectParam);
      } else if (projectsData.length > 0) {
        setSelectedProjectId(projectsData[0].id);
      }

      if (Number.isFinite(sceneParam) && sceneParam > 0) {
        setSelectedSceneId(sceneParam);
      }
    } catch (err) {
      setError('Failed to load projects');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const loadProjectData = async (projectId: number) => {
    try {
      const [charactersData, scenesData] = await Promise.all([
        api.listCharacters(projectId).catch(() => []),
        api.listScenes(projectId).catch(() => []),
      ]);
      setCharacters(charactersData);
      setScenes(scenesData);
      setSelectedCharacterId(null);
      setSelectedSceneId(null);
    } catch (err) {
      console.error('Failed to load project data:', err);
    }
  };

  const selectedCharacter = characters.find((c) => c.id === selectedCharacterId) ?? null;
  const characterReferenceCount = selectedCharacter?.reference_photos?.length ?? 0;

  // Derived, never user-editable: the frame count the sampler will actually
  // receive. Shown next to the duration so the seconds↔frames distinction is
  // visible in the UI instead of being an internal detail.
  const resolvedFrames = normalizeFrames(duration * fps);
  const resolvedDuration = resolvedFrames / fps;

  const handleSubmit = async () => {
    // Guard against a double click landing in the same tick: `submitting` is
    // React state and only takes effect on the next render, so without this
    // check two submissions could both pass validation.
    if (submitting || !selectedProjectId || !prompt.trim()) return;

    setErrorMessage(null);
    setSubmitting(true);

    try {
      const parsedSeed = seed.trim() ? Number(seed) : undefined;
      const job = await api.createGenerationJob({
        projectId: selectedProjectId,
        sceneId: selectedSceneId ?? undefined,
        workflowId: selectedWorkflow || WAN_WORKFLOW_ID,
        prompt: prompt.trim(),
        negativePrompt: negativePrompt.trim() || undefined,
        characterId: selectedCharacterId ?? undefined,
        width,
        height,
        // Duration is authoritative; the backend converts it to a 4n+1 frame
        // count. `length` is still sent so older backends keep working.
        duration,
        length: resolvedFrames,
        resolutionPreset: resolutionPreset || undefined,
        fps,
        steps,
        cfg,
        seed: Number.isFinite(parsedSeed) ? parsedSeed : undefined,
      });

      setSubmittedJob({ id: job.id, promptId: job.comfyui_prompt_id });
      setToast(`Generation job #${job.id} submitted`);
      setPrompt('');
    } catch (err) {
      console.error('Failed to create generation job:', err);
      setErrorMessage('Failed to create generation job. Please check the prompt and ComfyUI status.');
    } finally {
      setSubmitting(false);
    }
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

  return (
    <Container maxWidth={false} disableGutters>
      <Box mb={4}>
        <Typography variant="h4" gutterBottom>
          Generation Configuration
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Configure and submit a video generation job to ComfyUI
        </Typography>
      </Box>

      {submittedJob && (
        <Alert
          severity="success"
          sx={{ mb: 3 }}
          onClose={() => setSubmittedJob(null)}
        >
          Generation job #{submittedJob.id} submitted to ComfyUI
          {submittedJob.promptId ? ` (prompt ${submittedJob.promptId.slice(0, 8)}…)` : ''}.
          Track progress in the Generation Queue page.
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* Project + scene selection */}
        <Grid item xs={12} md={4}>
          <Paper sx={{ p: 3, border: '1px solid #333', height: '100%' }}>
            <Typography variant="h6" gutterBottom>
              Project
            </Typography>
            <FormControl fullWidth margin="normal">
              <InputLabel>Project</InputLabel>
              <Select
                label="Project"
                value={selectedProjectId ?? ''}
                onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : null)}
              >
                {projects.map((project) => (
                  <MenuItem key={project.id} value={project.id}>
                    {project.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <FormControl fullWidth margin="normal" disabled={scenes.length === 0}>
              <InputLabel>Scene (optional)</InputLabel>
              <Select
                label="Scene (optional)"
                value={selectedSceneId ?? ''}
                onChange={(e) => setSelectedSceneId(e.target.value ? Number(e.target.value) : null)}
              >
                <MenuItem value="">
                  <em>No scene</em>
                </MenuItem>
                {scenes.map((scene) => (
                  <MenuItem key={scene.id} value={scene.id}>
                    {scene.name || `Scene ${scene.id}`}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            {scenes.length === 0 && (
              <Typography variant="caption" color="text.secondary">
                No scenes yet — create one in the Storyboard to attach it here.
              </Typography>
            )}
          </Paper>
        </Grid>

        {/* Character selection */}
        <Grid item xs={12} md={8}>
          <Paper sx={{ p: 3, border: '1px solid #333', height: '100%' }}>
            <Typography variant="h6" gutterBottom>
              Character
            </Typography>
            <Typography variant="caption" color="text.secondary" display="block" mb={2}>
              Characters with reference photographs keep their identity in the generated video.
            </Typography>

            {characters.length === 0 ? (
              <Alert severity="info">
                No characters in this project yet. Create one on the Characters page.
              </Alert>
            ) : (
              <Grid container spacing={2}>
                {characters.map((character) => {
                  const count = character.reference_photos?.length ?? 0;
                  const isSelected = selectedCharacterId === character.id;
                  return (
                    <Grid item xs={12} sm={6} md={4} key={character.id}>
                      <Box
                        sx={{
                          p: 2,
                          border: `1px solid ${isSelected ? '#6200ea' : '#555'}`,
                          borderRadius: 2,
                          cursor: 'pointer',
                          backgroundColor: isSelected ? '#3700ea20' : 'transparent',
                          display: 'flex',
                          gap: 1.5,
                          alignItems: 'center',
                        }}
                        onClick={() => setSelectedCharacterId(isSelected ? null : character.id)}
                      >
                        <Avatar
                          src={
                            character.reference_photos?.[0]
                              ? imageUrl(character.reference_photos[0].file_path)
                              : undefined
                          }
                          sx={{ bgcolor: '#6200ea', width: 48, height: 48 }}
                        />
                        <Box flex={1} minWidth={0}>
                          <Typography variant="body2" noWrap>
                            {character.name}
                          </Typography>
                          <Chip
                            size="small"
                            label={`${count} ref${count === 1 ? '' : 's'}`}
                            color={count > 0 ? 'primary' : 'default'}
                            sx={{ mt: 0.5 }}
                          />
                        </Box>
                      </Box>
                    </Grid>
                  );
                })}
              </Grid>
            )}

            {selectedCharacter && characterReferenceCount === 0 && (
              <Alert severity="warning" sx={{ mt: 2 }}>
                "{selectedCharacter.name}" has no reference photos, so generation falls back to
                text-to-video without identity conditioning.
              </Alert>
            )}
          </Paper>
        </Grid>

        {/* Prompt + parameters */}
        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #333' }}>
            <Typography variant="h6" gutterBottom>
              Prompt
            </Typography>
            <TextField
              fullWidth
              multiline
              rows={3}
              label="Prompt"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe the shot, e.g. 'a person slowly turning their head toward the camera'"
              margin="normal"
              required
            />
            <TextField
              fullWidth
              multiline
              rows={2}
              label="Negative prompt (optional)"
              value={negativePrompt}
              onChange={(e) => setNegativePrompt(e.target.value)}
              placeholder="blurry, low quality, distorted"
              margin="normal"
            />
          </Paper>
        </Grid>

        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #333' }}>
            <Typography variant="h6" gutterBottom>
              Parameters
            </Typography>
            <Grid container spacing={2} mt={1}>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Duration (seconds)"
                  type="number"
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                  inputProps={{ min: 1, max: 30, step: 1 }}
                  helperText="Clip length in seconds"
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="FPS"
                  type="number"
                  value={fps}
                  onChange={(e) => setFps(Number(e.target.value))}
                  inputProps={{ min: 1, max: 60, step: 1 }}
                  helperText="Frames per second"
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Frame count"
                  type="number"
                  value={resolvedFrames}
                  onChange={(e) => {
                    const raw = Number(e.target.value);
                    setDuration(normalizeFrames(raw) / fps);
                  }}
                  inputProps={{ min: 5, max: 257, step: 4 }}
                  helperText={`Derived from duration × FPS; Wan snaps to 4n+1 → ${resolvedDuration.toFixed(2)}s actual`}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <FormControl fullWidth>
                  <InputLabel>Resolution</InputLabel>
                  <Select
                    label="Resolution"
                    value={resolutionPreset}
                    onChange={(e) => {
                      const next = e.target.value;
                      setResolutionPreset(next);
                      const preset = RESOLUTION_PRESETS.find((p) => p.label === next);
                      if (preset) {
                        setWidth(preset.width);
                        setHeight(preset.height);
                      }
                    }}
                  >
                    <MenuItem value="">
                      <em>Custom</em>
                    </MenuItem>
                    {RESOLUTION_PRESETS.map((preset) => (
                      <MenuItem key={preset.label} value={preset.label}>
                        {preset.label}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Width"
                  type="number"
                  value={width}
                  onChange={(e) => {
                    setWidth(Number(e.target.value));
                    setResolutionPreset('');
                  }}
                  inputProps={{ min: 32, max: 2048, step: 32 }}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Height"
                  type="number"
                  value={height}
                  onChange={(e) => {
                    setHeight(Number(e.target.value));
                    setResolutionPreset('');
                  }}
                  inputProps={{ min: 32, max: 2048, step: 32 }}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Steps"
                  type="number"
                  value={steps}
                  onChange={(e) => setSteps(Number(e.target.value))}
                  inputProps={{ min: 1, max: 100, step: 1 }}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="CFG"
                  type="number"
                  value={cfg}
                  onChange={(e) => setCfg(Number(e.target.value))}
                  inputProps={{ min: 1, max: 20, step: 0.5 }}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <TextField
                  fullWidth
                  label="Seed (blank = random)"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  inputProps={{ inputMode: 'numeric' }}
                />
              </Grid>
              <Grid item xs={12} sm={6} md={3}>
                <FormControl fullWidth>
                  <InputLabel>Workflow</InputLabel>
                  <Select
                    label="Workflow"
                    value={selectedWorkflow}
                    onChange={(e) => setSelectedWorkflow(e.target.value)}
                  >
                    <MenuItem value={WAN_WORKFLOW_ID}>Wan 2.2 TI2V-5B (video)</MenuItem>
                    {workflows.map((workflow) => (
                      <MenuItem key={workflow.id} value={workflow.id}>
                        {workflow.name}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </Grid>
            </Grid>

            <Alert severity="info" sx={{ mt: 2 }}>
              <Typography variant="body2">
                <strong>Summary:</strong> {width}×{height} @ {fps} FPS ·{' '}
                {resolvedFrames} frames · {resolvedDuration.toFixed(2)}s actual duration ·{' '}
                {steps} steps · CFG {cfg}.
                {characterReferenceCount > 0 && selectedCharacter
                  ? ` "${selectedCharacter.name}" reference photo is used as the start image for identity conditioning.`
                  : ' No character selected — this will be a text-to-video render.'}
              </Typography>
            </Alert>

            {errorMessage && (
              <Alert severity="error" sx={{ mt: 2 }}>
                {errorMessage}
              </Alert>
            )}

            <Box mt={3} display="flex" alignItems="center" gap={2}>
              <Button
                type="button"
                variant="contained"
                startIcon={<PlayArrow />}
                disabled={submitting || !prompt.trim() || !selectedProjectId}
                onClick={handleSubmit}
              >
                {submitting ? 'Submitting…' : 'Submit Generation'}
              </Button>
              {selectedCharacter && (
                <Typography variant="caption" color="text.secondary">
                  Using "{selectedCharacter.name}" with {characterReferenceCount} reference
                  photo{characterReferenceCount === 1 ? '' : 's'}
                </Typography>
              )}
            </Box>
          </Paper>
        </Grid>
      </Grid>

      <Snackbar
        open={toast !== null}
        autoHideDuration={4000}
        onClose={() => setToast(null)}
        message={toast}
      />
    </Container>
  );
}