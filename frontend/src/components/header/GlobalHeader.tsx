import { Box, Container, Toolbar, Typography, Chip, Avatar, IconButton, List, ListItem, ListItemText, Drawer } from '@mui/material';
import { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { 
  Menu as DrawerMenu,
  Close as DrawerClose,
} from '@mui/icons-material';
import { COLORS, SPACING, BORDER_RADIUS } from '@/theme';

export interface GlobalHeaderProps {
  projectName: string;
  setProjectName: (name: string) => void;
  comfyUIStatus: import('@/types').ComfyUIStatus | null;
  queuedJobsCount: number;
  setQueuedJobsCount: (count: number) => void;
}

export const GlobalHeader: React.FC<GlobalHeaderProps> = ({
  projectName,
  setProjectName,
  comfyUIStatus,
  queuedJobsCount,
  setQueuedJobsCount,
}) => {
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: '/dashboard', label: 'Workspace' },
    { to: '/scenes', label: 'Production' },
    { to: '/generation-queue', label: 'Generation' },
    { to: '/comfyui-status', label: 'System' },
  ];

  return (
    <Container maxWidth="lg" sx={{ display: 'flex', height: 64, alignItems: 'center', padding: 0 }}>
      <Toolbar variant="light" disableGutters sx={{ padding: 0, height: '100%' }}>
        <Box sx={{ flexGrow: 1, display: 'flex', alignItems: 'center' }}>
          <Typography variant="h6" noWrap sx={{ mr: 2 }}>
            Local AI Video Studio
          </Typography>
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'center', mr: 2 }}>
          {/* Project selector */}
          <Typography variant="body1" color="text.primary" sx={{ mr: 2 }}>
            Project: 
          </Typography>
          <Chip
            label={projectName || 'No project'}
            variant="outlined"
            sx={{ mr: 1, fontSize: '0.875rem' }}
          />
          <IconButton
            size="small"
            aria-label="Select project"
            sx={{ p: 0 }}
          >
            <DrawerMenu fontSize="inherit" />
          </IconButton>
        </Box>

        {/* ComfyUI status indicator */}
        <Box sx={{ mr: 2, ml: 2 }}>
          <Chip
            label={comfyUIStatus?.connected ? 'ComfyUI Connected' : 'ComfyUI Disconnected'}
            sx={{
              color: comfyUIStatus?.connected ? 'success' : 'error',
              background: comfyUIStatus?.connected ? 'rgba(16, 185, 129, 0.1)' : 'rgba(239, 68, 68, 0.1)',
              fontSize: '0.75rem',
            }}
          />
        </Box>

        {/* Generation queue count */}
        <Chip
          label={`Queued: ${queuedJobsCount}`}
          sx={{
            color: queuedJobsCount > 0 ? 'warning' : 'text.secondary',
            background: queuedJobsCount > 0 ? 'rgba(245, 158, 11, 0.1)' : 'transparent',
            fontSize: '0.75rem',
            ml: 2,
          }}
        />

        {/* User menu / avatar */}
        <IconButton
          size="small"
          aria-label="User menu"
          sx={{ p: 0 }}
        >
          <Avatar>{projectName ? projectName[0] : 'A'}</Avatar>
        </IconButton>
      </Toolbar>

      {/* Mobile drawer */}
      <Drawer
        variant="persistent"
        open={mobileOpen}
        onClose={() => setMobileOpen(false)}
        sx={{ width: 240, px: 2, pb: 2 }}
      >
        <List component="nav" aria-label="Navigation drawer">
          {navItems.map((item) => (
            <ListItem
              key={item.to}
              button
              sx={{
                my: 1,
                borderRadius: BORDER_RADIUS.md,
                bgcolor: location.pathname === item.to ? COLORS.purple[50] : 'transparent',
              }}
            >
              <ListItemText primary={item.label} />
            </ListItem>
          ))}
        </List>
        <IconButton
          onClick={() => setMobileOpen(false)}
          sx={{ position: 'absolute', top: 20, right: 2 }}
        >
          <DrawerClose fontSize="large" />
        </IconButton>
      </Drawer>
    </Container>
  );
};
