/**
 * Tests for Projects component
 */

import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import Projects from '../src/pages/Projects';
import { vi } from 'vitest';

// Mock the API client properly for Vitest
vi.mock('../src/api/client', () => ({
  api: {
    listProjects: vi.fn(),
    createProject: vi.fn(),
    updateProject: vi.fn(),
    deleteProject: vi.fn(),
  },
}));

// Import mocked api
import { api } from '../src/api/client';

// Wrapper component with BrowserRouter
function Wrapper({ children }: { children: React.ReactNode }) {
  return <BrowserRouter>{children}</BrowserRouter>;
}

describe('Projects', () => {
  let mockListProjects: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.clearAllMocks();
    mockListProjects = vi.fn();
    
    // Setup mocks
    (api.listProjects as ReturnType<typeof vi.fn>).mockImplementation(mockListProjects);
  });

  it('should render loading state', () => {
    mockListProjects.mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    render(<Projects />, { wrapper: Wrapper });
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    mockListProjects.mockRejectedValue(
      new Error('Failed to load projects')
    );

    render(<Projects />, { wrapper: Wrapper });

    // Wait for data to load (should fail)
    await waitFor(() => {
      expect(screen.getByText(/Failed to load projects/)).toBeInTheDocument();
    });
  });

  it('should render projects list when data loads', async () => {
    mockListProjects.mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test project 1' },
      { id: 2, name: 'Project 2', description: 'Test project 2' },
    ]);

    render(<Projects />, { wrapper: Wrapper });

    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('Projects')).toBeInTheDocument();
    });

    // Check projects are displayed
    expect(screen.getByText('Project 1')).toBeInTheDocument();
    expect(screen.getByText('Project 2')).toBeInTheDocument();
  });

  it('should have New Project button', async () => {
    mockListProjects.mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test project 1' },
    ]);

    render(<Projects />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Projects')).toBeInTheDocument();
    });

    const newProjectButton = screen.getByRole('button', {
      name: /new project/i,
    });
    expect(newProjectButton).toBeInTheDocument();
    expect(newProjectButton).toBeEnabled();
  });
});
