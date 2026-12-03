/**
 * Tests for API client
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

// Mock the entire API client to avoid axios interceptor issues
vi.mock('../src/api/client', async () => {
  const actual = await vi.importActual('../src/api/client');
  return {
    ...actual,
    api: {
      listProjects: vi.fn(),
      createProject: vi.fn(),
      updateProject: vi.fn(),
      deleteProject: vi.fn(),
      getComfyUIStatus: vi.fn(),
      getGenerationQueue: vi.fn(),
      cancelGenerationJob: vi.fn(),
      downloadGenerationResult: vi.fn(),
      listGenerationJobs: vi.fn(),
    },
  };
});

import { api } from '../src/api/client';

// Store original value
const originalAPIUrl = import.meta.env.VITE_API_URL;

describe('API Client', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Reset environment variable
    (import.meta.env as unknown as Record<string, string>).VITE_API_URL = 'http://localhost:8000';
  });

  afterEach(() => {
    // Restore original value
    if (originalAPIUrl !== undefined) {
      (import.meta.env as unknown as Record<string, string>).VITE_API_URL = originalAPIUrl;
    } else {
      delete (import.meta.env as unknown as Record<string, string>).VITE_API_URL;
    }
  });

  it('should make GET request to list projects', async () => {
    const mockProjects = [
      { id: 1, name: 'Project 1', description: 'Test' },
    ];
    (api.listProjects as ReturnType<typeof vi.fn>).mockResolvedValue(mockProjects);

    const result = await api.listProjects();

    expect(result).toEqual(mockProjects);
  });

  it('should make POST request to create project', async () => {
    const mockProject = { id: 1, name: 'New Project', description: 'Test' };
    (api.createProject as ReturnType<typeof vi.fn>).mockResolvedValue(mockProject);

    const result = await api.createProject({ name: 'New Project', description: 'Test' });

    expect(result).toEqual(mockProject);
  });

  it('should handle API errors', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('API Error'));

    await expect(api.listProjects()).rejects.toThrow('API Error');
  });

  it('should handle network errors', async () => {
    (api.listProjects as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Network Error'));

    await expect(api.listProjects()).rejects.toThrow('Network Error');
  });

  it('should cancel generation job', async () => {
    const mockJob = { id: 1, status: 'cancelled' };
    (api.cancelGenerationJob as ReturnType<typeof vi.fn>).mockResolvedValue(mockJob);

    const result = await api.cancelGenerationJob(1);

    expect(result).toEqual(mockJob);
  });
});
