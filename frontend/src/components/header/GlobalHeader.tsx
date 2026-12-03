/**
 * GlobalHeader Component
 * 
 * Extract header from AppShell with:
 - Global project selector (from ProjectContext)
 - Current page title
 - ComfyUI status indicator
 - Generation queue count
 - Proper MUI styling with design tokens
 */

import * as React from 'react';
import { Box, AppBar, Toolbar, IconButton, Avatar, Typography, Chip } from '@mui/material';
import { useTheme } from '@mui/material/styles';
import { useProject, ProjectContextValue } from '../../context/ProjectContext';
import { Project } from '../../types';
import { AiFillHome as HomeIcon, Person as UserIcon, Info as InfoIcon, RefreshCcw as RefreshIcon } from '@mui/icons-material';
import { Loader3 as LoadingIcon, XCircle as CloseIcon, CheckCircle as CheckIcon } from '@mui/icons-material';

export interface GlobalHeaderProps {
  title: string;
  showProjectSelector?: boolean;
  showComfyUIStatus?: boolean;
  showGenerationQueue?: boolean;
}

export const GlobalHeader: React.FC<GlobalHeaderProps> = ({
  title,
  showProjectSelector = true,
  showComfyUIStatus = true,
  showGenerationQueue = true,
}) => {
  const theme = useTheme();
  const { currentProject, setCurrentProject, hasActiveProject, projectCount } = useProject();

  // Header background and styling
  const appBarStyle = {
    bgcolor: theme.palette.background.paper,
    boxShadow: theme.shadows[1],
  };

  const titleStyle = {
    color: theme.palette.text.primary,
    fontWeight: 600,
  };

  const textSecondaryStyle = {
    color: theme.palette.text.secondary,
  };

  return (
    <Box sx={{ flexShrink: 0 }}>
      <AppBar position="fixed" style={appBarStyle} sx={{ marginBottom: 1 }}>
        <Toolbar>
          {/* Left side: Project selector and title */}
          <Box sx={{ flexGrow: 1, display: 'flex', alignItems: 'center', mr: 2 }}>
            {showProjectSelector && hasActiveProject && currentProject ? (
              <Box sx={{ mr: 2 }}>
                <Typography variant='h6' sx={{ mr: 1 }}>
                  {currentProject.name}
                </Typography>
                <Chip
                  label="Project"
                  icon={<UserIcon fontSize='small' />}
                  style={{ bgcolor: theme.palette.action.hover }}
                />
              </Box>
            ) : (
              <IconButton
                aria-label="Create or select project"
                onClick: undefined
                sx={{
                  p: 1,
                  borderRadius: '4px',
                  '&:hover': { backgroundColor: theme.palette.action.hover },
                }}
              >
                <UserIcon sx={{ fontSize: 20 }} />
              </IconButton>
            )}

            <Typography variant='h6' style={titleStyle}>
              {title}
            </Typography>
          </Box>

          {/* Right side: Status indicators */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            {showComfyUIStatus && (
              <Box sx={{ p: 1, borderRadius: '4px' }}>
                <InfoIcon sx={{ fontSize: 16, color: theme.palette.info.main }} />
                <Typography variant='caption' sx={textSecondaryStyle}>
                  ComfyUI Ready
                </Typography>
              </Box>
            )}

            {showGenerationQueue && projectCount > 0 && (
              <Box sx={{ p: 1, borderRadius: '4px', bgcolor: theme.palette.primary.main, color: '#ffffff' }}>
                <Typography variant='caption' sx={textSecondaryStyle}>
                  {projectCount} queued
                </Typography>
              </Box>
            )}

            {/* Theme toggle / user menu */}
            <IconButton
              aria-label="Open settings"
              sx={{
                p: 1,
                borderRadius: '4px',
                '&:hover': { backgroundColor: theme.palette.action.hover },
              }}
            >
              <RefreshIcon sx={{ fontSize: 20 }} />
            </IconButton>
          </Box>
        </Toolbar>
      </AppBar>
    </Box>
  );
};