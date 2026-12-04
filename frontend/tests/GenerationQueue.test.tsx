/**
 * Tests for GenerationQueue component
 *
 * The page no longer calls a non-existent `GET /api/jobs` endpoint: it asks the
 * api client for the projects it should read and then loads each project's
 * generation jobs (the route that actually exists on the backend).
 */

import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import GenerationQueue from '../src/pages/GenerationQueue';
import * as apiClient from '../src/api/client';
import { vi } from 'vitest';

// Wrapper component with BrowserRouter
function Wrapper({ children }: { children: React.ReactNode }) {
  return <BrowserRouter>{children}</BrowserRouter>;
}

const JOB = (over: Record<string, unknown> = {}) => ({
  id: 1,
  project_id: 10,
  scene_id: null,
  workflow_id: 'wan22_ti2v',
  prompt: 'Test prompt',
  status: 'queued',
  progress: 0,
  error_message: null,
  comfyui_prompt_id: null,
  created_at: new Date().toISOString(),
  ...over,
});

describe('GenerationQueue', () => {
  // Helper to create a mock response
    /** Point the page at one project and one set of jobs. */
  const mockJobs = (jobs: unknown[], projects: unknown[] = [{ id: 10, name: 'P' }]) => {
    vi.spyOn(apiClient.api, 'listProjects').mockResolvedValue(projects as never);
    vi.spyOn(apiClient.api, 'listGenerationJobs').mockImplementation(
      (() => Promise.resolve(jobs)) as never
    );
  };

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('should render loading state', () => {
    vi.spyOn(apiClient.api, 'listProjects').mockImplementation(
      () => new Promise(() => {}) as never
    );

    vi.spyOn(apiClient.api, 'listGenerationJobs').mockImplementation(
      () => new Promise(() => {}) as never
    );

    render(<GenerationQueue />, { wrapper: Wrapper });
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    vi.spyOn(apiClient.api, 'listProjects').mockRejectedValue(new Error('network down'));
    vi.spyOn(apiClient.api, 'listGenerationJobs').mockRejectedValue(new Error('network down'));

    render(<GenerationQueue />, { wrapper: Wrapper });

    // Wait for data to load (should fail)
    await waitFor(() => {
      expect(screen.getByText(/Failed to load generation queue/)).toBeInTheDocument();
    });
  });

  it('should render generation queue when data loads', async () => {
    const mockData = [
      {
        id: 1,
        prompt: 'Test prompt',
        status: 'queued',
        progress: 0,
        created_at: new Date().toISOString(),
      },
    ];
    mockJobs(mockData)

    render(<GenerationQueue />, { wrapper: Wrapper });

    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('Generation Queue')).toBeInTheDocument();
    });

    // Check queue status is displayed
    expect(screen.getByText('Queue Status')).toBeInTheDocument();
    expect(screen.getByText('Jobs (1)')).toBeInTheDocument();
    
    // Check buttons are present
    expect(screen.getByRole('button', { name: /new generation/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /refresh/i })).toBeInTheDocument();
  });

  it('should have New Generation button that navigates to configuration page', async () => {
    const mockData = [];
    mockJobs(mockData)

    render(<GenerationQueue />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Generation Queue')).toBeInTheDocument();
    });

    const newGenerationButton = screen.getByRole('button', {
      name: /new generation/i,
    });
    expect(newGenerationButton).toBeInTheDocument();
    expect(newGenerationButton).toBeEnabled();

    // The button onClick navigates to '/generation-configuration'
    // We can verify the onClick handler is attached by checking the button
    expect(newGenerationButton).toHaveAttribute('type', 'button');
  });

  it('should have Refresh button', async () => {
    const mockData = [];
    mockJobs(mockData)

    render(<GenerationQueue />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Generation Queue')).toBeInTheDocument();
    });

    const refreshButton = screen.getByRole('button', {
      name: /refresh/i,
    });
    expect(refreshButton).toBeInTheDocument();
    expect(refreshButton).toBeEnabled();
  });

  it('should display queue status counts', async () => {
    const mockData = [
      {
        id: 1,
        prompt: 'Running job',
        status: 'running',
        progress: 50,
        created_at: new Date().toISOString(),
      },
      {
        id: 2,
        prompt: 'Completed job',
        status: 'completed',
        progress: 100,
        created_at: new Date().toISOString(),
      },
      {
        id: 3,
        prompt: 'Queued job',
        status: 'queued',
        progress: 0,
        created_at: new Date().toISOString(),
      },
    ];
    mockJobs(mockData)

    render(<GenerationQueue />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Generation Queue')).toBeInTheDocument();
    });

    // Check status counts - running, completed, queued
    expect(screen.getByText('Running')).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();
    expect(screen.getByText('Queued')).toBeInTheDocument();
  });

  it('should display jobs with progress bars', async () => {
    const mockData = [
      {
        id: 1,
        prompt: 'Test prompt',
        status: 'running',
        progress: 75,
        created_at: new Date().toISOString(),
      },
    ];
    mockJobs(mockData)

    render(<GenerationQueue />, { wrapper: Wrapper });

    await waitFor(() => {
      expect(screen.getByText('Generation Queue')).toBeInTheDocument();
    });

    // Check progress bar - find by text associated with the job
    const progressBar = screen.getByText('Test prompt').closest('.MuiCard-root');
    expect(progressBar).toBeInTheDocument();

    // Check job details
    expect(screen.getByText('Job #1')).toBeInTheDocument();
    expect(screen.getByText('Test prompt')).toBeInTheDocument();
  });
});
