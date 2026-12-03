import { useEffect, useState } from 'react';
import {
  Box,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Typography,
  Tooltip,
  Divider,
} from '@mui/material';
import { Menu as MenuIcon } from '@mui/icons-material';
import { useLocation, useNavigate } from 'react-router-dom';
import { COLORS, BORDER_RADIUS, TRANSITIONS } from '../../theme';
import { NAV_GROUPS, ALL_NAV_ITEMS, NavItem } from '../../config/navigation';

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
    if (!isCollapsed) {
      setIsCollapsed(true);
    }
  };

  useEffect(() => {
    // Update collapsed state based on path when not collapsed
    const updateCollapsedState = () => {
      if (!isCollapsed) {
        const path = location.pathname;
        const navPath = '/dashboard';
        if (path === navPath) {
          setIsCollapsed(false);
        }
      }
    };
    updateCollapsedState();
  }, [isCollapsed, location.pathname, navigate, setIsCollapsed]);

  const getGroupColor = (groupIndex: number): string => {
    const colors = ['#6366f1', '#8b5cf6', '#a855f7', '#d946ef'];
    return colors[groupIndex % colors.length];
  };

  return (
    <Box sx={{ p: 2, height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* App Logo/Title */}
      <Box sx={{ mb: 3, px: isCollapsed ? 0 : 2 }}>
        <Tooltip title="Local AI Video Studio">
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 1,
              cursor: 'pointer',
              color: COLORS.neutral[700],
              '&:hover': { color: COLORS.purple[600] },
            }}
          >
            <Box
              sx={{
                width: isCollapsed ? 32 : 40,
                height: isCollapsed ? 32 : 40,
                bgcolor: COLORS.purple[600],
                borderRadius: BORDER_RADIUS.md,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
                fontSize: isCollapsed ? 18 : 22,
              }}
            >
              🎬
            </Box>
            {!isCollapsed && (
              <Typography
                variant="h6"
                sx={{
                  fontWeight: 600,
                  fontSize: '1rem',
                  lineHeight: 1.2,
                }}
              >
                Local AI Video Studio
              </Typography>
            )}
          </Box>
        </Tooltip>
      </Box>

      {/* Toggle Button */}
      <Box sx={{ px: 2, mb: 2 }}>
        <Tooltip title={isCollapsed ? 'Expand navigation' : 'Collapse navigation'}>
          <MenuIcon
            fontSize="small"
            sx={{
              color: COLORS.neutral[500],
              cursor: 'pointer',
              transform: isCollapsed ? 'rotate(180deg)' : 'rotate(0deg)',
              transition: TRANSITIONS.standard,
            }}
            onClick={() => setIsCollapsed((prev) => !prev)}
          />
        </Tooltip>
      </Box>

      {/* Navigation Groups */}
      <Box sx={{ flexGrow: 1, overflowY: 'auto' }}>
        <List component="nav" aria-label="Main navigation" sx={{ pt: 0 }}>
          {NAV_GROUPS.map((group, groupIndex) => (
            <Box key={group.id} sx={{ mb: 2 }}>
              {/* Group Label */}
              {!isCollapsed && (
                <Box sx={{ px: 2, mb: 1 }}>
                  <Typography
                    variant="caption"
                    sx={{
                      fontWeight: 600,
                      color: COLORS.neutral[500],
                      textTransform: 'uppercase',
                      letterSpacing: 0.5,
                      fontSize: '0.65rem',
                    }}
                  >
                    {group.label}
                  </Typography>
                </Box>
              )}

              {/* Group Items */}
              {group.items.map((item) => {
                const isActive = location.pathname === item.path;
                const groupColor = getGroupColor(groupIndex);

                return (
                  <Tooltip
                    key={item.key}
                    title={item.label}
                    placement={isCollapsed ? 'right' : 'right'}
                    arrow
                  >
                    <ListItem
                      button
                      onClick={() => handleRouteClick(item.path)}
                      selected={isActive}
                      sx={{
                        my: 0.5,
                        mx: 1,
                        borderRadius: BORDER_RADIUS.sm,
                        bgcolor: isActive ? `${groupColor}15` : 'transparent',
                        borderLeft: isCollapsed
                          ? `2px solid ${isActive ? groupColor : 'transparent'}`
                          : 'none',
                        transition: TRANSITIONS.short,
                        '&:hover': {
                          bgcolor: `${groupColor}10`,
                        },
                        '& .MuiListItemText-primary': {
                          color: isActive ? groupColor : COLORS.neutral[700],
                          fontWeight: isActive ? 600 : 400,
                        },
                        '& .MuiListItemIcon-root': {
                          color: isActive ? groupColor : COLORS.neutral[500],
                          minWidth: 32,
                        },
                      }}
                    >
                      <ListItemIcon sx={{ minWidth: 32, mr: isCollapsed ? 0 : 1 }}>
                        <item.icon />
                      </ListItemIcon>
                      {!isCollapsed && (
                        <ListItemText
                          primary={item.label}
                          primaryTypographyProps={{
                            fontSize: '0.875rem',
                          }}
                        />
                      )}
                    </ListItem>
                  </Tooltip>
                );
              })}

              {/* Divider between groups (only when expanded) */}
              {!isCollapsed && groupIndex < NAV_GROUPS.length - 1 && (
                <Divider sx={{ my: 1.5, mx: 2 }} />
              )}
            </Box>
          ))}
        </List>
      </Box>

      {/* Footer */}
      <Box sx={{ pt: 2, px: 2, borderTop: `1px solid ${COLORS.neutral[200]}` }}>
        <Tooltip title="v1.0.0">
          <Typography
            variant="caption"
            sx={{
              color: COLORS.neutral[400],
              fontSize: '0.7rem',
              display: 'flex',
              alignItems: 'center',
              gap: 0.5,
            }}
          >
            Local AI Video Studio
            {!isCollapsed && '• Minimal Studio'}
          </Typography>
        </Tooltip>
      </Box>
    </Box>
  );
};
