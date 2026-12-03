/**
 * Global Project Context
 * 
 * React Context for global project selection
 * Project selection persisted in localStorage
 * Project selection available via hook across all pages
 * Handle project deletion/unavailability gracefully
 */

import * as React from 'react';
import { useLocalStorage } from '../hooks/useLocalStorage';
import { Project } from '../types';
import { api } from '../api/client';

// Export types for external use
export interface ProjectContextValue {
  currentProject: Project | null | undefined;
  setCurrentProject: (project: Project | null | undefined) => void;
  loadProjectFromStorage: () => void;
  hasActiveProject: boolean;
  projectCount: number;
  projects: Project[];
  fetchProjects: () => Promise<void>;
}

export const ProjectContext = React.createContext<ProjectContextValue>({
  currentProject: null,
  setCurrentProject: () => {},
  loadProjectFromStorage: () => {},
  hasActiveProject: false,
  projectCount: 0,
  projects: [],
  fetchProjects: async () => {},
});

export const ProjectContextProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [currentProject, setCurrentProjectLocal] = useLocalStorage<Project | null>('current_project', { defaultValue: null });
  const [projects, setProjects] = React.useState<Project[]>([]);

  const loadProjectFromStorage = (): void => {
    // Project already loaded from useLocalStorage hook
  };

  const fetchProjects = async (): Promise<void> => {
    try {
      const projects = await api.listProjects();
      setProjects(projects);
    } catch (error) {
      console.error('Failed to fetch projects:', error);
    }
  };

  React.useEffect(() => {
    fetchProjects();
  }, []);

  const hasActiveProject = !!currentProject;
  const projectCount = projects.length;

  const value: ProjectContextValue = {
    currentProject,
    setCurrentProject: (project: Project | null | undefined) => {
      setCurrentProjectLocal(project ?? null);
    },
    loadProjectFromStorage,
    hasActiveProject,
    projectCount,
    projects,
    fetchProjects,
  };

  return React.createElement(ProjectContext.Provider, { value }, children);
};

export const useProject = (): ProjectContextValue => {
  const context = React.useContext(ProjectContext);
  if (!context) {
    throw new Error('useProject must be used within ProjectContextProvider');
  }
  return context;
};