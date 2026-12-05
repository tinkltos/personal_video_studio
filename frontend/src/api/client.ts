import axios from 'axios';
import type { Project, Character, CharacterReference, ReferenceVideo, Scene, MediaAsset, GenerationJob, GenerationParams, Workflow, ComfyUIStatus } from '../types';

// Use relative path to go through Vite proxy (/api -> http://localhost:8000)
const API_URL = import.meta.env.VITE_API_URL || '/api';

const apiClient = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
apiClient.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    if (error.response) {
      console.error('API Error:', error.response.data);
    } else if (error.request) {
      console.error('Network Error:', error.request);
    } else {
      console.error('Error:', error.message);
    }
    return Promise.reject(error);
  }
);

// API methods
export const api = {
  // Health check
  root: async () => {
    const response = await apiClient.get('/');
    return response.data;
  },

  // Projects
  createProject: async (data: { name: string; description?: string }) => {
    const response = await apiClient.post<Project>('/projects', data);
    return response.data;
  },

  listProjects: async () => {
    const response = await apiClient.get<Project[]>('/projects');
    return response.data;
  },

  getProject: async (id: number) => {
    const response = await apiClient.get<Project>(`/projects/${id}`);
    return response.data;
  },

  deleteProject: async (id: number) => {
    const response = await apiClient.delete(`/projects/${id}`);
    return response.data;
  },

  updateProject: async (id: number, data: { name: string; description?: string; resolution?: string; format?: string; status?: string }) => {
    const response = await apiClient.put<Project>(`/projects/${id}`, data);
    return response.data;
  },

  // Characters
  createCharacter: async (projectId: number, formData: FormData) => {
    const response = await apiClient.post<Character>(`/projects/${projectId}/characters`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  deleteCharacter: async (id: number) => {
    const response = await apiClient.delete(`/characters/${id}`);
    return response.data;
  },

  updateCharacter: async (
    id: number,
    data: FormData | { name: string; description?: string; appearance?: Record<string, any>; visual_style?: Record<string, any> }
  ) => {
    // Send FormData as-is; plain objects are serialised as JSON for backwards
    // compatibility with the backend's dual-content-type handling.
    const isFormData = typeof FormData !== 'undefined' && data instanceof FormData;
    const response = await apiClient.put<Character>(`/characters/${id}`, data, {
      headers: isFormData ? { 'Content-Type': 'multipart/form-data' } : {},
    });
    return response.data;
  },

  listCharacters: async (projectId: number) => {
    const response = await apiClient.get<Character[]>(`/projects/${projectId}/characters`);
    return response.data;
  },

  listAllCharacters: async () => {
    const response = await apiClient.get<Character[]>('/characters');
    return response.data;
  },

  // Character reference photographs
  addCharacterReferences: async (characterId: number, files: File[]) => {
    const formData = new FormData();
    // `reference_photos` is repeatable: multiple files under the same field
    // name are stored as separate rows on the backend.
    files.forEach((file) => formData.append('reference_photos', file));
    const response = await apiClient.post<CharacterReference[]>(
      `/characters/${characterId}/references`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return response.data;
  },

  listCharacterReferences: async (characterId: number) => {
    const response = await apiClient.get<CharacterReference[]>(
      `/characters/${characterId}/references`
    );
    return response.data;
  },

  deleteCharacterReference: async (characterId: number, referenceId: number) => {
    const response = await apiClient.delete(
      `/characters/${characterId}/references/${referenceId}`
    );
    return response.data;
  },

  // Reference Videos
  uploadReferenceVideo: async (projectId: number, file: File) => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await apiClient.post<ReferenceVideo>(`/projects/${projectId}/reference-videos`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  deleteReferenceVideo: async (id: number) => {
    const response = await apiClient.delete(`/reference-videos/${id}`);
    return response.data;
  },

  listReferenceVideos: async (projectId: number) => {
    const response = await apiClient.get<ReferenceVideo[]>(`/projects/${projectId}/reference-videos`);
    return response.data;
  },

  // Scenes
  createScene: async (data: { projectId: number; description: string; action?: string; camera_direction?: string; duration?: number; characters?: number[] }) => {
    const response = await apiClient.post<Scene>(`/projects/${data.projectId}/scenes`, data);
    return response.data;
  },

  listScenes: async (projectId?: number) => {
    if (projectId) {
      const response = await apiClient.get<Scene[]>(`/projects/${projectId}/scenes`);
      return response.data;
    }
    // The backend only exposes scenes per project; there is no global
    // `/scenes` collection route (it 404s). "All projects" therefore has to
    // aggregate each project's scenes instead of guessing.
    const projects = await apiClient.get<Array<{ id: number }>>('/projects');
    const perProject = await Promise.all(
      projects.data.map((project) =>
        apiClient
          .get<Scene[]>(`/projects/${project.id}/scenes`)
          .then((r) => r.data)
          .catch(() => [] as Scene[])
      )
    );
    return perProject.flat();
  },

  updateScene: async (id: number, data: { projectId: number; description: string; action?: string; cameraDirection?: string; duration?: number; characters?: number[] }) => {
    const response = await apiClient.put<Scene>(`/scenes/${id}`, data);
    return response.data;
  },

  deleteScene: async (id: number) => {
    const response = await apiClient.delete(`/scenes/${id}`);
    return response.data;
  },

  // Media Assets
  getMedia: async (id: number) => {
    const response = await apiClient.get<MediaAsset>(`/media/${id}`);
    return response.data;
  },

  listMedia: async () => {
    const response = await apiClient.get<MediaAsset[]>('/media');
    return response.data;
  },

  downloadMedia: async (id: number) => {
    const response = await apiClient.get(`/media/${id}/download`, {
      responseType: 'blob',
    });
    return response.data;
  },

  deleteMedia: async (id: number) => {
    const response = await apiClient.delete(`/media/${id}`);
    return response.data;
  },

  // Generation Jobs
  createGenerationJob: async (data: GenerationParams) => {
    const payload = {
      project_id: data.projectId,
      scene_id: data.sceneId,
      workflow_id: data.workflowId,
      prompt: data.prompt,
      negative_prompt: data.negativePrompt,
      character_id: data.characterId,
      width: data.width,
      height: data.height,
      length: data.length,
      fps: data.fps,
      steps: data.steps,
      cfg: data.cfg,
      seed: data.seed,
      shift: data.shift,
      sampler_name: data.samplerName,
      scheduler: data.scheduler,
      randomize_seed: data.randomizeSeed,
      resolution_preset: data.resolutionPreset,
      // Motion Transfer fields
      motion_transfer_mode: data.motionTransferMode,
      reference_video_id: data.referenceVideoId,
      reference_image_id: data.referenceImageId,
    };
    const response = await apiClient.post<GenerationJob>(
      `/projects/${data.projectId}/generation-jobs`,
      payload
    );
    return response.data;
  },

  listGenerationJobs: async (projectId: number) => {
    const response = await apiClient.get<GenerationJob[]>(`/projects/${projectId}/generation-jobs`);
    return response.data;
  },

  getGenerationJob: async (id: number) => {
    const response = await apiClient.get<GenerationJob>(`/generation-jobs/${id}`);
    return response.data;
  },

  cancelGenerationJob: async (id: number) => {
    const response = await apiClient.get(`/generation-jobs/${id}/cancel`);
    return response.data;
  },

  // Workflows
  listWorkflows: async (workflowType?: string) => {
    const params = workflowType ? { workflow_type: workflowType } : {};
    const response = await apiClient.get<Workflow[]>('/workflows', { params });
    return response.data;
  },

  getWorkflow: async (id: string) => {
    const response = await apiClient.get<Workflow>(`/workflows/${id}`);
    return response.data;
  },

  // ComfyUI
  getComfyUIStatus: async () => {
    const response = await apiClient.get<ComfyUIStatus>('/comfyui/status');
    return response.data;
  },

  getComfyUIStats: async () => {
    const response = await apiClient.get('/comfyui/stats');
    return response.data;
  },

  triggerComfyUIGeneration: async (data: GenerationParams) => {
    const formData = new FormData();
    formData.append('project_id', data.projectId.toString());
    formData.append('workflow_id', data.workflowId);
    if (data.sceneId) formData.append('scene_id', data.sceneId.toString());
    if (data.prompt) formData.append('prompt', data.prompt);
    if (data.negativePrompt !== undefined && data.negativePrompt !== null) formData.append('negative_prompt', data.negativePrompt);
    if (data.characterId) formData.append('character_id', data.characterId.toString());
    if (data.seed !== undefined) formData.append('seed', data.seed.toString());
    if (data.width) formData.append('width', data.width.toString());
    if (data.height) formData.append('height', data.height.toString());
    if (data.length) formData.append('length', data.length.toString());
    if (data.fps) formData.append('fps', data.fps.toString());
    if (data.steps) formData.append('steps', data.steps.toString());
    if (data.cfg) formData.append('cfg', data.cfg.toString());
    if (data.shift) formData.append('shift', data.shift.toString());
    if (data.samplerName) formData.append('sampler_name', data.samplerName);
    if (data.scheduler) formData.append('scheduler', data.scheduler);
    if (data.randomizeSeed !== undefined) formData.append('randomize_seed', data.randomizeSeed.toString());
    if (data.resolutionPreset) formData.append('resolution_preset', data.resolutionPreset);
    // Motion Transfer fields
    if (data.motionTransferMode) formData.append('motion_transfer_mode', data.motionTransferMode);
    if (data.referenceVideoId) formData.append('reference_video_id', data.referenceVideoId.toString());
    if (data.referenceImageId) formData.append('reference_image_id', data.referenceImageId.toString());

    const response = await apiClient.post<GenerationJob>('/comfyui/generate', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  getComfyUIResult: async (jobId: number) => {
    const response = await apiClient.get(`/comfyui/result/${jobId}`);
    return response.data;
  },
};

export default apiClient;
