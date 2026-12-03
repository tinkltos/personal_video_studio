/**
 * Application Shell - Responsive layout with sidebar + main content
 * 
 * Features:
 * - Responsive container with sidebar + main content area
 * - Sidebar collapsible state management
 * - Main content area that adapts to sidebar width
 * - Responsive behavior (sidebar drawer on mobile/tablet)
 * - Integration with GlobalHeader and Sidebar components
 */

import * as React from 'react';
import { Box, CssBaseline, AppBar, Toolbar, Drawer, DrawerProps, styled } from '@mui/material';
import { useState, useEffect } from 'react';
import { useTheme } from '@mui/material/styles';

import { GlobalHeader } from '../header/GlobalHeader';
import { Sidebar, SidebarProps } from '../navigation/Sidebar';
import { NAV_ITEMS, ALL_NAV_ITEMS, getNavItemByPath, getActiveGroupForPath } from '../../config/navigation';

const DRAWER_WIDTH = 240;
const DRAWER_WIDTH_COLLAPSED = 64;

const MainContent = styled('main', { shouldForwardProp: (prop) => prop !== 'open' && prop !== 'drawerWidth' })(
  ({ theme, open, drawerWidth }: { theme: any; open: boolean; drawerWidth: number }) => ({
    flexGrow: 1,
    padding: theme.spacing(3),
    transition: theme.transitions.create('margin', {
      easing: theme.transitions.easing.sharp,
      duration: theme.transitions.duration.leavingScreen,
    }),
    marginLeft: open ? drawerWidth : 0,
    [theme.breakpoints.down('sm')]: {
      marginLeft: 0,
    },
  })
);

export type AppShellProps = {
  children: React.ReactNode;
};

export const useSidebarCollapsed = (): { isCollapsed: boolean; setIsCollapsed: (value: boolean) => void } => {
  const [isCollapsed, setIsCollapsed] = React.useState<boolean>(() => {
    // Check localStorage for saved preference
    const saved = localStorage.getItem('sidebar_collapsed');
    if (saved !== null) {
      return saved === 'true';
    }
    // Check for reduced motion preference
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    return prefersReducedMotion;
  });

  // Save preference to localStorage
  useEffect(() => {
    localStorage.setItem('sidebar_collapsed', String(isCollapsed));
  }, [isCollapsed]);

  return { isCollapsed, setIsCollapsed };
};

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const { isCollapsed, setIsCollapsed } = useSidebarCollapsed();
  const theme = useTheme();
  const [mobileOpen, setMobileOpen] = React.useState(false);

  const drawerWidth = isCollapsed ? DRAWER_WIDTH_COLLAPSED : DRAWER_WIDTH;

  const handleDrawerToggle = () => {
    setMobileOpen((prevState) => !prevState);
  };

  const sidebarProps: SidebarProps = {
    isCollapsed,
    setIsCollapsed,
    currentPath: window.location.pathname,
  };

  const drawer = (
    <Box
      sx={{
        width: drawerWidth,
        flexShrink: 0,
        '& .MuiDrawer-paper': {
          width: drawerWidth,
          boxSizing: 'border-box',
          borderRight: '1px solid #e2e8f0',
          bgcolor: '#ffffff',
        },
      }}
    >
      <Sidebar {...sidebarProps} />
    </Box>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: '#f8fafc' }}>
      <CssBaseline />
      
      {/* Global Header */}
      <GlobalHeader
        onMenuClick={handleDrawerToggle}
        isSidebarCollapsed={isCollapsed}
      />

      {/* Sidebar - Desktop */}
      <Box
        component="nav"
        sx={{
          width: { sm: drawerWidth },
          flexShrink: { sm: 0 },
        }}
        aria-label="navigation"
      >
        {/* Hidden on mobile, shown via drawer */}
        <Box sx={{ display: { sm: 'block', xs: 'none' } }}>
          <Drawer
            variant="permanent"
            sx={{
              display: { sm: 'block' },
              '& .MuiDrawer-paper': {
                boxSizing: 'border-box',
                width: drawerWidth,
                borderRight: '1px solid #e2e8f0',
                bgcolor: '#ffffff',
              },
            }}
            open
            PaperProps={{
              sx: {
                width: drawerWidth,
                boxSizing: 'border-box',
              },
            }}
          >
            <Sidebar {...sidebarProps} />
          </Drawer>
        </Box>

        {/* Mobile Drawer */}
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={handleDrawerToggle}
          ModalProps={{
            keepMounted: true,
          }}
          sx={{
            display: { xs: 'block', sm: 'none' },
            '& .MuiDrawer-paper': {
              boxSizing: 'border-box',
              width: drawerWidth,
              borderRight: '1px solid #e2e8f0',
              bgcolor: '#ffffff',
            },
          }}
        >
          <Sidebar {...sidebarProps} />
        </Drawer>
      </Box>

      {/* Main Content */}
      <MainContent
        open={!isCollapsed}
        drawerWidth={drawerWidth}
        sx={{
          bgcolor: '#f8fafc',
          minHeight: 'calc(100vh - 64px)',
        }}
      >
        {children}
      </MainContent>
    </Box>
  );
};
