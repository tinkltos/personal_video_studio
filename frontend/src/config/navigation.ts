/**
 * Shared Navigation Configuration
 * 
 * Centralized navigation structure with groups.
 * Icons for each navigation item.
 * Route mappings.
 */

export type NavGroup = 'WORKSPACE' | 'PRODUCTION' | 'GENERATION' | 'SYSTEM';

export const NavGroupLabels: Record<NavGroup, string> = {
  WORKSPACE: 'Workspace',
  PRODUCTION: 'Production',
  GENERATION: 'Generation',
  SYSTEM: 'System',
};

export type NavItem = {
  key: string;
  label: string;
  icon: React.ComponentType<{ sx?: any }>;
  path: string;
  group?: NavGroup;
};

export const navigationItems: {
  [key in NavGroup]: Array<{
    key: string;
    label: string;
    icon: React.ComponentType<{ sx?: any }>;
    path: string;
  }>;
} = {
  WORKSPACE: [
    { key: 'dashboard', label: 'Dashboard', icon: require('@mui/icons-material/Home').default, path: '/dashboard' },
    { key: 'projects', label: 'Projects', icon: require('@mui/icons-material/Folders').default, path: '/projects' },
  ],
  PRODUCTION: [
    { key: 'characters', label: 'Characters', icon: require('@mui/icons-material/Person').default, path: '/characters' },
    { key: 'scenes', label: 'Scenes', icon: require('@mui/icons-material/Frame').default, path: '/scenes' },
    { key: 'storyboard', label: 'Storyboard', icon: require('@mui/icons-material/Story').default, path: '/storyboard' },
  ],
  GENERATION: [
    { key: 'generation-queue', label: 'Generation Queue', icon: require('@mui/icons-material/Queue').default, path: '/generation-queue' },
    { key: 'generation-configuration', label: 'Generation Configuration', icon: require('@mui/icons-material/Settings').default, path: '/generation-configuration' },
  ],
  SYSTEM: [
    { key: 'media-gallery', label: 'Media Gallery', icon: require('@mui/icons-material/Image').default, path: '/media-gallery' },
    { key: 'reference-videos', label: 'Reference Videos', icon: require('@mui/icons-material/VideoLibrary').default, path: '/reference-videos' },
    { key: 'comfyui-status', label: 'ComfyUI Status', icon: require('@mui/icons-material/Network').default, path: '/comfyui-status' },
  ],
};

// Flatten all navigation items for easy iteration
export const allNavItems = [
  ...navigationItems.WORKSPACE,
  ...navigationItems.PRODUCTION,
  ...navigationItems.GENERATION,
  ...navigationItems.SYSTEM,
];

// Export group definitions for grouping in UI
export const navGroups = [
  {
    key: 'WORKSPACE' as NavGroup,
    label: NavGroupLabels.WORKSPACE,
    items: navigationItems.WORKSPACE,
  },
  {
    key: 'PRODUCTION' as NavGroup,
    label: NavGroupLabels.PRODUCTION,
    items: navigationItems.PRODUCTION,
  },
  {
    key: 'GENERATION' as NavGroup,
    label: NavGroupLabels.GENERATION,
    items: navigationItems.GENERATION,
  },
  {
    key: 'SYSTEM' as NavGroup,
    label: NavGroupLabels.SYSTEM,
    items: navigationItems.SYSTEM,
  },
];