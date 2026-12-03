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
  DialogActions,
  Chip,
} from '@mui/material';
import {
  Download,
  Delete,
  Refresh,
  VideoLibrary,
  AutoAwesome,
  Image,
} from '@mui/icons-material';
import { api } from '../api/client';
import { MediaAsset } from '../types';
import { mediaUrl } from '../utils/media';

export default function MediaGallery() {
  const [media, setMedia] = useState<MediaAsset[]>([]);
  const [selectedMedia, setSelectedMedia] = useState<MediaAsset | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      const mediaData = await api.listMedia();
      setMedia(mediaData);
    } catch (err) {
      setError('Failed to load media gallery');
      console.error('Load error:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (asset: MediaAsset) => {
    try {
      const blob = await api.downloadMedia(asset.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = asset.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Download failed:', err);
    }
  };

  const handlePreview = (asset: MediaAsset) => {
    setSelectedMedia(asset);
  };

  const [deleting, setDeleting] = useState<number | null>(null);

  const handleDelete = async (assetId: number) => {
    if (!window.confirm('Delete this media asset? This cannot be undone.')) return;

    setDeleting(assetId);
    try {
      await api.deleteMedia(assetId);
      setMedia((current) => current.filter((item) => item.id !== assetId));
      if (selectedMedia?.id === assetId) setSelectedMedia(null);
    } catch (err) {
      console.error('Delete failed:', err);
      setError('Failed to delete media asset');
    } finally {
      setDeleting(null);
    }
  };

  const getMediaTypeIcon = (type: string) => {
    switch (type) {
      case 'image':
        return <Image style={{ fontSize: 48, color: '#4caf50' }} />;
      case 'video':
        return <VideoLibrary style={{ fontSize: 48, color: '#2196f3' }} />;
      case 'audio':
        return <AutoAwesome style={{ fontSize: 48, color: '#ff9800' }} />;
      default:
        return <VideoLibrary style={{ fontSize: 48, color: '#9e9e9e' }} />;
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
            Media Gallery
          </Typography>
          <Typography variant="body2" color="text.secondary">
            View and manage generated media
          </Typography>
        </Box>
        <Box display="flex" gap={1}>
          <Button
            variant="outlined"
            startIcon={<Refresh />}
            onClick={loadData}
          >
            Refresh
          </Button>
          <Button
            variant="outlined"
            startIcon={<AutoAwesome />}
            onClick={() => console.log('Start new generation')}
          >
            Generate New
          </Button>
        </Box>
      </Box>

      {/* Media Grid */}
      <Grid container spacing={3}>
        {media.length > 0 ? (
          media.map((asset) => (
            <Grid item xs={12} sm={6} md={4} lg={3} key={asset.id}>
              <Card
                sx={{
                  border: '1px solid #e0e0e0',
                  display: 'flex',
                  flexDirection: 'column',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  '&:hover': {
                    borderColor: '#6200ea',
                    transform: 'translateY(-2px)',
                    boxShadow: '0 4px 12px rgba(98, 0, 234, 0.15)',
                  },
                }}
                onClick={() => handlePreview(asset)}
              >
                <Box
                  sx={{
                    height: 200,
                    backgroundColor: '#f5f5f5',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    overflow: 'hidden',
                  }}
                >
                  {asset.file_type === 'image' && asset.thumbnail_path ? (
                    <CardMedia
                      component="img"
                      image={mediaUrl(asset.thumbnail_path)}
                      alt={asset.filename}
                      sx={{ width: '100%', height: '100%', objectFit: 'cover' }}
                    />
                  ) : asset.file_type === 'video' ? (
                    <video
                      src={mediaUrl(asset.file_path)}
                      muted
                      playsInline
                      preload="metadata"
                      style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                      onMouseOver={(e) => {
                        try {
                          const p = e.currentTarget.play();
                          if (p && typeof p.catch === 'function') {
                            // Browsers throw when autoplay is blocked; the poster
                            // frame stays visible, so this is non-fatal.
                            p.catch(() => undefined);
                          }
                        } catch {
                          /* ignore */
                        }
                      }}
                      onMouseOut={(e) => {
                        e.currentTarget.pause();
                        e.currentTarget.currentTime = 0;
                      }}
                    />
                  ) : (
                    getMediaTypeIcon(asset.file_type)
                  )}
                </Box>

                <CardContent sx={{ flex: 1 }}>
                  <Typography variant="subtitle2" gutterBottom noWrap>
                    {asset.filename}
                  </Typography>

                  <Box display="flex" gap={1} mb={2}>
                    <Chip
                      size="small"
                      label={asset.file_type}
                      color={
                        asset.file_type === 'image' ? 'success' :
                        asset.file_type === 'video' ? 'info' :
                        asset.file_type === 'audio' ? 'warning' : 'default'
                      }
                    />
                  </Box>

                  {asset.width && asset.height && (
                    <Typography variant="caption" color="text.secondary">
                      {asset.width}x{asset.height}
                    </Typography>
                  )}

                  {asset.duration && (
                    <Typography variant="caption" color="text.secondary">
                      {asset.duration}s
                    </Typography>
                  )}
                </CardContent>

                <CardActions sx={{ p: 2, borderTop: '1px solid #e0e0e0' }}>
                  <Button
                    size="small"
                    startIcon={<Download />}
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDownload(asset);
                    }}
                  >
                    Download
                  </Button>
                  <Button
                    size="small"
                    color="error"
                    startIcon={<Delete />}
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(asset.id);
                    }}
                    disabled={deleting === asset.id}
                  >
                    {deleting === asset.id ? 'Deleting…' : 'Delete'}
                  </Button>
                </CardActions>
              </Card>
            </Grid>
          ))
        ) : (
          <Grid item xs={12}>
            <Paper sx={{ p: 6, border: '1px solid #e0e0e0', textAlign: 'center' }}>
              <Box display="flex" flexDirection="column" alignItems="center" gap={2}>
                <AutoAwesome style={{ fontSize: 64, color: '#424242' }} />
                <Typography variant="h6" gutterBottom>
                  No media yet
                </Typography>
                <Typography variant="body2" color="text-secondary" mb={3}>
                  Generate content to see your media here
                </Typography>
              </Box>
            </Paper>
          </Grid>
        )}
      </Grid>

      {/* Preview Dialog */}
      <Dialog
        open={!!selectedMedia}
        onClose={() => setSelectedMedia(null)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          {selectedMedia?.filename}
          {selectedMedia?.scene_id && (
            <Chip
              size="small"
              label={`Scene #${selectedMedia.scene_id}`}
              sx={{ ml: 2 }}
            />
          )}
        </DialogTitle>
        <DialogContent>
          {selectedMedia && selectedMedia.file_type === 'image' && selectedMedia.thumbnail_path ? (
            <Box
              sx={{
                width: '100%',
                height: '100%',
                overflow: 'hidden',
                backgroundColor: '#1e1e1e',
                borderRadius: '4px',
              }}
            >
              <CardMedia
                component="img"
                image={`http://localhost:8000${selectedMedia.thumbnail_path}`}
                alt={selectedMedia.filename}
                sx={{ width: '100%', height: '100%', objectFit: 'contain' }}
              />
            </Box>
          ) : selectedMedia?.file_type === 'video' ? (
            <Box
              sx={{
                width: '100%',
                backgroundColor: '#1e1e1e',
                borderRadius: '4px',
                overflow: 'hidden',
              }}
            >
              <video
                src={mediaUrl(selectedMedia.file_path)}
                controls
                playsInline
                style={{ width: '100%', maxHeight: '60vh', display: 'block' }}
              />
              <Typography variant="caption" color="text.secondary" sx={{ p: 1 }} display="block">
                {selectedMedia.file_path}
              </Typography>
            </Box>
          ) : (
            <Box
              sx={{
                width: '100%',
                height: '400px',
                backgroundColor: '#1e1e1e',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                borderRadius: '4px',
              }}
            >
              <AutoAwesome style={{ fontSize: 64, color: '#424242' }} />
              <Typography variant="body2" color="text-secondary" ml={2}>
                Unsupported media type
              </Typography>
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSelectedMedia(null)}>
            Close
          </Button>
          <Button
            variant="contained"
            startIcon={<Download />}
            onClick={() => selectedMedia && handleDownload(selectedMedia)}
          >
            Download
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
