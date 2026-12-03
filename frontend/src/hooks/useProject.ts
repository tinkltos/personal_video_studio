/**
 * Custom hook for project context
 * 
 * Provides easy access to project state from anywhere in the application.
 * Handles the case where the context is not available gracefully.
 */

import { useContext } from 'react';
import { ProjectContext, ProjectContextValue } from '../context/ProjectContext';
import type { Project } from '../types';

export interface UseProjectReturn extends ProjectContextValue {}

/**
 * Safe hook that returns null instead of throwing
 * Useful for components that may or may not be wrapped in the provider
 */
export const useProjectSafe = (): {
  currentProject: Project | null | undefined;
  setCurrentProject: (project: Project | null | undefined) => void;
  hasActiveProject: boolean;
  projects: Project[];
  fetchProjects: () => Promise<void>;
} => {
  try {
    const context = useContext(ProjectContext);
    if (!context) {
      return {
        currentProject: null,
        setCurrentProject: () => {},
        hasActiveProject: false,
        projects: [],
        fetchProjects: async () => {},
      };
    }
    return {
      currentProject: context.currentProject ?? null,
      setCurrentProject: context.setCurrentProject,
      hasActiveProject: context.hasActiveProject,
      projects: context.projects,
      fetchProjects: context.fetchProjects,
    };
  } catch {
    return {
      currentProject: null,
      setCurrentProject: () => {},
      hasActiveProject: false,
      projects: [],
      fetchProjects: async () => {},
    };
  }
};

/**
 * Convenience hook that wraps useProjectHook
 * Preferred for components within ProjectContextProvider
 */
export const useProject = (): UseProjectReturn => {
  const context = useContext(ProjectContext);

  if (!context) {
    throw new Error(
      'useProject must be used within a ProjectContextProvider. ' +
        'Ensure your app wraps components with <ProjectContextProvider>.'
    );
  }

  return context;
};