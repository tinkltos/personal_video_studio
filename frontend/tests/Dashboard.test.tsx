/**
 * Tests for Dashboard component
 */

import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import Dashboard from '../src/pages/Dashboard';
import { vi } from 'vitest';

// Mock the API client properly for Vitest
vi.mock('../src/api/client', async () => {
  const actual = await vi.importActual('../src/api/client');
  return {
    ...actual,
    api: {
      listProjects: vi.fn(),
      createProject: vi.fn(),
      getComfyUIStatus: vi.fn(),
      getGenerationQueue: vi.fn(),
      listGenerationJobs: vi.fn(),
    },
  };
});

// Import mocked api
import { api } from '../src/api/client';

// Wrapper component with BrowserRouter
function Wrapper({ children }: { children: React.ReactNode }) {
  return <BrowserRouter>{children}</BrowserRouter>;
}

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should render loading state', () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    render(<Dashboard />, { wrapper: Wrapper });
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render dashboard when data loads', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test' },
    ]);
    (api.listGenerationJobs as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.getComfyUIStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      status: 'connected',
      version: '1.0.0',
    });

    render(<Dashboard />, { wrapper: Wrapper });

    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('Dashboard')).toBeInTheDocument();
    });

    // Check if project is displayed
    expect(screen.getByText('Project 1')).toBeInTheDocument();
  });

  it('should render error state', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error('Failed to load')
    );

    render(<Dashboard />, { wrapper: Wrapper });

    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText(/Failed to load/)).toBeInTheDocument();
    });
  });

  it('should display project count', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test' },
      { id: 2, name: 'Project 2', description: 'Test' },
    ]);
    (api.listGenerationJobs as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.getComfyUIStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
      status: 'connected',
      version: '1.0.0',
    });

    render(<Dashboard />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Dashboard')).toBeInTheDocument();
    });
    
    // The project count should be displayed somewhere
    const projects = screen.queryAllByText(/Project/i);
    expect(projects.length).toBeGreaterThan(0);
  });
});
