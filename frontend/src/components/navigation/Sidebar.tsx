import { useEffect, createElement } from 'react';
import {
  Box,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Tooltip,
} from '@mui/material';
import { Link as RouterLink } from 'react-router-dom';
import {
  Dashboard,
  FolderOpen,
  PlayCircleOutline,
  Settings as SettingsIcon,
  Menu as MenuIcon,
} from '@mui/icons-material';
import { useLocation, useNavigate } from 'react-router-dom';
import { COLORS, BORDER_RADIUS } from '../../theme';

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
    <Box sx={{ pt: 2, pb: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Box>
          <Tooltip title="Local AI Video Studio">
            <div
              style={{
                textDecoration: 'none',
                color: COLORS.neutral[700],
              }}
            >
              <span style={{ fontWeight: 600, fontSize: '1rem' }}>Local AI Video Studio</span>
            </div>
          </Tooltip>
        </Box>
        <Box sx={{ mr: 1 }}>
          <Tooltip title="Toggle navigation">
            <MenuIcon
              fontSize="inherit"
              sx={{ color: COLORS.neutral[500], cursor: 'pointer' }}
              onClick={() => setIsCollapsed(!isCollapsed)}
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
              <ListItemButton
                key={group}
                component={RouterLink}
                to={item.to}
                selected={!!isActive}
                onClick={() => handleRouteClick(item.to)}
                sx={{
                  my: 1,
                  px: 2,
                  borderRadius: BORDER_RADIUS.md,
                  bgcolor: isActive ? COLORS.purple[50] : 'transparent',
                  '& .MuiListItemText-root': {
                    color: isActive ? COLORS.purple[600] : COLORS.neutral[700],
                  },
                  '&:hover': {
                    bgcolor: COLORS.neutral[100],
                  },
                }}
              >
                <ListItemIcon sx={{ minWidth: 24, color: isActive ? COLORS.purple[600] : COLORS.neutral[500] }}>
                  {createElement(item.icon)}
                </ListItemIcon>
                <ListItemText primary={item.label} sx={{ color: isActive ? COLORS.purple[600] : COLORS.neutral[700] }} />
                {isCollapsed && (
                  <Tooltip title={item.label} sx={{ m: 1 }}>
                    <Box sx={{ fontSize: 0.75, color: COLORS.neutral[400] }}>&nbsp;</Box>
                  </Tooltip>
                )}
              </ListItemButton>
            );
          })}
        </List>
      </Box>
    </Box>
  );
};
