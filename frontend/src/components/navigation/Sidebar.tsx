import { useEffect, useState } from 'react';
import {
  Box,
  Container,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Tooltip,
  Link as MuiLink,
} from '@mui/material';
import {
  Dashboard,
  FolderOpen,
  PlayCircleOutline,
  Settings as SettingsIcon,
} from '@mui/icons-material';
import { useLocation, useNavigate } from 'react-router-dom';
import { COLORS, SPACING, BORDER_RADIUS } from '@/theme';

export type NavGroup = 'WORKSPACE' | 'PRODUCTION' | 'GENERATION' | 'SYSTEM';

export const NAV_GROUPS: NavGroup[] = ['WORKSPACE', 'PRODUCTION', 'GENERATION', 'SYSTEM'];

export const NAV_ITEMS: Record<NavGroup, { label: string; to: string; icon: React.ComponentType }> = {
  WORKSPACE: { label: 'Workspace', to: '/dashboard', icon: Dashboard },
  PRODUCTION: { label: 'Production', to: '/scenes', icon: FolderOpen },
  GENERATION: { label: 'Generation', to: '/generation-queue', icon: PlayCircleOutline },
  SYSTEM: { label: 'System', to: '/comfyui-status', icon: SettingsIcon },
};

export interface SidebarProps {
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  currentPath: string;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isCollapsed,
  setIsCollapsed,
  currentPath,
}) => {
  const location = useLocation();
  const navigate = useNavigate();

  const handleRouteClick = (path: string) => {
    navigate(path);
    setIsCollapsed(false);
  };

  useEffect(() => {
    // Update collapsed state based on path when not collapsed
    const updateCollapsedState = () => {
      if (!isCollapsed) {
        const path = location.pathname;
        const navPath = NAV_ITEMS['WORKSPACE'].to;
        if (path === navPath) {
          setIsCollapsed(false);
        }
      }
    };
    updateCollapsedState();
  }, [isCollapsed, location.pathname, navigate]);

  return (
    <Container maxWidth="lg" sx={{ pt: 2, pb: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Box>
          <Tooltip title="Local AI Video Studio">
            <MuiLink
              component="div"
              sx={{
                textDecoration: 'none',
                color: COLORS.neutral[700],
                '&:hover': { color: COLORS.purple[600] },
              }}
            >
              <span sx={{ fontWeight: 600, fontSize: '1rem' }}>Local AI Video Studio</span>
            </MuiLink>
          </Tooltip>
        </Box>
        <Box sx={{ mr: 1 }}>
          <Tooltip title="Toggle navigation">
            <MenuIcon
              fontSize="inherit"
              sx={{ color: COLORS.neutral[500], cursor: 'pointer' }}
              onClick={() => setIsCollapsed((prev) => !prev)}
            />
          </Tooltip>
        </Box>
      </Box>

      <Box sx={{ mt: 2 }}>
        <List component="nav" aria-label="Main navigation">
          {NAV_GROUPS.map((group) => {
            const item = NAV_ITEMS[group];
            const isActive = currentPath === item.to;

            return (
              <ListItem
                key={group}
                button
                component={MuiLink}
                to={item.to}
                selected={isActive}
                sx={{
                  my: 1,
                  px: 2,
                  borderRadius: BORDER_RADIUS.md,
                  bgcolor: isActive ? COLORS.purple[50] : 'transparent',
                  '& .MuiListItem-text': {
                    color: isActive ? COLORS.purple[600] : COLORS.neutral[700],
                  },
                  '&:hover': {
                    bgcolor: COLORS.neutral[100],
                  },
                }}
              >
                <ListItemIcon sx={{ minWidth: 24, color: isActive ? COLORS.purple[600] : COLORS.neutral[500] }}>
                  {item.icon}
                </ListItemIcon>
                <ListItemText primary={item.label} sx={{ color: isActive ? COLORS.purple[600] : COLORS.neutral[700] }} />
                {isCollapsed && (
                  <Tooltip title={item.label} sx={{ m: 1 }}>
                    <span sx={{ fontSize: 0.75, color: COLORS.neutral[400] }}>&nbsp;</span>
                  </Tooltip>
                )}
              </ListItem>
            );
          })}
        </List>
      </Box>
    </Container>
  );
};
