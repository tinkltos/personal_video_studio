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
  CardContent,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  IconButton,
  styled,
} from '@mui/material';
import {
  Refresh as RefreshIcon,
  CheckCircle as CheckCircleIcon,
  Error as ErrorIcon,
  Computer as ComputerIcon,
  Memory,
  Storage,
} from '@mui/icons-material';
import { api } from '../api/client';

const StyledProgressBar = styled(Box)({
  height: 8,
  backgroundColor: '#e0e0e0',
  borderRadius: 1,
  overflow: 'hidden',
  mb: 2,
});

const StyledProgressFill = styled(Box)({
  height: '100%',
  transition: 'width 0.3s',
});

interface ComfyUIStatus {
  connected?: boolean;
  server_info: {
    system: {
      os: string;
      ram_total: number;
      ram_free: number;
      comfyui_version: string;
      required_frontend_version: string;
      installed_templates_version: string;
      required_templates_version: string;
      comfy_package_versions: Array<{
        name: string;
        installed: string;
        required: string;
      }>;
      python_version: string;
      pytorch_version: string;
      embedded_python: boolean;
      deploy_environment: string;
      argv: string[];
    };
    devices: Array<{
      name: string;
      type: string;
      index: number;
      vram_total: number;
      vram_free: number;
      torch_vram_total: number;
      torch_vram_free: number;
    }>;
  };
  error?: string | null;
}

