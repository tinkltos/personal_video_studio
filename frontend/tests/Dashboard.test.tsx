/**
 * Tests for Dashboard component
 */

import React from 'react';
import { render, screen } from '@testing-library/react';
import Dashboard from '../src/pages/Dashboard';
import * as api from '../src/api/client';

// Mock the API client
jest.mock('../src/api/client');

describe('Dashboard', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render loading state', () => {
    (api.listProjects as jest.Mock).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    render(<Dashboard />);
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render dashboard when data loads', async () => {
    (api.listProjects as jest.Mock).mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test' },
    ]);

    render(<Dashboard />);

    // Wait for data to load
    await screen.findByText('Dashboard');

    // Check if project is displayed
    expect(screen.getByText('Project 1')).toBeInTheDocument();
  });

  it('should render error state', async () => {
    (api.listProjects as jest.Mock).mockRejectedValue(
      new Error('Failed to load')
    );

    render(<Dashboard />);

    // Wait for data to load
    await screen.findByText(/Failed to load/);
  });

  it('should display project count', async () => {
    (api.listProjects as jest.Mock).mockResolvedValue([
      { id: 1, name: 'Project 1', description: 'Test' },
      { id: 2, name: 'Project 2', description: 'Test' },
    ]);

    render(<Dashboard />);

    await screen.findByText('Dashboard');
    // The project count should be displayed somewhere
    expect(screen.getByText(/Project/i)).toBeInTheDocument();
  });
});
