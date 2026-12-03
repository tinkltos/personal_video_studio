/**
 * Tests for Projects component
 */

import React from 'react';
import { render, screen } from '@testing-library/react';
import Projects from '../src/pages/Projects';
import * as api from '../src/api/client';

// Mock the API client
jest.mock('../src/api/client');

describe('Projects', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render loading state', () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce(
      new Promise(() => {}) // Never resolves
    );

    render(<Projects />);
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    (api.listProjects as jest.Mock).mockRejectedValueOnce(
      new Error('Failed to load projects')
    );

    render(<Projects />);

    // Wait for data to load (should fail)
    await screen.findByText(/Failed to load projects/);
  });

  it('should render projects list when data loads', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project 1' },
      { id: 2, name: 'Project 2', description: 'Test project 2' },
    ]);

    render(<Projects />);

    // Wait for data to load
    await screen.findByText('Dashboard'); // Wait for content to appear

    // Check projects are displayed
    expect(screen.getByText('Project 1')).toBeInTheDocument();
    expect(screen.getByText('Project 2')).toBeInTheDocument();
  });

  it('should have New Project button', () => {
    render(<Projects />);

    const newProjectButton = screen.getByRole('button', {
      name: /new project/i,
    });
    expect(newProjectButton).toBeInTheDocument();
    expect(newProjectButton).toBeEnabled();
  });
});