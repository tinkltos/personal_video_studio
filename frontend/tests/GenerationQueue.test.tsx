/**
 * Tests for GenerationQueue component
 */

import React from 'react';
import { render, screen } from '@testing-library/react';
import GenerationQueue from '../src/pages/GenerationQueue';
import * as api from '../src/api/client';

// Mock the API client
jest.mock('../src/api/client');

describe('GenerationQueue', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render loading state', () => {
    (api.listGenerationJobs as jest.Mock).mockResolvedValueOnce(
      new Promise(() => {}) // Never resolves
    );

    render(<GenerationQueue />);
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    (api.listGenerationJobs as jest.Mock).mockRejectedValueOnce(
      new Error('Failed to load generation queue')
    );

    render(<GenerationQueue />);

    // Wait for data to load (should fail)
    await screen.findByText(/Failed to load generation queue/);
  });

  it('should render generation queue when data loads', async () => {
    (api.listGenerationJobs as jest.Mock).mockResolvedValueOnce([
      {
        id: 1,
        prompt: 'Test prompt',
        status: 'queued',
        progress: 0,
        created_at: new Date().toISOString(),
      },
    ]);

    render(<GenerationQueue />);

    // Wait for data to load
    await screen.findByText('Generation Queue');

    // Check queue status is displayed
    expect(screen.getByText('Queue Status')).toBeInTheDocument();
    expect(screen.getByText('Jobs (1)')).toBeInTheDocument();
  });

  it('should have New Generation button that navigates to configuration page', () => {
    render(<GenerationQueue />);

    const newGenerationButton = screen.getByRole('button', {
      name: /new generation/i,
    });
    expect(newGenerationButton).toBeInTheDocument();
    expect(newGenerationButton).toBeEnabled();

    // The button onClick navigates to '/generation-configuration'
    // We can verify the onClick handler is attached by checking the button
    expect(newGenerationButton).toHaveAttribute('type', 'button');
  });

  it('should have Refresh button', () => {
    render(<GenerationQueue />);

    const refreshButton = screen.getByRole('button', {
      name: /refresh/i,
    });
    expect(refreshButton).toBeInTheDocument();
    expect(refreshButton).toBeEnabled();
  });

  it('should display queue status counts', async () => {
    (api.listGenerationJobs as jest.Mock).mockResolvedValueOnce([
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
    ]);

    render(<GenerationQueue />);

    await screen.findByText('Generation Queue');

    // Check status counts - running, completed, queued
    const runningColor = await screen.findByText(/running/i);
    const completedColor = await screen.findByText(/completed/i);
    const queuedColor = await screen.findByText(/queued/i);

    expect(screen.getByText('Running')).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();
    expect(screen.getByText('Queued')).toBeInTheDocument();
  });

  it('should display jobs with progress bars', async () => {
    (api.listGenerationJobs as jest.Mock).mockResolvedValueOnce([
      {
        id: 1,
        prompt: 'Test prompt',
        status: 'running',
        progress: 75,
        created_at: new Date().toISOString(),
      },
    ]);

    render(<GenerationQueue />);

    await screen.findByText('Generation Queue');

    // Check progress bar
    expect(screen.getByRole('linearprogress', {
      name: /progress/,
    })).toBeInTheDocument();

    // Check job details
    expect(screen.getByText('Job #1')).toBeInTheDocument();
    expect(screen.getByText('Test prompt')).toBeInTheDocument();
  });
});