export default function ComfyUIStatus() {
  const [status, setStatus] = useState<ComfyUIStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = async () => {
    try {
      setLoading(true);
      setError(null);

      const data = await api.getComfyUIStatus();
      setStatus(data);
    } catch (err) {
      setError('Failed to load ComfyUI status');
      console.error('Load error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  const getOSIcon = (os: string | undefined | null): string => {
    if (!os) return '💻 Unknown';
    if (os.includes('win')) return '🪟 Windows';
    if (os.includes('darwin') || os.includes('mac')) return '🍎 macOS';
    if (os.includes('linux')) return '🐧 Linux';
    return '💻 Unknown';
  };

  const checkVersionMatch = (installed: string, required: string): boolean => {
    return installed === required;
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

  if (error || !status || !status.server_info?.system) {
    return (
      <Container maxWidth="lg" style={{ padding: '2rem' }}>
        <Alert severity="error" action={
          <IconButton onClick={loadStatus} size="small">
            <RefreshIcon />
          </IconButton>
        }>
          {error || 'ComfyUI status not available'}
        </Alert>
      </Container>
    );
  }

  const is_connected = status.connected ?? status.server_info?.devices?.length > 0;

  return (
    <Container maxWidth="xl" style={{ padding: '2rem' }}>
      {/* Header */}
      <Box mb={4} display="flex" justifyContent="space-between" alignItems="center">
        <Box>
          <Typography variant="h4" gutterBottom>
            ComfyUI Status
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Monitor ComfyUI server connection and GPU resources
          </Typography>
        </Box>
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={loadStatus}
        >
          Refresh Status
        </Button>
      </Box>

      {/* Connection Status */}
      <Grid container spacing={3} mb={3}>
        <Grid item xs={12}>
          <Paper sx={{ p: 3 }}>
            <Box display="flex" alignItems="center" gap={2}>
              {is_connected ? (
                <CheckCircleIcon sx={{ fontSize: 48, color: 'success.main' }} />
              ) : (
                <ErrorIcon sx={{ fontSize: 48, color: 'error.main' }} />
              )}
              <Box>
                <Typography variant="h6">
                  {is_connected ? 'Connected' : 'Disconnected'}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {is_connected
                    ? 'ComfyUI server is running and reachable'
                    : 'Unable to connect to ComfyUI server'}
                </Typography>
              </Box>
              {is_connected && (
                <Chip
                  label={`ComfyUI v${status.server_info.system.comfyui_version}`}
                  color="primary"
                  sx={{ ml: 2 }}
                />
              )}
            </Box>
          </Paper>
        </Grid>
      </Grid>

      {/* System Information */}
      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} md={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              System Information
            </Typography>
            <TableContainer>
              <Table size="small">
                <TableBody>
                  <TableRow>
                    <TableCell><ComputerIcon sx={{ mr: 1 }} /></TableCell>
                    <TableCell><strong>Operating System</strong></TableCell>
                    <TableCell>{getOSIcon(status.server_info.system.os)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell><Storage sx={{ mr: 1 }} /></TableCell>
                    <TableCell><strong>ComfyUI Version</strong></TableCell>
                    <TableCell>{status.server_info.system.comfyui_version}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell><Memory sx={{ mr: 1 }} /></TableCell>
                    <TableCell><strong>Python Version</strong></TableCell>
                    <TableCell>{status.server_info.system.python_version.split(' ')[0]}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell><Memory sx={{ mr: 1 }} /></TableCell>
                    <TableCell><strong>PyTorch Version</strong></TableCell>
                    <TableCell>{status.server_info.system.pytorch_version}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 'bold' }}>Deploy Environment</TableCell>
                    <TableCell>{status.server_info.system.deploy_environment}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>
        </Grid>

        <Grid item xs={12} md={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Memory Usage
            </Typography>
            <TableContainer>
              <Table size="small">
                <TableBody>
                  <TableRow>
                    <TableCell><strong>Total RAM</strong></TableCell>
                    <TableCell>{formatBytes(status.server_info.system.ram_total)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell><strong>Free RAM</strong></TableCell>
                    <TableCell>{formatBytes(status.server_info.system.ram_free)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell><strong>RAM Usage</strong></TableCell>
                    <TableCell>
                      {Math.round(
                        ((status.server_info.system.ram_total - status.server_info.system.ram_free) /
                          status.server_info.system.ram_total) *
                          100
                      )}%
                    </TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>
        </Grid>
      </Grid>

      {/* GPU Devices */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          GPU Devices
        </Typography>
        <Grid container spacing={3}>
          {status.server_info.devices.map((device) => (
            <Grid item xs={12} md={6} key={device.index}>
              <Card sx={{ border: '1px solid #e0e0e0' }}>
                <CardContent>
                  <Typography variant="subtitle1" gutterBottom>
                    {device.name}
                  </Typography>
                  <Typography variant="caption" color="text.secondary" display="block" mb={2}>
                    {device.type} • Index: {device.index}
                  </Typography>

                  {/* VRAM Usage */}
                  <Box mb={2}>
                    <Box display="flex" justifyContent="space-between" mb={1}>
                      <Typography variant="caption">VRAM Total</Typography>
                      <Typography variant="caption" fontWeight="bold">
                        {formatBytes(device.vram_total)}
                      </Typography>
                    </Box>
                    <Box display="flex" justifyContent="space-between" mb={1}>
                      <Typography variant="caption">VRAM Free</Typography>
                      <Typography variant="caption" fontWeight="bold" color="success.main">
                        {formatBytes(device.vram_free)}
                      </Typography>
                    </Box>
                    <Box display="flex" justifyContent="space-between">
                      <Typography variant="caption">VRAM Used</Typography>
                      <Typography variant="caption" fontWeight="bold" color="primary.main">
                        {formatBytes(device.vram_total - device.vram_free)} (
                        {Math.round(((device.vram_total - device.vram_free) / device.vram_total) * 100)}%)
                      </Typography>
                    </Box>
                  </Box>

                  {/* Progress Bar */}
                  <StyledProgressBar>
                    <StyledProgressFill
                      sx={{
                        width: `${(device.vram_free / device.vram_total) * 100}%`,
                        backgroundColor: device.vram_free > device.vram_total * 0.3 ? 'success.main' : 'warning.main',
                      }}
                    />
                  </StyledProgressBar>

                  <Typography variant="caption" color="text.secondary">
                    Available for generation: {device.vram_free > device.vram_total * 0.3 ? 'Yes' : 'Limited'}
                  </Typography>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Paper>

      {/* Installed Templates */}
      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          Installed Templates
        </Typography>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Template Name</TableCell>
                <TableCell>Installed</TableCell>
                <TableCell>Required</TableCell>
                <TableCell>Status</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {status.server_info.system.comfy_package_versions.map((pkg) => {
                const isMatch = checkVersionMatch(pkg.installed, pkg.required);
                return (
                  <TableRow key={pkg.name}>
                    <TableCell>{pkg.name}</TableCell>
                    <TableCell>{pkg.installed}</TableCell>
                    <TableCell>{pkg.required}</TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        label={isMatch ? '✓ Match' : '✗ Mismatch'}
                        color={isMatch ? 'success' : 'error'}
                      />
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      </Paper>
    </Container>
  );
}
