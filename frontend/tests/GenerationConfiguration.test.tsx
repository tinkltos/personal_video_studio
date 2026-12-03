/**
 * Tests for GenerationConfiguration component
 */

import React from 'react';
import { render, screen, userEvent } from '@testing-library/react';
import GenerationConfiguration from '../src/pages/GenerationConfiguration';
import * as api from '../src/api/client';

// Mock the API client
jest.mock('../src/api/client');

describe('GenerationConfiguration', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render loading state', () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce(
      new Promise(() => {}) // Never resolves
    );

    render(<GenerationConfiguration />);
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    (api.listProjects as jest.Mock).mockRejectedValueOnce(
      new Error('Failed to load projects')
    );

    render(<GenerationConfiguration />);

    // Wait for data to load (should fail)
    await screen.findByText(/Failed to load projects/);
  });

  it('should render generation configuration when projects load', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
      { id: 2, name: 'Project 2', description: 'Another project' },
    ]);

    render(<GenerationConfiguration />);

    // Wait for data to load
    await screen.findByText('Generation Configuration');

    // Check projects are displayed in grid
    expect(screen.getByText('Project 1')).toBeInTheDocument();
    expect(screen.getByText('Project 2')).toBeInTheDocument();
  });

  it('should select a project from the grid', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Click on the project to select it
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // The selected project state should be set
    // We can verify by checking the form appears
    expect(screen.getByText('Create Generation Job')).toBeInTheDocument();
  });

  it('should display prompt input field', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Prompt text field should be present
    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });
    expect(promptInput).toBeInTheDocument();
    expect(promptInput).toHaveAttribute('placeholder', 'Enter generation prompt...');
  });

  it('should update prompt input on change', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });

    await userEvent.type(promptInput, 'A beautiful sunset over the mountains');

    // State should be updated
    expect(screen.getByRole('textbox', {
      name: /prompt/i,
    })).toHaveValue('A beautiful sunset over the mountains');
  });

  it('should display workflow selector', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Workflow select should be present
    const workflowSelect = screen.getByRole('select', {
      name: /workflow/i,
    });
    expect(workflowSelect).toBeInTheDocument();

    // Should have default option
    expect(workflowSelect).toHaveOption('');
    expect(workflowSelect).toHaveOption('Default workflow for Project 1');
  });

  it('should enable Create Generation button when project and prompt are provided', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Select a project
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // Prompt input should now be enabled
    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });

    // Type a prompt
    await userEvent.type(promptInput, 'Test prompt');

    // Create Generation button should be enabled
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    expect(createButton).toBeEnabled();
  });

  it('should disable Create Generation button when no project selected', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Create Generation button should be disabled when no project selected
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    expect(createButton).toBeDisabled();
  });

  it('should handle Create Generation button click - success', async () => {
    // Mock createGenerationJob to resolve successfully
    (api.createGenerationJob as jest.Mock).mockResolvedValueOnce({
      id: 1,
      projectId: 1,
      workflowId: '',
      prompt: 'Test prompt',
      status: 'queued',
    });
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Select a project
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // Type a prompt
    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });
    await userEvent.type(promptInput, 'Test prompt');

    // Click Create Generation button
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    await userEvent.click(createButton);

    // Wait for success state - should show success alert
    await screen.findByText('Generation job created successfully!');

    // Form should be reset
    expect(screen.getByRole('textbox', {
      name: /prompt/i,
    })).toHaveValue('');

    // Dialog should show success state
    expect(screen.getByRole('alert', {
      severity: 'success',
    })).toBeInTheDocument();
  });

  it('should handle Create Generation button click - error', async () => {
    // Mock createGenerationJob to reject
    (api.createGenerationJob as jest.Mock).mockRejectedValueOnce(
      new Error('Failed to create generation job')
    );
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Select a project
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // Type a prompt
    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });
    await userEvent.type(promptInput, 'Test prompt');

    // Click Create Generation button
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    await userEvent.click(createButton);

    // Wait for error state
    await screen.findByText('Failed to create generation job. Please try again.');

    // Error alert should be displayed
    expect(screen.getByRole('alert', {
      severity: 'error',
    })).toBeInTheDocument();
  });

  it('should handle empty prompt - no action', async () => {
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Select a project
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // Click Create without entering a prompt - should do nothing
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    await userEvent.click(createButton);

    // Should remain on the form (not navigate away)
    expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
  });

  it('should display success state with Create Another and Go Back buttons', async () => {
    // Mock createGenerationJob to resolve successfully
    (api.createGenerationJob as jest.Mock).mockResolvedValueOnce({
      id: 1,
      projectId: 1,
      workflowId: '',
      prompt: 'Test prompt',
      status: 'queued',
    });
    (api.listProjects as jest.Mock).mockResolvedValueOnce([
      { id: 1, name: 'Project 1', description: 'Test project' },
    ]);

    render(<GenerationConfiguration />);

    await screen.findByText('Generation Configuration');

    // Select a project
    const projectItem = screen.getByText('Project 1');
    await userEvent.click(projectItem);

    // Type a prompt
    const promptInput = screen.getByRole('textbox', {
      name: /prompt/i,
    });
    await userEvent.type(promptInput, 'Test prompt');

    // Click Create Generation button
    const createButton = screen.getByRole('button', {
      name: /create generation/i,
    });
    await userEvent.click(createButton);

    // Wait for success state
    await screen.findByText('Generation job created successfully!');

    // Click Create Another button
    const createAnotherButton = screen.getByRole('button', {
      name: /create another/i,
    });
    await userEvent.click(createAnotherButton);

    // Should be back on the configuration form
    expect(screen.getByText('Generation Configuration')).toBeInTheDocument();

    // Type another prompt and click Create Again
    await userEvent.type(promptInput, 'Another test prompt');
    await userEvent.click(createButton);

    // Wait for success again
    await screen.findByText('Generation job created successfully!');
  });
});