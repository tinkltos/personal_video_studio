import * as React from 'react';
import {
  AppBar,
  Toolbar,
  Typography,
  IconButton,
  Chip,
  Avatar,
  Box,
  Menu,
  MenuItem,
  ListItemIcon,
  Divider,
} from '@mui/material';
import {
  Dashboard as DashboardIcon,
  Settings as SettingsIcon,
  Logout as LogoutIcon,
  AccountCircle as AccountIcon,
} from '@mui/icons-material';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

import { useProject } from '../../context/ProjectContext';
import { api } from '../../api/client';

export type GlobalHeaderProps = {
  onMenuClick?: () => void;
  isSidebarCollapsed?: boolean;
};

export const GlobalHeader: React.FC<GlobalHeaderProps> = ({ onMenuClick }) => {
  const { projects, currentProject } = useProject();
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const [comfyuiStatus, setComfyuiStatus] = useState<'connected' | 'disconnected' | 'unknown'>('unknown');
  const [queueCount, setQueueCount] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    const checkComfyuiStatus = async () => {
      try {
        // `/comfyui/status` is the real connectivity check. `/system_stats`
        // is not a route on this backend, so using it here made the header
        // permanently report "ComfyUI Offline" while the app was online.
        await api.getComfyUIStatus();
        setComfyuiStatus('connected');
      } catch {
        setComfyuiStatus('disconnected');
      }
    };

    const checkQueueCount = async () => {
      try {
        // Generation jobs are scoped to a project, so the queue badge counts
        // unfinished jobs across the projects the header can see.
        const projects = await api.listProjects();
        const perProject = await Promise.all(
          projects.map((project) => api.listGenerationJobs(project.id).catch(() => []))
        );
        const active = perProject
          .flat()
          .filter((job) => job.status === 'queued' || job.status === 'running');
        setQueueCount(active.length);
      } catch {
        // Ignore errors
      }
    };

    checkComfyuiStatus();
    checkQueueCount();

    const interval = setInterval(() => {
      checkComfyuiStatus();
      checkQueueCount();
    }, 30000);

    return () => clearInterval(interval);
  }, []);

  const handleProfileMenuOpen = (event: React.MouseEvent<HTMLElement>) => {
    setAnchorEl(event.currentTarget);
  };

  const handleProfileMenuClose = () => {
    setAnchorEl(null);
  };

  const handleLogout = () => {
    handleProfileMenuClose();
  };

  return (
    <AppBar
      position="fixed"
      sx={{
        bgcolor: '#ffffff',
        boxShadow: '0 2px 4px rgba(0, 0, 0, 0.05)',
        width: '100%',
        p: 0,
      }}
    >
      <Toolbar sx={{ justifyContent: 'space-between', minHeight: 64 }}>
        {/* Left side - Menu button and logo */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <IconButton
            color="inherit"
            aria-label="Open drawer"
            onClick={onMenuClick}
            sx={{
              mr: 1,
              display: { sm: 'none' },
            }}
          >
            <DashboardIcon />
          </IconButton>

          <Typography
            variant="h6"
            noWrap
            component="a"
            href="/dashboard"
            sx={{
              mr: 2,
              display: { xs: 'none', sm: 'flex' },
              fontFamily: 'monospace',
              fontWeight: 700,
              letterSpacing: '.1rem',
              color: 'inherit',
              textDecoration: 'none',
            }}
          >
            <span style={{ color: '#6366f1' }}>🎬</span>
            Local AI Video Studio
          </Typography>
        </Box>

        {/* Center - Project selector */}
        <Box sx={{ flexGrow: 1, display: 'flex', justifyContent: 'center', px: 2 }}>
          {projects.length > 0 ? (
            <Chip
              label={currentProject?.name || 'Select Project'}
              onClick={() => navigate('/projects')}
              sx={{
                cursor: 'pointer',
                fontWeight: 500,
                '&:hover': {
                  bgcolor: '#f1f5f9',
                },
              }}
            />
          ) : (
            <Chip
              label="No Projects"
              onClick={() => navigate('/projects')}
              sx={{
                cursor: 'pointer',
                fontWeight: 500,
                '&:hover': {
                  bgcolor: '#f1f5f9',
                },
              }}
            />
          )}
        </Box>

        {/* Right side - Status and profile */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
          {/* ComfyUI Status */}
          <Chip
            label={comfyuiStatus === 'connected' ? 'ComfyUI' : 'ComfyUI Offline'}
            color={comfyuiStatus === 'connected' ? 'success' : 'error'}
            size="small"
            sx={{ fontWeight: 500 }}
          />

          {/* Queue Count */}
          {queueCount > 0 && (
            <Chip
              label={`${queueCount} Queued`}
              color="primary"
              size="small"
              sx={{ fontWeight: 500 }}
            />
          )}

          {/* Profile */}
          <IconButton
            size="large"
            edge="end"
            color="inherit"
            onClick={handleProfileMenuOpen}
            sx={{ p: 0.5 }}
          >
            <Avatar sx={{ width: 32, height: 32, bgcolor: '#6366f1' }}>
              <AccountIcon />
            </Avatar>
          </IconButton>

          <Menu
            anchorEl={anchorEl}
            open={Boolean(anchorEl)}
            onClose={handleProfileMenuClose}
            PaperProps={{
              elevation: 0,
              sx: {
                overflow: 'visible',
                filter: 'drop-shadow(0px 2px 8px rgba(0, 0, 0, 0.32))',
                mt: 1.5,
              },
            }}
            transformOrigin={{ horizontal: 'right', vertical: 'top' }}
            anchorOrigin={{ horizontal: 'right', vertical: 'bottom' }}
          >
            <MenuItem onClick={() => { handleProfileMenuClose(); navigate('/settings'); }}>
              <ListItemIcon>
                <SettingsIcon fontSize="small" />
              </ListItemIcon>
              Settings
            </MenuItem>
            <Divider />
            <MenuItem onClick={handleLogout}>
              <ListItemIcon>
                <LogoutIcon fontSize="small" />
              </ListItemIcon>
              Logout
            </MenuItem>
          </Menu>
        </Box>
      </Toolbar>
    </AppBar>
  );
};
