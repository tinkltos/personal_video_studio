import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  Button,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Grid,
  Alert,
  CircularProgress,
  Chip,
  Avatar,
  Snackbar,
  FormHelperText,
} from '@mui/material';
import { PlayArrow, VideoLibrary, Image as ImageIcon } from '@mui/icons-material';
import { api } from '../api/client';
import { Project, Character, ReferenceVideo } from '../types';
import { imageUrl, videoUrl } from '../utils/media';
import { useProject } from '../context/ProjectContext';

/**
 * Move Mode Defaults (Wan 2.2 Animate with LightX2V LoRA)
 * 
 * These MUST match the backend GenerationDefaults.for_mode(MotionTransferMode.MOVE)
 * in generation_config.py. Do not change independently.
 * 
 * Validated on RTX 5070 12GB:
 * - LightX2V distillation LoRA enables 4-step inference
 * - cfg=1.0 is required for distilled models
 * - length=81 (5s @ 16fps, normalized to 4n+1)
 */
const MOVE_DEFAULTS = {
  width: 832,
  height: 480,
  length: 81,
  fps: 16,
  steps: 4,
  cfg: 1.0,
  shift: 8.0,
  samplerName: 'uni_pc',
  scheduler: 'simple',
  randomizeSeed: true,
};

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

const MODE_DESCRIPTION = {
  move: 'Pose Transfer (Move Mode) — Animate your character with the motion from the source video. The character performs the same movements in a new scene.',
  mix: 'Character Replacement (Mix Mode) — Replace the person in the source video with your character. Experimental, currently blocked.',
};

