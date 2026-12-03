/**
 * Tests for GenerationConfiguration component
 */

import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import GenerationConfiguration from '../src/pages/GenerationConfiguration';
import { vi } from 'vitest';
import * as apiModule from '../src/api/client';

// Mock the API client properly for Vitest
vi.mock('../src/api/client', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    api: {
      ...actual.api,
      listProjects: vi.fn(),
      listCharacters: vi.fn(),
      listScenes: vi.fn(),
      listWorkflows: vi.fn(),
      createGenerationJob: vi.fn(),
    },
  };
});

// Import mocked api
import { api } from '../src/api/client';

const renderWithRouter = (ui: React.ReactElement, initialEntries?: string[]) =>
  render(
    <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
  );

const PROJECTS = [
  { id: 1, name: 'Project 1', description: 'Test project' },
  { id: 2, name: 'Project 2', description: 'Another project' },
];

describe('GenerationConfiguration', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (api.listProjects as ReturnType<typeof vi.fn>).mockResolvedValue(PROJECTS);
    (api.listCharacters as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listScenes as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listWorkflows as ReturnType<typeof vi.fn>).mockResolvedValue([]);
  });

  it('should render loading state', () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithRouter(<GenerationConfiguration />);
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should render error state when API fails', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error('Failed to load projects')
    );

    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText(/Failed to load projects/)).toBeInTheDocument();
    });
  });

  it('should render generation configuration when projects load', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    // The project select shows the first project.
    expect(screen.getByText('Project 1')).toBeInTheDocument();
  });

  it('should let the project be changed', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    // MUI Selects don't expose an accessible name via label association alone;
    // query by the rendered display value then open the listbox.
    const projectSelect = screen
      .getAllByRole('combobox')
      .find((node) => node.textContent === 'Project 1') as HTMLElement;
    expect(projectSelect).toBeDefined();

    fireEvent.mouseDown(projectSelect);

    await waitFor(() => {
      expect(screen.getByRole('option', { name: 'Project 2' })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('option', { name: 'Project 2' }));

    await waitFor(() => {
      expect(api.listCharacters).toHaveBeenCalledWith(2);
    });
  });

  it('should display prompt and negative prompt fields with parameters', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    const prompt = screen.getByRole('textbox', { name: /^Prompt/i });
    expect(prompt).toBeInTheDocument();

    expect(
      screen.getByRole('textbox', { name: /Negative prompt/i })
    ).toBeInTheDocument();

    // Generation parameters are all exposed. Duration and FPS are the user-facing
    // clip-length controls; "Frame count" is derived and shown read-only in style.
    for (const label of [
      'Duration (seconds)',
      'FPS',
      'Frame count',
      'Width',
      'Height',
      'Steps',
      'CFG',
    ]) {
      expect(screen.getByLabelText(label)).toBeInTheDocument();
    }
  });

  it('should update prompt input on change', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    const promptInput = screen.getByRole('textbox', { name: /^Prompt/i });
    fireEvent.change(promptInput, { target: { value: 'A person walking' } });

    expect(promptInput).toHaveValue('A person walking');
  });

  it('should display the workflow selector defaulted to the Wan workflow', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    const workflowSelect = screen
      .getAllByRole('combobox')
      .find((node) => node.textContent?.includes('Wan 2.2 TI2V-5B')) as HTMLElement;
    expect(workflowSelect).toBeDefined();
  });

  it('should enable Submit Generation when a prompt is provided', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    const submitButton = screen.getByRole('button', { name: /Submit Generation/i });

    // Disabled without a prompt.
    expect(submitButton).toBeDisabled();

    const promptInput = screen.getByRole('textbox', { name: /^Prompt/i });
    fireEvent.change(promptInput, { target: { value: 'Test prompt' } });

    expect(submitButton).toBeEnabled();
  });

  it('should submit a job with the character, parameters and prompt', async () => {
    (api.listCharacters as ReturnType<typeof vi.fn>).mockResolvedValue([
      {
        id: 7,
        project_id: 1,
        name: 'Hero',
        description: null,
        appearance: null,
        reference_image_path: null,
        character_sheet_path: null,
        visual_style: null,
        traits: null,
        reference_photos: [
          {
            id: 1,
            character_id: 7,
            filename: 'hero.png',
            file_path: 'media/uploads/characters/hero.png',
            thumbnail_path: null,
            width: 512,
            height: 512,
            is_primary: true,
            position: 0,
            created_at: '2026-01-01T00:00:00Z',
          },
        ],
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      },
    ]);
    (api.createGenerationJob as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: 42,
      project_id: 1,
      scene_id: null,
      workflow_id: 'wan22_ti2v',
      prompt: 'Test prompt',
      status: 'running',
      progress: 0,
      error_message: null,
      comfyui_prompt_id: 'abc-123',
      created_at: '2026-01-01T00:00:00Z',
    });

    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Hero')).toBeInTheDocument();
    });

    // Select the character.
    fireEvent.click(screen.getByText('Hero'));

    const promptInput = screen.getByRole('textbox', { name: /^Prompt/i });
    fireEvent.change(promptInput, { target: { value: 'Test prompt' } });

    fireEvent.click(screen.getByRole('button', { name: /Submit Generation/i }));

    await waitFor(() => {
      expect(api.createGenerationJob).toHaveBeenCalledTimes(1);
    });

    const payload = (api.createGenerationJob as ReturnType<typeof vi.fn>).mock.calls[0][0];
    expect(payload).toMatchObject({
      projectId: 1,
      workflowId: 'wan22_ti2v',
      prompt: 'Test prompt',
      characterId: 7,
      width: 832,
      height: 480,
      length: 81,
      duration: 5,
      fps: 16,
      steps: 20,
      cfg: 5,
    });

    // The success banner and the snackbar both carry the text; assert on the Alert
    // banner specifically so the toast's transient text can't satisfy this.
    await waitFor(() => {
      expect(
        screen
          .getAllByRole('alert')
          .some((node) => node.textContent?.includes('Generation job #42 submitted'))
      ).toBe(true);
    });
  });

  it('should show an error alert when submission fails', async () => {
    (api.createGenerationJob as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error('Failed to create generation job')
    );

    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByRole('textbox', { name: /^Prompt/i }), {
      target: { value: 'Test prompt' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Submit Generation/i }));

    await waitFor(() => {
      expect(screen.getByText(/Failed to create generation job/i)).toBeInTheDocument();
    });

    // The submission error is a severity=error Alert.
    const alerts = screen.getAllByRole('alert');
    expect(
      alerts.some((node) =>
        node.textContent?.includes('Failed to create generation job')
      )
    ).toBe(true);
  });

  it('should not submit when the prompt is empty', async () => {
    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
    });

    const submitButton = screen.getByRole('button', { name: /Submit Generation/i });
    expect(submitButton).toBeDisabled();

    fireEvent.click(submitButton);
    expect(api.createGenerationJob).not.toHaveBeenCalled();
    expect(screen.getByText('Generation Configuration')).toBeInTheDocument();
  });

  it('should warn when the selected character has no reference photos', async () => {
    (api.listCharacters as ReturnType<typeof vi.fn>).mockResolvedValue([
      {
        id: 9,
        project_id: 1,
        name: 'NoRefs',
        description: null,
        appearance: null,
        reference_image_path: null,
        character_sheet_path: null,
        visual_style: null,
        traits: null,
        reference_photos: [],
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      },
    ]);

    renderWithRouter(<GenerationConfiguration />);

    await waitFor(() => {
      expect(screen.getByText('NoRefs')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('NoRefs'));

    await waitFor(() => {
      expect(screen.getByText(/no reference photos/i)).toBeInTheDocument();
    });
  });

  it('should apply a project deep-linked from the Storyboard', async () => {
    renderWithRouter(
      <GenerationConfiguration />,
      ['/generation-configuration?project=2&scene=5']
    );

    await waitFor(() => {
      expect(api.listCharacters).toHaveBeenCalledWith(2);
      expect(api.listScenes).toHaveBeenCalledWith(2);
    });
  });
});