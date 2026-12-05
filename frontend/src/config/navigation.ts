/**
 * Navigation Configuration
 * 
 * Centralized navigation configuration with icons and groups
 */

import {
  Dashboard as DashboardIcon,
  FolderOpen as FolderOpenIcon,
  Person as PersonIcon,
  VideoLibrary as VideoLibraryIcon,
  PhotoLibrary as PhotoLibraryIcon,
  Assignment as AssignmentIcon,
  Queue as QueueIcon,
  Settings as SettingsIcon,
  Image as ImageIcon,
  WbSunny as WbSunnyIcon,
  SmartToy as SmartToyIcon,
} from '@mui/icons-material';

export type NavItem = {
  key: string;
  label: string;
  icon: React.ComponentType<{ sx?: any }>;
  path: string;
  groupId?: string;
};

export type NavGroup = {
  id: string;
  label: string;
  items: NavItem[];
};

export const NAV_GROUPS: NavGroup[] = [
  {
    id: 'workspace',
    label: 'Workspace',
    items: [
      { key: 'dashboard', label: 'Dashboard', icon: DashboardIcon, path: '/dashboard', groupId: 'workspace' },
      { key: 'projects', label: 'Projects', icon: FolderOpenIcon, path: '/projects', groupId: 'workspace' },
    ],
  },
  {
    id: 'production',
    label: 'Production',
    items: [
      { key: 'characters', label: 'Characters', icon: PersonIcon, path: '/characters', groupId: 'production' },
      { key: 'reference-videos', label: 'Reference Videos', icon: VideoLibraryIcon, path: '/reference-videos', groupId: 'production' },
      { key: 'scenes', label: 'Scenes', icon: AssignmentIcon, path: '/scenes', groupId: 'production' },
      { key: 'storyboard', label: 'Storyboard', icon: PhotoLibraryIcon, path: '/storyboard', groupId: 'production' },
    ],
  },
  {
    id: 'generation',
    label: 'Generation',
    items: [
      { key: 'motion-transfer', label: 'Motion Transfer', icon: SmartToyIcon, path: '/motion-transfer', groupId: 'generation' },
      { key: 'generation-queue', label: 'Queue', icon: QueueIcon, path: '/generation-queue', groupId: 'generation' },
      { key: 'generation-configuration', label: 'Configuration', icon: SettingsIcon, path: '/generation-configuration', groupId: 'generation' },
      { key: 'media-gallery', label: 'Media Gallery', icon: ImageIcon, path: '/media-gallery', groupId: 'generation' },
    ],
  },
  {
    id: 'system',
    label: 'System',
    items: [
      { key: 'comfyui-status', label: 'ComfyUI Status', icon: WbSunnyIcon, path: '/comfyui-status', groupId: 'system' },
    ],
  },
];

// Flatten all nav items for easy lookup
export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((group) => group.items);

// Get nav item by path
export const getNavItemByPath = (path: string): NavItem | undefined => {
  return ALL_NAV_ITEMS.find((item) => item.path === path);
};

// Get active group for a path
export const getActiveGroupForPath = (path: string): NavGroup | undefined => {
  return NAV_GROUPS.find((group) =>
    group.items.some((item) => item.path === path)
  );
};
