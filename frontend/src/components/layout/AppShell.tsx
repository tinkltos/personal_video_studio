/**
 * Application Shell - Responsive layout with sidebar + main content
 * 
 * Features:
 * - Responsive container with sidebar + main content area
 * - Sidebar collapsible state management
 * - Main content area that adapts to sidebar width
 * - Responsive behavior (sidebar drawer on mobile/tablet)
 */

import * as React from 'react';
import {
  Box,
  AppBar,
  Toolbar,
  IconButton,
  CssBaseline,
  Drawer,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Slide,
} from '@mui/material';
import {
  HomeIcon,
  MenuIcon,
  ArrowBackIcon,
} from '@mui/icons-material';
import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useTheme } from '@mui/material/styles';

import { getThemeOptions } from '../../theme';

export type NavItem = {
  key: string;
  label: string;
  icon: React.ComponentType<{ sx?: any }>;
  path: string;
};

export const NAV_ITEMS: NavItem[] = [
  { key: 'dashboard', label: 'Dashboard', icon: HomeIcon, path: '/dashboard' },
  { key: 'projects', label: 'Projects', icon: HomeIcon, path: '/projects' },
  { key: 'characters', label: 'Characters', icon: HomeIcon, path: '/characters' },
  { key: 'scenes', label: 'Scenes', icon: HomeIcon, path: '/scenes' },
  { key: 'storyboard', label: 'Storyboard', icon: HomeIcon, path: '/storyboard' },
  { key: 'generation-queue', label: 'Generation Queue', icon: HomeIcon, path: '/generation-queue' },
  { key: 'media-gallery', label: 'Media Gallery', icon: HomeIcon, path: '/media-gallery' },
  { key: 'reference-videos', label: 'Reference Videos', icon: HomeIcon, path: '/reference-videos' },
  { key: 'comfyui-status', label: 'ComfyUI Status', icon: HomeIcon, path: '/comfyui-status' },
  { key: 'generation-configuration', label: 'Generation Configuration', icon: HomeIcon, path: '/generation-configuration' },
];

export type SidebarCollapsedState = {
  isCollapsed: boolean;
  setIsCollapsed: (value: boolean) => void;
};

export const useSidebarCollapsed = (): SidebarCollapsedState => {
  const [isCollapsed, setIsCollapsed] = React.useState<boolean>(false);

  useEffect(() => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReducedMotion) {
      setIsCollapsed(true);
    }
  }, []);

  return { isCollapsed, setIsCollapsed };
};

export type AppShellProps = {
  children: React.ReactNode;
};

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const { isCollapsed, setIsCollapsed } = useSidebarCollapsed();
  const navigate = useNavigate();
  const location = useLocation();
  const theme = useTheme();

  const drawerWidth = isCollapsed ? 64 : 240;

  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        height: '100vh',
        width: '100%',
        bgcolor: '#f8fafc',
      }}
    >
      {/* Header */}
      <AppBar
        position="fixed"
        sx={{
          bgcolor: '#ffffff',
          boxShadow: '0 2px 4px rgba(0, 0, 0, 0.05)',
          width: '100%',
          p: 0,
        }}
      >
        <Toolbar sx={{ justifyContent: 'space-between' }}>
          {/* Sidebar toggle button - visible on mobile and when collapsed */}
          {isCollapsed || window.innerWidth < 768 && (
            <IconButton
              color="inherit"
              aria-label="Open sidebar"
              onClick={() => setIsCollapsed(!isCollapsed)}
              sx={{
                marginLeft: isCollapsed ? 0 : 2,
                [theme.breakpoints.down('sm')]: {
                  marginLeft: 2,
                },
              }}
            >
              <MenuIcon sx={{ fontSize: 24 }} />
            </IconButton>
          )}

          {/* App title */}
          <Box sx={{ flexGrow: 1, display: 'flex', alignItems: 'center' }}>
            <a
              href="/dashboard"
              style={{
                textDecoration: 'none',
                color: '#1e293b',
                fontWeight: 600,
                fontSize: '1.25rem',
                display: 'flex',
                alignItems: 'center',
                gap: 1,
              }}
            >
              <span style={{ color: '#6366f1' }}>🎬</span>
              Local AI Video Studio
            </a>
          </Box>

          {/* Profile/actions area */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            {/* Home link when sidebar is expanded */}
            {!isCollapsed && (
              <IconButton
                color="inherit"
                sx={{
                  p: 1,
                  borderRadius: '4px',
                  '&:hover': { backgroundColor: '#e2e8f0' },
                }}
                onClick={() => navigate('/dashboard')}
              >
                <HomeIcon sx={{ fontSize: 20 }} />
              </IconButton>
            )}
          </Box>
        </Toolbar>
      </AppBar>

      {/* Main content area */}
      <Box
        sx={{
          flex: 1,
          pt: 64,
          overflowX: 'hidden',
          width: '100%',
          bgcolor: '#f8fafc',
        }}
      >
        {/* Content wrapper with responsive padding */}
        <Box
          sx={{
            px: 2,
            [theme.breakpoints.up('md')]: {
              px: isCollapsed ? 2 : 4,
            },
          }}
        >
          {/* Sidebar */}
          <Drawer
            variant="persistent"
            type="left"
            sx={{
              width: drawerWidth,
              flexShrink: 0,
              bgcolor: '#ffffff',
              borderRight: '1px solid #cbd5e1',
              '& .MuiDrawer-paper': {
                width: drawerWidth,
                boxSizing: 'border-box',
              },
            }}
          >
            <Box sx={{ p: 1, px: 2 }}>
              <IconButton
                color="inherit"
                onClick={() => setIsCollapsed(!isCollapsed)}
                sx={{
                  margin: 1,
                  transform: isCollapsed ? 'rotate(180deg)' : 'rotate(0deg)',
                  transition: theme.transitions.create('transform'),
                }}
              >
                {isCollapsed ? <ArrowBackIcon sx={{ fontSize: 20 }} /> : <MenuIcon sx={{ fontSize: 20 }} />}
              </IconButton>

              <Box sx={{ pl: isCollapsed ? 0 : 4 }}>
                {NAV_ITEMS.map((item) => (
                  <List key={item.key} component="nav" sx={{ pt: 1, pb: 1 }}>
                    <ListItemButton
                      sx={{
                        px: isCollapsed ? 2 : 0,
                        py: 2,
                        borderRadius: '4px',
                        color: '#1e293b',
                        bgcolor: isCollapsed && item.path === location.pathname ? '#e2e8f0' : 'transparent',
                        display: isCollapsed ? 'flex' : 'block',
                        alignItems: isCollapsed ? 'center' : 'flex-start',
                        width: '100%',
                        '& .MuiListItem-text-primary': {
                          fontSize: isCollapsed ? 18 : undefined,
                        },
                      }}
                    >
                      <ListItemIcon sx={{ minWidth: isCollapsed ? 32 : 24 }}>
                        {item.icon}
                      </ListItemIcon>
                      <ListItemText primary={item.label} sx={{ sx: { fontWeight: isCollapsed ? 500 : undefined } }} />
                    </ListItemButton>
                  </List>
                ))}
              </Box>
            </Box>
          </Drawer>

          {/* Main content */}
          <Box sx={{ flexGrow: 1, overflow: 'auto' }}>
            {children}
          </Box>
        </Box>
      </Box>
    </Box>
  );
};
