import axios from 'axios';
import type { Project, Character, ReferenceVideo, Scene, MediaAsset, GenerationJob, Workflow, ComfyUIStatus } from '../types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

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

  updateCharacter: async (id: number, data: { name: string; description?: string; appearance?: Record<string, any>; visual_style?: Record<string, any> }) => {
    const response = await apiClient.put<Character>(`/characters/${id}`, data);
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
    } else {
      const response = await apiClient.get<Scene[]>('/scenes');
      return response.data;
    }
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
  createGenerationJob: async (data: { projectId: number; sceneId?: number; workflowId: string; prompt?: string }) => {
    const response = await apiClient.post<GenerationJob>('/projects/' + data.projectId + '/generation-jobs', data);
    return response.data;
  },

  listJobs: async () => {
    const response = await apiClient.get<GenerationJob[]>('/jobs');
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

  getSystemStats: async () => {
    const response = await apiClient.get('/system_stats');
    return response;
  },

  getGenerationQueue: async () => {
    const response = await apiClient.get('/generation/queue');
    return response;
  },

  triggerComfyUIGeneration: async (data: { projectId: number; sceneId?: number; workflowId: string; prompt?: string; seed?: number; width?: number; height?: number }) => {
    const formData = new FormData();
    formData.append('project_id', data.projectId.toString());
    formData.append('workflow_id', data.workflowId);
    if (data.sceneId) formData.append('scene_id', data.sceneId.toString());
    if (data.prompt) formData.append('prompt', data.prompt);
    if (data.seed) formData.append('seed', data.seed.toString());
    if (data.width) formData.append('width', data.width.toString());
    if (data.height) formData.append('height', data.height.toString());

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