export default function MotionTransfer() {
  const { /* setCurrentProject */ } = useProject();
  const [projects, setProjects] = useState<Project[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [referenceVideos, setReferenceVideos] = useState<ReferenceVideo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [selectedCharacterId, setSelectedCharacterId] = useState<number | null>(null);
  const [selectedVideoId, setSelectedVideoId] = useState<number | null>(null);

  const [prompt, setPrompt] = useState('A person performing the original dance movements, maintaining the same choreography and timing');
  const [negativePrompt, setNegativePrompt] = useState<string | null>(null);

  const [width, setWidth] = useState<number>(MOVE_DEFAULTS.width);
  const [height, setHeight] = useState<number>(MOVE_DEFAULTS.height);
  const [length, setLength] = useState<number>(MOVE_DEFAULTS.length);
  const [fps, setFps] = useState<number>(MOVE_DEFAULTS.fps);
  const [steps, setSteps] = useState<number>(MOVE_DEFAULTS.steps);
  const [cfg, setCfg] = useState<number>(MOVE_DEFAULTS.cfg);
  const [seed, setSeed] = useState<string>('');
  const [shift, setShift] = useState<number>(MOVE_DEFAULTS.shift);
  const [samplerName, setSamplerName] = useState<string>(MOVE_DEFAULTS.samplerName);
  const [scheduler, setScheduler] = useState<string>(MOVE_DEFAULTS.scheduler);
  const [randomizeSeed, setRandomizeSeed] = useState<boolean>(MOVE_DEFAULTS.randomizeSeed);
  const [resolutionPreset, setResolutionPreset] = useState<string>('832x480');
  const [motionTransferMode, setMotionTransferMode] = useState<'move' | 'mix'>('move');

  const [submitting, setSubmitting] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submittedJob, setSubmittedJob] = useState<{ id: number; promptId: string | null } | null>(null);

  useEffect(() => {
    loadInitial();
  }, []);

  useEffect(() => {
    if (selectedProjectId !== null) loadProjectData(selectedProjectId);
  }, [selectedProjectId]);

  const loadInitial = async () => {
    try {
      setLoading(true);
      setError(null);
      const projectsData = await api.listProjects();
      setProjects(projectsData);

      if (projectsData.length > 0) {
        const initialProjectId = projectsData[0].id;
        setSelectedProjectId(initialProjectId);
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
      const [charactersData, videosData] = await Promise.all([
        api.listCharacters(projectId).catch(() => []),
        api.listReferenceVideos(projectId).catch(() => []),
      ]);
      setCharacters(charactersData);
      setReferenceVideos(videosData);
      setSelectedCharacterId(null);
      setSelectedVideoId(null);
    } catch (err) {
      console.error('Failed to load project data:', err);
    }
  };

  const handleSubmit = async () => {
    if (submitting) return;
    
    // Validation
    if (!selectedProjectId) {
      setErrorMessage('Please select a project');
      return;
    }
    if (!selectedCharacterId) {
      setErrorMessage('Please select a character');
      return;
    }
    if (!selectedVideoId) {
      setErrorMessage('Please select a reference video');
      return;
    }
    if (!prompt.trim()) {
      setErrorMessage('Please enter a prompt');
      return;
    }

    setErrorMessage(null);
    setSubmitting(true);

    try {
      // Get reference image ID from selected character
      const selectedChar = characters.find(c => c.id === selectedCharacterId);
      const referenceImageId = selectedChar?.reference_photos?.[0]?.id;

      const parsedSeed = seed.trim() ? Number(seed) : undefined;
      
      const job = await api.createGenerationJob({
        projectId: selectedProjectId!,
        workflowId: 'wan22_animate',
        prompt: prompt.trim(),
        negativePrompt: negativePrompt === '' ? '' : (negativePrompt || undefined),
        motionTransferMode: motionTransferMode,
        referenceVideoId: selectedVideoId!,
        referenceImageId: referenceImageId!,
        width,
        height,
        length,
        fps,
        steps,
        cfg,
        seed: parsedSeed,
        shift,
        samplerName,
        scheduler,
        randomizeSeed,
        resolutionPreset: resolutionPreset || undefined,
      });

      setSubmittedJob({ id: job.id, promptId: job.comfyui_prompt_id });
      setToast(`Motion transfer job #${job.id} submitted`);
      setPrompt('');
    } catch (err) {
      console.error('Failed to create motion transfer job:', err);
      setErrorMessage('Failed to create motion transfer job. Please check inputs and ComfyUI status.');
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
      {errorMessage && (
        <Alert severity="error" sx={{ mb: 3 }} onClose={() => setErrorMessage(null)}>
          {errorMessage}
        </Alert>
      )}
      <Box mb={4}>
        <Typography variant="h4" gutterBottom>
          Motion Transfer
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {motionTransferMode === 'move'
            ? 'Animate your character with motion from a source video. The character performs the same dance/movements in a new scene.'
            : 'Replace the person in the source video with your character. Preserves original scene, camera, and lighting. Experimental.'}
        </Typography>
      </Box>

      {/* Mode Selector */}
      <Paper sx={{ p: 3, border: '1px solid #333', mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Mode
        </Typography>
        <FormControl fullWidth>
          <InputLabel>Transfer Mode</InputLabel>
          <Select
            label="Transfer Mode"
            value={motionTransferMode}
            onChange={(e) => setMotionTransferMode(e.target.value as 'move' | 'mix')}
          >
            <MenuItem value="move">
              <Box display="flex" flexDirection="column" gap={0.5}>
                <Typography variant="subtitle2">Character Animation (Move Mode)</Typography>
                <Typography variant="caption" color="text.secondary">
                  Reference character + source motion → new character animation in new scene
                </Typography>
              </Box>
            </MenuItem>
            <MenuItem value="mix">
              <Box display="flex" flexDirection="column" gap={0.5}>
                <Typography variant="subtitle2">Character Replacement (Mix Mode)</Typography>
                <Typography variant="caption" color="text.secondary">
                  Reference character + original footage → replace person, preserve scene. Experimental.
                </Typography>
              </Box>
            </MenuItem>
          </Select>
          <FormHelperText>
            Move mode uses validated LightX2V distillation (4 steps, cfg=1.0). Mix mode is experimental with unstable SAM2 tracking.
          </FormHelperText>
        </FormControl>
      </Paper>

      {submittedJob && (
        <Alert severity="success" sx={{ mb: 3 }} onClose={() => setSubmittedJob(null)}>
          Motion transfer job #{submittedJob.id} submitted to ComfyUI
          {submittedJob.promptId ? ` (prompt ${submittedJob.promptId.slice(0, 8)}…)` : ''}.
          Track progress in the Generation Queue page.
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* Project selection */}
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
                }}
              >
                {projects.map((project) => (
                  <MenuItem key={project.id} value={project.id}>
                    {project.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
          </Paper>
        </Grid>

        {/* Character & Video Selection */}
        <Grid item xs={12} md={8}>
          <Paper sx={{ p: 3, border: '1px solid #333', height: '100%' }}>
            <Typography variant="h6" gutterBottom>
              Input Assets
            </Typography>

            {/* Character Reference */}
            <Box mb={3}>
              <Typography variant="subtitle1" gutterBottom>
                <ImageIcon sx={{ mr: 1, verticalAlign: 'middle' }} /> Character Reference
              </Typography>
              <Typography variant="caption" color="text.secondary" display="block" mb={2}>
                The character that will perform the motion. Select an existing character or use its reference photos.
              </Typography>

              {characters.length === 0 ? (
                <Alert severity="info">
                  No characters in this project. Create one on the Characters page with reference photos.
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
                            border: isSelected ? '2px solid #6200ea' : '1px solid #333',
                            display: 'flex',
                            gap: 1.5,
                            alignItems: 'center',
                            transition: 'border-color 0.2s',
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
            </Box>

            {/* Reference Video (Motion Source) */}
            <Box mb={3}>
              <Typography variant="subtitle1" gutterBottom>
                <VideoLibrary sx={{ mr: 1, verticalAlign: 'middle' }} /> Reference Video (Motion Source)
              </Typography>
              <Typography variant="caption" color="text.secondary" display="block" mb={2}>
                The video providing the motion/choreography. The character will replicate these movements.
              </Typography>

              {referenceVideos.length === 0 ? (
                <Alert severity="info">
                  No reference videos in this project. Upload one on the Reference Videos page.
                </Alert>
              ) : (
                <Grid container spacing={2}>
                  {referenceVideos.map((video) => {
                    const isSelected = selectedVideoId === video.id;
                    return (
                      <Grid item xs={12} sm={6} md={4} key={video.id}>
                        <Box
                          className={`video-card ${isSelected ? 'selected' : ''}`}
                          onClick={() => setSelectedVideoId(isSelected ? null : video.id)}
                          sx={{
                            p: 2,
                            borderRadius: 2,
                            cursor: 'pointer',
                            border: isSelected ? '2px solid #6200ea' : '1px solid #333',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: 1,
                            transition: 'border-color 0.2s',
                          }}
                        >
                          <Box sx={{ position: 'relative', aspectRatio: '16/9', borderRadius: 1, overflow: 'hidden', bgColor: '#1a1a1a' }}>
                            {video.thumbnail_path ? (
                              <img
                                src={videoUrl(video.thumbnail_path)}
                                alt={video.name}
                                style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                              />
                            ) : (
                              <Box display="flex" justifyContent="center" alignItems="center" height="100%" color="text.secondary">
                                No thumbnail
                              </Box>
                            )}
                            {isSelected && (
                              <Box position="absolute" top={8} right={8} bgcolor="#6200ea" color="white" p={0.5} borderRadius={1}>
                                Selected
                              </Box>
                            )}
                          </Box>
                          <Typography variant="body2" noWrap>{video.name}</Typography>
                          <Typography variant="caption" color="text.secondary">
                            {video.duration ? `${video.duration.toFixed(1)}s` : ''} • {video.width}×{video.height} • {video.fps}fps
                          </Typography>
                        </Box>
                      </Grid>
                    );
                  })}
                </Grid>
              )}
            </Box>
          </Paper>
        </Grid>

        {/* Prompt + Parameters */}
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
              placeholder="Describe the scene, e.g. 'a person performing the original dance movements in a bright studio'"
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
              Generation Parameters
            </Typography>
            <Grid container spacing={2} mt={1}>
              <Grid item xs={6} md={3}>
                <FormControl fullWidth>
                  <InputLabel>Resolution Preset</InputLabel>
                  <Select
                    label="Resolution Preset"
                    value={resolutionPreset}
                    onChange={(e) => setResolutionPreset(e.target.value)}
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
                  inputProps={{ min: 0.1, max: 20, step: 0.1 }}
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
                <TextField
                  fullWidth
                  label="Shift"
                  type="number"
                  value={shift}
                  onChange={(e) => setShift(Number(e.target.value))}
                  inputProps={{ min: 0, max: 100, step: 0.5 }}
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
          </Paper>
        </Grid>

        {/* Mode Info */}
        <Grid item xs={12}>
          <Paper sx={{ p: 3, border: '1px solid #333', backgroundColor: motionTransferMode === 'move' ? '#e8f5e9' : '#fff3e0' }}>
            <Typography variant="h6" gutterBottom>
              {motionTransferMode === 'move' ? '✓' : '⚠'} {motionTransferMode === 'move' ? 'Move Mode (Pose Transfer)' : 'Mix Mode (Character Replacement)'}
            </Typography>
            <Typography variant="body1">
              {MODE_DESCRIPTION[motionTransferMode]}
            </Typography>
            {motionTransferMode === 'mix' && (
              <Alert severity="warning" sx={{ mt: 2 }}>
                Mix mode is experimental. Current limitations: SAM2 mask tracking unstable, temporal flickering expected, 
                no background reconstruction, identity drift across frames. Not recommended for production use.
              </Alert>
            )}
          </Paper>
        </Grid>

        <Grid item xs={12}>
          <Box mt={3} display="flex" alignItems="center" gap={2}>
            <Button
              type="button"
              variant="contained"
              startIcon={<PlayArrow />}
              disabled={submitting || !prompt.trim() || !selectedProjectId || !selectedCharacterId || !selectedVideoId}
              onClick={handleSubmit}
            >
              {submitting ? 'Submitting…' : 'Submit Motion Transfer'}
            </Button>
            <Typography variant="caption" color="text.secondary">
              {selectedCharacterId && selectedVideoId
                ? `Ready: "${characters.find(c => c.id === selectedCharacterId)?.name}" + "${referenceVideos.find(v => v.id === selectedVideoId)?.name}"`
                : 'Select character and video to enable'}
            </Typography>
          </Box>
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