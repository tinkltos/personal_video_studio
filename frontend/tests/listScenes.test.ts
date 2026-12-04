/**
 * Regression tests for `api.listScenes()` without a projectId.
 *
 * The scenes routes are per-project (`/projects/{id}/scenes`); there is no global
 * `/scenes` collection on the backend. The old implementation called `/scenes`
 * whenever projectId was omitted, which 404'd and left the Scenes page blank
 * with a console error on every load.
 *
 * The fix aggregates each project's scenes, so "All projects" must merge them
 * and never touch the missing route.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest';

// axios is mocked at module level so the real interceptors never run and no
// network call is attempted. `vi.hoisted` keeps the spy alive when `vi.mock`
// is hoisted above it.
const { request } = vi.hoisted(() => ({ request: vi.fn() }));

vi.mock('axios', () => {
  const created = { get: request, post: vi.fn(), put: vi.fn(), delete: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } };
  const axiosMock = {
    create: vi.fn(() => created),
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  };
  return { default: axiosMock, ...axiosMock };
});

import { api } from '../src/api/client';

const PROJECTS = { data: [{ id: 11 }, { id: 22 }] };
const SCENES_11 = { data: [{ id: 'a', project_id: 11, description: 'From project 11' }] };
const SCENES_22 = { data: [{ id: 'b', project_id: 22, description: 'From project 22' }] };

describe('api.listScenes without projectId', () => {
  beforeEach(() => {
    request.mockReset();
  });

  it('aggregates scenes from every project instead of calling the missing /scenes route', async () => {
    request.mockImplementation((url: string) => {
      if (url === '/projects') return Promise.resolve(PROJECTS);
      if (url === '/projects/11/scenes') return Promise.resolve(SCENES_11);
      if (url === '/projects/22/scenes') return Promise.resolve(SCENES_22);
      return Promise.reject(new Error(`Unexpected GET ${url}`));
    });

    const scenes = await api.listScenes();

    expect(scenes.map((s) => (s as { description: string }).description)).toEqual([
      'From project 11',
      'From project 22',
    ]);
    // the route that does not exist must never be requested
    const called = request.mock.calls.map((c) => c[0]);
    expect(called).toContain('/projects');
    expect(called).not.toContain('/scenes');
  });

  it('scopes to a single project when projectId is given (no project lookup)', async () => {
    request.mockResolvedValue(PROJECTS);

    await api.listScenes(22);

    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0][0]).toBe('/projects/22/scenes');
  });

  it('returns an empty list when there are no projects', async () => {
    request.mockResolvedValue({ data: [] });

    const scenes = await api.listScenes();

    expect(scenes).toEqual([]);
    expect(request).toHaveBeenCalledTimes(1);
  });
});