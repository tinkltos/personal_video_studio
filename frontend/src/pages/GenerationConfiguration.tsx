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
  Accordion,
  AccordionSummary,
  AccordionDetails,
  FormHelperText,
} from '@mui/material';
import { PlayArrow, ExpandMore as ExpandMoreIcon } from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character, Scene, Workflow } from '../types';
import { imageUrl } from '../utils/media';
import { useProject } from '../context/ProjectContext';

/**
 * Defaults mirror the Wan 2.2 TI2V-5B builder (DEFAULT_WIDTH/DEFAULT_HEIGHT).
 * Measured on the live server (ComfyUI 0.46.0, wan2.2_ti2v_5B_fp16, RTX 5070
 * 12GB) with prompt/seed/length/steps held constant:
 *
 *     256x256   0/3 clean frames
 *     512x288   0/3
 *     576x320   2/3
 *     832x480   3/3
 *
 * Sub-480p renders are unreliable, so the form must not propose one: the UI
 * default has to agree with the backend presets or the two disagree on what
 * "quality" means.
 */
const DEFAULTS = {
  width: 832,
  height: 480,
  length: 49,
  fps: 16,
  steps: 20,
  cfg: 5.0,
  shift: 8.0,
  samplerName: 'uni_pc',
  scheduler: 'simple',
  randomizeSeed: true,
};

const WAN_WORKFLOW_ID = 'wan22_ti2v';

const RESOLUTION_PRESETS = [
  { value: '832x480', label: '832×480 (480p)' },
  { value: '960x544', label: '960×544 (544p)' },
  { value: '1280x704', label: '1280×704 (704p)' },
];

const SAMPLERS = [
  { value: 'uni_pc', label: 'UniPC' },
  { value: 'euler', label: 'Euler' },
  { value: 'euler_ancestral', label: 'Euler Ancestral' },
  { value: 'dpmpp_2m', label: 'DPM++ 2M' },
  { value: 'dpmpp_2m_sde', label: 'DPM++ 2M SDE' },
  { value: 'dpmpp_sde', label: 'DPM++ SDE' },
  { value: 'ddim', label: 'DDIM' },
  { value: 'lcm', label: 'LCM' },
];

const SCHEDULERS = [
  { value: 'simple', label: 'Simple' },
  { value: 'normal', label: 'Normal' },
  { value: 'karras', label: 'Karras' },
  { value: 'exponential', label: 'Exponential' },
  { value: 'polyexponential', label: 'PolyExponential' },
  { value: 'sgm_uniform', label: 'SGM Uniform' },
  { value: 'ays_sde', label: 'AYS SDE' },
];

