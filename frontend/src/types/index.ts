// Types for API responses

export interface Project {
  id: number;
  name: string;
  description: string | null;
  resolution: string | null;
  format: string | null;
  status: string | null;
  created_at: string;
  updated_at: string;
}

export interface CharacterReference {
  id: number;
  character_id: number;
  filename: string;
  file_path: string;
  thumbnail_path: string | null;
  width: number | null;
  height: number | null;
  is_primary: boolean;
  position: number;
  created_at: string;
}

export interface Character {
  id: number;
  project_id: number;
  name: string;
  description: string | null;
  appearance: Record<string, any> | null;
  reference_image_path: string | null;
  character_sheet_path: string | null;
  visual_style: Record<string, any> | null;
  traits: string | null;
  reference_photos: CharacterReference[];
  created_at: string;
  updated_at: string;
}

export interface ReferenceVideo {
  id: number;
  project_id: number;
  name: string;
  description: string | null;
  file_path: string;
  thumbnail_path: string | null;
  duration: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  created_at: string;
}

export interface ReferenceFrame {
  id: number;
  video_id: number;
  filename: string;
  file_path: string;
  timestamp: number;
  created_at: string;
}

export interface Scene {
  id: number;
  project_id: number;
  name?: string;
  description: string;
  action?: string | null;
  camera_direction?: string | null;
  duration?: number | null;
  characters?: number[] | null;
  generation_status: string;
  created_at: string;
  updated_at: string;
}

export interface MediaAsset {
  id: number;
  project_id: number;
  scene_id: number | null;
  filename: string;
  file_path: string;
  file_type: string;
  width: number | null;
  height: number | null;
  duration: number | null;
  thumbnail_path: string | null;
  created_at: string;
}

export interface GenerationJob {
  id: number;
  project_id: number;
  scene_id: number | null;
  workflow_id: string;
  prompt: string | null;
  status: string;
  progress: number;
  error_message: string | null;
  comfyui_prompt_id: string | null;
  input_data?: Record<string, any> | null;
  output_path?: string | null;
  file_path?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface Workflow {
  id: string;
  name: string;
  description: string | null;
  workflow_type: string;
  is_active: boolean;
}

export interface ComfyUIStatus {
  connected: boolean;
  server_info: any | null;
  error: string | null;
}

export interface VideoInfo {
  duration: number;
  width: number;
  height: number;
  fps: number;
  codec: string | null;
  bit_rate: string | null;
}

export interface GenerationParams {
  projectId: number;
  sceneId?: number;
  workflowId: string;
  prompt?: string;
  negativePrompt?: string | null;  // null = system default, "" = explicit empty
  characterId?: number;
  width?: number;
  height?: number;
  length?: number;
  fps?: number;
  steps?: number;
  cfg?: number;
  seed?: number;
  // WAN-specific advanced parameters
  shift?: number;
  samplerName?: string;
  scheduler?: string;
  randomizeSeed?: boolean;
  resolutionPreset?: string;
  // Motion Transfer (Wan 2.2 Animate)
  motionTransferMode?: 'move' | 'mix';
  referenceVideoId?: number;
  referenceImageId?: number;
}

export interface ApiResponse<T> {
  data: T;
  error?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}