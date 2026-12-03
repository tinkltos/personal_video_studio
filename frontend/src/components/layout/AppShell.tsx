/**
 * Application Shell - Responsive layout with sidebar + main content
 *
 * Features:
 * - Stable application shell that never overlaps the sidebar or the header
 * - Fixed sidebar width (expanded / collapsed) with a matching content offset
 * - Main content scrolls inside its own container, page never scrolls sideways
 * - Header and sidebar stay above the content and never cover each other
 * - Responsive behavior (sidebar drawer on mobile/tablet)
 * - Integration with GlobalHeader and Sidebar components
 */

import * as React from 'react';
import { Box, CssBaseline, Drawer, styled } from '@mui/material';
import { useEffect } from 'react';

import { GlobalHeader } from '../header/GlobalHeader';
import { Sidebar, SidebarProps } from '../navigation/Sidebar';

/** Expanded sidebar width. Kept constant so the header offset never drifts. */
export const DRAWER_WIDTH = 240;
/** Collapsed sidebar width. Content is offset by exactly this amount. */
export const DRAWER_WIDTH_COLLAPSED = 64;
/** Header height. Both the header and the content spacer use this value. */
export const HEADER_HEIGHT = 64;

const MainContent = styled('main', {
  shouldForwardProp: (prop) => prop !== 'open' && prop !== 'drawerWidth',
})(({ theme }: { theme: any }) => ({
  flexGrow: 1,
  // The content area owns the vertical scrolling; the shell itself stays still.
  minWidth: 0,
  minHeight: 0,
  overflowY: 'auto',
  overflowX: 'hidden',
  height: `calc(100vh - ${HEADER_HEIGHT}px)`,
  marginTop: HEADER_HEIGHT,
  boxSizing: 'border-box',
  padding: theme.spacing(3),
}));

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
  const [mobileOpen, setMobileOpen] = React.useState(false);

  const drawerWidth = isCollapsed ? DRAWER_WIDTH_COLLAPSED : DRAWER_WIDTH;

  const handleDrawerToggle = () => {
    setMobileOpen((prevState) => !prevState);
  };

  const sidebarProps: SidebarProps = {
    isCollapsed,
    setIsCollapsed,
  };

  // Close the temporary drawer when the viewport grows back into the desktop
  // layout, otherwise the drawer stays open on top of the permanent sidebar.
  useEffect(() => {
    const mql = window.matchMedia('(min-width: 600px)');
    const handleChange = (event: MediaQueryListEvent) => {
      if (event.matches) setMobileOpen(false);
    };
    if (mql.addEventListener) {
      mql.addEventListener('change', handleChange);
      return () => mql.removeEventListener('change', handleChange);
    }
    // Safari < 14 fallback
    mql.addListener(handleChange);
    return () => mql.removeListener(handleChange);
  }, []);

  const drawerPaperSx = {
    boxSizing: 'border-box',
    width: drawerWidth,
    height: `calc(100vh - ${HEADER_HEIGHT}px)`,
    top: HEADER_HEIGHT,
    borderRight: '1px solid #e2e8f0',
    bgcolor: '#ffffff',
    // The nav column is a separate scroll container from the page body.
    overflowY: 'auto',
    overflowX: 'hidden',
  };

  return (
    <Box
      sx={{
        display: 'flex',
        minHeight: '100vh',
        minWidth: 0,
        bgcolor: '#f8fafc',
        // The shell itself never scrolls: main content and sidebar do.
        overflow: 'hidden',
      }}
    >
      <CssBaseline />

      {/* Global Header - always above the sidebar, never covered by it */}
      <GlobalHeader onMenuClick={handleDrawerToggle} isSidebarCollapsed={isCollapsed} />

      {/* Sidebar - Desktop */}
      <Box
        component="nav"
        aria-label="navigation"
        sx={{
          width: { sm: drawerWidth },
          flexShrink: 0,
          minWidth: 0,
          mt: `${HEADER_HEIGHT}px`,
          height: `calc(100vh - ${HEADER_HEIGHT}px)`,
        }}
      >
        {/* Hidden on mobile, shown via drawer */}
        <Box sx={{ display: { sm: 'block', xs: 'none' }, height: '100%' }}>
          <Drawer
            variant="permanent"
            sx={{
              display: { sm: 'block' },
              '& .MuiDrawer-paper': drawerPaperSx,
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
              ...drawerPaperSx,
              top: 0,
              height: '100vh',
            },
          }}
        >
          <Sidebar {...sidebarProps} />
        </Drawer>
      </Box>

      {/* Main Content */}
      <MainContent
        sx={{
          bgcolor: '#f8fafc',
          width: { sm: `calc(100% - ${drawerWidth}px)` },
        }}
      >
        {children}
      </MainContent>
    </Box>
  );
};