export default function GenerationConfiguration() {
  const [searchParams] = useSearchParams();
  const { currentProject, setCurrentProject } = useProject();
  const [projects, setProjects] = useState<Project[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(currentProject?.id ?? null);
  const [selectedWorkflow, setSelectedWorkflow] = useState<string>(WAN_WORKFLOW_ID);
  const [selectedCharacterId, setSelectedCharacterId] = useState<number | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<number | null>(null);

  const [prompt, setPrompt] = useState('');
  const [negativePrompt, setNegativePrompt] = useState<string | null>(null); // null = system default
  const [width, setWidth] = useState<number>(DEFAULTS.width);
  const [height, setHeight] = useState<number>(DEFAULTS.height);
  const [length, setLength] = useState<number>(DEFAULTS.length);
  const [fps, setFps] = useState<number>(DEFAULTS.fps);
  const [steps, setSteps] = useState<number>(DEFAULTS.steps);
  const [cfg, setCfg] = useState<number>(DEFAULTS.cfg);
  const [seed, setSeed] = useState<string>('');
  // WAN-specific advanced parameters
  const [shift, setShift] = useState<number>(DEFAULTS.shift);
  const [samplerName, setSamplerName] = useState<string>(DEFAULTS.samplerName);
  const [scheduler, setScheduler] = useState<string>(DEFAULTS.scheduler);
  const [randomizeSeed, setRandomizeSeed] = useState<boolean>(DEFAULTS.randomizeSeed);
  const [resolutionPreset, setResolutionPreset] = useState<string>('');

  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submittedJob, setSubmittedJob] = useState<{ id: number; promptId: string | null } | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);

  useEffect(() => {
    loadInitial();
    // Search params are read once on mount: the Storyboard deep-links here with
    // ?scene=&project=, and re-running on param change would reload the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (selectedProjectId !== null) loadProjectData(selectedProjectId);
  }, [selectedProjectId]);

  // Sync with ProjectContext
  useEffect(() => {
    if (currentProject && currentProject.id !== selectedProjectId) {
      setSelectedProjectId(currentProject.id);
    }
  }, [currentProject?.id]);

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

      // Prefer URL param, then ProjectContext, then first project
      let initialProjectId: number | null = null;
      if (Number.isFinite(projectParam) && projectParam > 0) {
        initialProjectId = projectParam;
      } else if (currentProject) {
        initialProjectId = currentProject.id;
      } else if (projectsData.length > 0) {
        initialProjectId = projectsData[0].id;
      }

      if (initialProjectId) {
        setSelectedProjectId(initialProjectId);
        // Sync with ProjectContext
        const projectData = projectsData.find(p => p.id === initialProjectId);
        if (projectData && (!currentProject || currentProject.id !== initialProjectId)) {
          setCurrentProject(projectData);
        }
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
        negativePrompt: negativePrompt === '' ? '' : (negativePrompt || undefined), // Preserve empty string
        characterId: selectedCharacterId ?? undefined,
        width,
        height,
        length,
        fps,
        steps,
        cfg,
        seed: Number.isFinite(parsedSeed) ? parsedSeed : undefined,
        shift,
        samplerName,
        scheduler,
        randomizeSeed,
        resolutionPreset: resolutionPreset || undefined,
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
                onChange={(e) => {
                  const projectId = e.target.value ? Number(e.target.value) : null;
                  setSelectedProjectId(projectId);
                  if (projectId) {
                    const projectData = projects.find(p => p.id === projectId);
                    if (projectData) setCurrentProject(projectData);
                  }
                }}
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
                        className={`character-card ${isSelected ? 'selected' : ''}`}
                        onClick={() => setSelectedCharacterId(isSelected ? null : character.id)}
                        sx={{
                          p: 2,
                          borderRadius: 2,
                          cursor: 'pointer',
                          display: 'flex',
                          gap: 1.5,
                          alignItems: 'center',
                        }}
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
              value={negativePrompt ?? ''}
              onChange={(e) => { const v = e.target.value; setNegativePrompt(v === '' ? '' : (v || null)); }}
              placeholder="Leave empty for system default, or enter custom negative prompt"
              margin="normal"
              helperText={negativePrompt === null 
                ? "Using system default negative prompt" 
                : negativePrompt === '' 
                  ? "Explicit empty negative prompt (no negative conditioning)" 
                  : undefined}
            />
          </Paper>
        </Grid>

        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #333' }}>
            <Typography variant="h6" gutterBottom>
              Parameters
            </Typography>
            <Grid container spacing={2} mt={1}>
              <Grid item xs={6} md={3}>
                <FormControl fullWidth>
                  <InputLabel>Resolution Preset</InputLabel>
                  <Select
                    label="Resolution Preset"
                    value={resolutionPreset}
                    onChange={(e) => {
                      const val = e.target.value;
                      setResolutionPreset(val);
                      if (val) {
                        const preset = RESOLUTION_PRESETS.find(p => p.value === val);
                        if (preset) {
                          // This will be overridden by the preset on backend
                          // but we show the values for reference
                        }
                      }
                    }}
                  >
                    <MenuItem value="">Custom (use Width/Height below)</MenuItem>
                    {RESOLUTION_PRESETS.map((preset) => (
                      <MenuItem key={preset.value} value={preset.value}>
                        {preset.label}
                      </MenuItem>
                    ))}
                  </Select>
                  <FormHelperText>Presets override Width/Height. Only 480p+ supported for reliable results.</FormHelperText>
                </FormControl>
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="Width"
                  type="number"
                  value={width}
                  onChange={(e) => setWidth(Number(e.target.value))}
                  inputProps={{ min: 64, max: 2048, step: 8 }}
                  disabled={!!resolutionPreset}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="Height"
                  type="number"
                  value={height}
                  onChange={(e) => setHeight(Number(e.target.value))}
                  inputProps={{ min: 64, max: 2048, step: 8 }}
                  disabled={!!resolutionPreset}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="Length (frames)"
                  type="number"
                  value={length}
                  onChange={(e) => setLength(Number(e.target.value))}
                  inputProps={{ min: 5, max: 257, step: 4 }}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="FPS"
                  type="number"
                  value={fps}
                  onChange={(e) => setFps(Number(e.target.value))}
                  inputProps={{ min: 1, max: 60, step: 1 }}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="Steps"
                  type="number"
                  value={steps}
                  onChange={(e) => setSteps(Number(e.target.value))}
                  inputProps={{ min: 1, max: 100, step: 1 }}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="CFG"
                  type="number"
                  value={cfg}
                  onChange={(e) => setCfg(Number(e.target.value))}
                  inputProps={{ min: 1, max: 20, step: 0.5 }}
                />
              </Grid>
              <Grid item xs={6} md={3}>
                <TextField
                  fullWidth
                  label="Seed (blank = random)"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  inputProps={{ inputMode: 'numeric' }}
                />
              </Grid>
              <Grid item xs={6} md={3}>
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

            {/* Advanced WAN 2.2 Settings */}
            <Accordion expanded={showAdvanced} onChange={() => setShowAdvanced(!showAdvanced)} sx={{ mt: 2 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography variant="subtitle1">Advanced WAN 2.2 Settings</Typography>
              </AccordionSummary>
              <AccordionDetails>
                <Grid container spacing={2}>
                  <Grid item xs={6} md={3}>
                    <TextField
                      fullWidth
                      label="Shift"
                      type="number"
                      value={shift}
                      onChange={(e) => setShift(Number(e.target.value))}
                      inputProps={{ min: 0, max: 100, step: 0.5 }}
                      helperText="Model sampling shift (default 8.0)"
                    />
                  </Grid>
                  <Grid item xs={6} md={3}>
                    <FormControl fullWidth>
                      <InputLabel>Sampler</InputLabel>
                      <Select
                        label="Sampler"
                        value={samplerName}
                        onChange={(e) => setSamplerName(e.target.value)}
                      >
                        {SAMPLERS.map((s) => (
                          <MenuItem key={s.value} value={s.value}>
                            {s.label}
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                  </Grid>
                  <Grid item xs={6} md={3}>
                    <FormControl fullWidth>
                      <InputLabel>Scheduler</InputLabel>
                      <Select
                        label="Scheduler"
                        value={scheduler}
                        onChange={(e) => setScheduler(e.target.value)}
                      >
                        {SCHEDULERS.map((s) => (
                          <MenuItem key={s.value} value={s.value}>
                            {s.label}
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                  </Grid>
                  <Grid item xs={6} md={3}>
                    <FormControl fullWidth>
                      <input
                        type="checkbox"
                        checked={randomizeSeed}
                        onChange={(e) => setRandomizeSeed(e.target.checked)}
                        id="randomize-seed"
                      />
                      <label htmlFor="randomize-seed" style={{ marginLeft: 8 }}>
                        Randomize seed after generation
                      </label>
                    </FormControl>
                  </Grid>
                </Grid>
              </AccordionDetails>
            </Accordion>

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