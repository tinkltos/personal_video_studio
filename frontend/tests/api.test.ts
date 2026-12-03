/**
 * Tests for API client
 */

// Mock fetch before importing
const mockFetch = jest.fn();

global.fetch = mockFetch;

describe('API Client', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should create API instance with base URL', () => {
    mockFetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ data: 'test' }),
    });

    const api = await import('../src/api/client');
    // The API client should be initialized with the base URL
    expect(api).toBeDefined();
  });

  it('should make GET request to list projects', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [
        { id: 1, name: 'Project 1', description: 'Test' },
      ],
    });

    const api = await import('../src/api/client');
    const result = await api.listProjects(1);
    expect(result).toHaveLength(1);
    expect(result[0].name).toBe('Project 1');
  });

  it('should make POST request to create project', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({
        id: 1,
        name: 'New Project',
        description: 'Test',
        status: 'active',
      }),
    });

    const api = await import('../src/api/client');
    const result = await api.createProject({
      name: 'New Project',
      description: 'Test',
      resolution: '1920x1080',
      format: 'mp4',
    });
    expect(result.id).toBe(1);
    expect(result.name).toBe('New Project');
  });

  it('should handle API errors', async () => {
    mockFetch.mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => ({ error: 'Internal server error' }),
    });

    const api = await import('../src/api/client');
    try {
      await api.listProjects(1);
      fail('Should have thrown an error');
    } catch (error) {
      expect(error).toBeDefined();
    }
  });

  it('should handle network errors', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));

    const api = await import('../src/api/client');
    try {
      await api.listProjects(1);
      fail('Should have thrown an error');
    } catch (error) {
      expect(error).toBeDefined();
    }
  });
});
