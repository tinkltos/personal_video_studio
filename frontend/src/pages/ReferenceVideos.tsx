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
  Card,
  CardMedia,
  CardContent,
  CardActions,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  Select,
  MenuItem,
} from '@mui/material';
import {
  Upload,
  VideoLibrary,
  Delete,
  Refresh,
  PlayArrow,
} from '@mui/icons-material';
import { api } from '../api/client';
import { ReferenceVideo, Project } from '../types';

export default function ReferenceVideos() {
  const [videos, setVideos] = useState<ReferenceVideo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);

  // Upload dialog
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  useEffect(() => {
    loadData();
  }, []);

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

      // Fetch reference videos for selected project
      if (selectedProjectId !== null) {
        const videosData = await api.listReferenceVideos(selectedProjectId);
        setVideos(videosData);
      }
    } catch (err) {
      setError('Failed to load reference videos');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setSelectedFile(file);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    try {
      setUploading(true);
      await api.uploadReferenceVideo(selectedProjectId || 1, selectedFile);
      setSelectedFile(null);
      setUploadDialogOpen(false);
      loadData();
    } catch (err) {
      console.error('Upload failed:', err);
    } finally {
      setUploading(false);
    }
  };

  const handleDownload = async (video: ReferenceVideo) => {
    try {
      const blob = await api.downloadMedia(selectedProjectId || 1);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = video.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Download failed:', err);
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
            Reference Videos
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Upload and manage reference videos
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
            startIcon={<Refresh />}
            onClick={loadData}
          >
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={<Upload />}
            onClick={() => setUploadDialogOpen(true)}
          >
            Upload Video
          </Button>
        </Box>
      </Box>

      {/* Upload Dialog */}
      <Dialog
        open={uploadDialogOpen}
        onClose={() => {
          setUploadDialogOpen(false);
          setSelectedFile(null);
        }}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Upload Reference Video</DialogTitle>
        <DialogContent>
          <DialogContentText mb={2}>
            Select a video file to upload
          </DialogContentText>
          <input
            type="file"
            accept="video/*"
            onChange={handleFileSelect}
            style={{ display: 'none' }}
            id="video-upload"
          />
          <label htmlFor="video-upload">
            <Box
              sx={{
                border: '2px dashed #424242',
                borderRadius: '8px',
                p: 4,
                textAlign: 'center',
                cursor: 'pointer',
                '&:hover': {
                  borderColor: '#6200ea',
                },
              }}
            >
              {selectedFile ? (
                <Typography variant="body1">{selectedFile.name}</Typography>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  Click to select a video
                </Typography>
              )}
              <Typography variant="caption" display="block" color="text.secondary" mt={1}>
                MP4, MOV, AVI, MKV supported
              </Typography>
            </Box>
          </label>
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => {
              setUploadDialogOpen(false);
              setSelectedFile(null);
            }}
          >
            Cancel
          </Button>
          <Button
            onClick={handleUpload}
            variant="contained"
            disabled={!selectedFile || uploading}
          >
            {uploading ? <CircularProgress size={20} /> : 'Upload'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Videos Grid */}
      <Grid container spacing={3}>
        {videos.length > 0 ? (
          videos.map((video) => (
            <Grid item xs={12} md={6} lg={4} key={video.id}>
              <Card sx={{ border: '1px solid #333', display: 'flex', flexDirection: 'column' }}>
                <CardMedia
                  component="div"
                  sx={{
                    height: 200,
                    backgroundColor: '#1e1e1e',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  <VideoLibrary style={{ fontSize: 64, color: '#424242' }} />
                </CardMedia>
                <CardContent sx={{ flex: 1 }}>
                  <Typography variant="h6" gutterBottom>
                    {video.filename}
                  </Typography>

                  {video.duration && (
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Duration: {video.duration.toFixed(2)}s
                    </Typography>
                  )}

                  {video.width && video.height && (
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Resolution: {video.width}x{video.height}
                    </Typography>
                  )}

                  {video.fps && (
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      FPS: {video.fps.toFixed(2)}
                    </Typography>
                  )}

                  {video.thumbnail_path && (
                    <Box sx={{ mt: 2, width: '100%', height: 120, overflow: 'hidden', borderRadius: '4px' }}>
                      <CardMedia
                        component="img"
                        image={`http://localhost:8000${video.thumbnail_path}`}
                        alt={video.filename}
                        sx={{ width: '100%', height: '100%', objectFit: 'cover' }}
                      />
                    </Box>
                  )}
                </CardContent>

                <CardActions sx={{ p: 2 }}>
                  <Button
                    size="small"
                    startIcon={<PlayArrow />}
                    onClick={() => handleDownload(video)}
                  >
                    Preview
                  </Button>
                  <Button
                    size="small"
                    color="error"
                    startIcon={<Delete />}
                    onClick={() => {
                      // Delete endpoint not implemented
                      console.log('Delete video:', video.id);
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
                <VideoLibrary style={{ fontSize: 64, color: '#424242' }} />
                <Typography variant="h6" gutterBottom>
                  No reference videos yet
                </Typography>
                <Typography variant="body2" color="text.secondary" mb={3}>
                  Upload reference videos to use as visual reference for your projects
                </Typography>
                <Button
                  variant="contained"
                  startIcon={<Upload />}
                  onClick={() => setUploadDialogOpen(true)}
                >
                  Upload Video
                </Button>
              </Box>
            </Paper>
          </Grid>
        )}
      </Grid>
    </Container>
  );
}
