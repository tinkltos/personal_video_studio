import {
  Box,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Typography,
  Tooltip,
  Divider,
} from '@mui/material';
import { Menu as MenuIcon } from '@mui/icons-material';
import { useLocation, useNavigate } from 'react-router-dom';
import { COLORS, BORDER_RADIUS, TRANSITIONS } from '../../theme';
import { NAV_GROUPS } from '../../config/navigation';
import { DRAWER_WIDTH, DRAWER_WIDTH_COLLAPSED } from '../layout/AppShell';

export interface SidebarProps {
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isCollapsed,
  setIsCollapsed,
}) => {
  const location = useLocation();
  const navigate = useNavigate();

  // Navigation never collapses by itself: clicking an item keeps the shell
  // geometry stable. Only the explicit toggle changes the state, which is
  // what prevented the sidebar/nav from jumping around while browsing.
  const handleRouteClick = (path: string) => {
    navigate(path);
  };

  const getGroupColor = (groupIndex: number): string => {
    const colors = ['#6366f1', '#8b5cf6', '#a855f7', '#d946ef'];
    return colors[groupIndex % colors.length];
  };

  // Locked width per state: labels truncate rather than wrapping or stretching.
  const width = isCollapsed ? DRAWER_WIDTH_COLLAPSED : DRAWER_WIDTH;

  return (
    <Box
      sx={{
        width,
        minWidth: width,
        maxWidth: width,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        // Horizontal padding is dropped when collapsed so the icons stay true
        // to the rail width instead of being pushed inward.
        py: 2,
        px: isCollapsed ? 1 : 2,
      }}
    >
      {/* App Logo/Title */}
      <Box sx={{ mb: 3, px: isCollapsed ? 0 : 1 }}>
        <Tooltip title="Local AI Video Studio">
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 1,
              minWidth: 0,
              cursor: 'pointer',
              color: COLORS.neutral[700],
              '&:hover': { color: COLORS.purple[600] },
            }}
          >
            <Box
              sx={{
                width: isCollapsed ? 32 : 40,
                height: isCollapsed ? 32 : 40,
                flexShrink: 0,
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
                noWrap
                sx={{
                  fontWeight: 600,
                  fontSize: '1rem',
                  lineHeight: 1.2,
                  minWidth: 0,
                }}
              >
                Local AI Video Studio
              </Typography>
            )}
          </Box>
        </Tooltip>
      </Box>

      {/* Toggle Button */}
      <Box sx={{ px: isCollapsed ? 0 : 1, mb: 2, display: 'flex' }}>
        <Tooltip title={isCollapsed ? 'Expand navigation' : 'Collapse navigation'}>
          <MenuIcon
            fontSize="small"
            sx={{
              color: COLORS.neutral[500],
              cursor: 'pointer',
              transform: isCollapsed ? 'rotate(180deg)' : 'rotate(0deg)',
              transition: TRANSITIONS.standard,
            }}
            onClick={() => setIsCollapsed(!isCollapsed)}
          />
        </Tooltip>
      </Box>

      {/* Navigation Groups - own scroll container, never moves the page */}
      <Box sx={{ flexGrow: 1, overflowY: 'auto', overflowX: 'hidden', minHeight: 0 }}>
        <List component="nav" aria-label="Main navigation" sx={{ pt: 0 }}>
          {NAV_GROUPS.map((group, groupIndex) => (
            <Box key={group.id} sx={{ mb: 2 }}>
              {/* Group Label */}
              {!isCollapsed && (
                <Box sx={{ px: 1, mb: 1 }}>
                  <Typography
                    variant="caption"
                    noWrap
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
                        // Even horizontal rhythm in both states.
                        mx: isCollapsed ? 0 : 1,
                        borderRadius: BORDER_RADIUS.sm,
                        // Fixed icon column so labels never shift between items.
                        pl: isCollapsed ? 1 : 2,
                        pr: isCollapsed ? 1 : 2,
                        minHeight: 40,
                        boxSizing: 'border-box',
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
                          // Labels truncate instead of wrapping or overflowing.
                          whiteSpace: 'nowrap',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                        },
                        '& .MuiListItemIcon-root': {
                          color: isActive ? groupColor : COLORS.neutral[500],
                          minWidth: 32,
                          flexShrink: 0,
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
                            noWrap: true,
                          }}
                        />
                      )}
                    </ListItem>
                  </Tooltip>
                );
              })}

              {/* Divider between groups (only when expanded) */}
              {!isCollapsed && groupIndex < NAV_GROUPS.length - 1 && (
                <Divider sx={{ my: 1.5, mx: 1 }} />
              )}
            </Box>
          ))}
        </List>
      </Box>

      {/* Footer */}
      <Box sx={{ pt: 2, px: isCollapsed ? 0 : 1, borderTop: `1px solid ${COLORS.neutral[200]}` }}>
        <Tooltip title="v1.0.0">
          <Typography
            variant="caption"
            noWrap
            sx={{
              color: COLORS.neutral[400],
              fontSize: '0.7rem',
              display: 'flex',
              alignItems: 'center',
              gap: 0.5,
              minWidth: 0,
              // Collapsed state reduces the footer to the version dot so it
              // does not overflow the narrow rail.
              '& > span': {
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              },
            }}
          >
            <Box component="span" sx={{ flexShrink: 0 }}>
              {isCollapsed ? 'v1' : 'Local AI Video Studio'}
            </Box>
            {!isCollapsed && <Box component="span">• Minimal Studio</Box>}
          </Typography>
        </Tooltip>
      </Box>
    </Box>
  );
};