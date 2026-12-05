"""
Wan 2.2 Animate workflow builder.

Builds ComfyUI API-format prompt JSON for the Wan 2.2 Animate model
(character animation and replacement) using only nodes verified against the live
ComfyUI /object_info endpoint.

Official workflow reference: ComfyUI Template "video_wan2_2_14B_animate.json"
Verified node inventory (ComfyUI 0.46+, host 192.168.0.108:8188):
  - UNETLoader            (unet_name, weight_dtype)
  - CLIPLoader            (clip_name, type, device)
  - VAELoader             (vae_name)
  - CLIPVisionLoader      (clip_name)
  - CLIPTextEncode        (text, clip)
  - CLIPVisionEncode      (clip_vision, image)
  - LoraLoaderModelOnly   (model, lora_name, strength_model)
  - ModelSamplingSD3      (model, shift)
  - DWPreprocessor        (image, resolution, ...)  [comfyui_controlnet_aux]
  - DownloadAndLoadSAM2Model (model_name, ...)      [ComfyUI-segment-anything-2]
  - Sam2Segmentation      (sam2_model, image, ...)  [ComfyUI-segment-anything-2]
  - PointsEditor          (bg_image, ...)           [ComfyUI-KJNodes]
  - BlockifyMask          (masks)                   [ComfyUI-KJNodes]
  - DrawMaskOnImage       (image, mask)             [ComfyUI-KJNodes]
  - GrowMask              (mask)                    [comfy-core]
  - PixelPerfectResolution (original_image, ...)    [comfyui_controlnet_aux]
  - WanAnimateToVideo     (positive, negative, vae, width, height, length,
                          batch_size, clip_vision_output?, reference_image?,
                          face_video?, pose_video?, background_video?,
                          character_mask?, continue_motion_max_frames?,
                          video_frame_offset?)      [comfy-core, experimental]
  - KSampler / KSamplerAdvanced
  - VAEDecodeTiled / VAEDecode
  - CreateVideo           (images, fps, audio?)
  - SaveVideo             (video, filename_prefix, format, codec)
  - LoadImage             (image)
  - LoadVideo             (video, upload)
  - GetVideoComponents    (video)
  - ImageScale            (image, width, height, upscale_method, crop)

Note on WanAnimateToVideo inputs:
  - Mix mode (character replacement): ALL inputs connected including
    background_video and character_mask
  - Move mode (pose transfer): background_video and character_mask DISCONNECTED
  - The node is marked experimental; inputs with ? are optional
  - width/height must be multiples of 16
  - length must be 4n+1 (default 77, step 4)
  - continue_motion_max_frames default 5, step 4
  - video_frame_offset default 0, step 1 (for chaining segments)

Model files (FP8 repack, from Comfy-Org/Wan_2.2_ComfyUI_Repackaged and Kijai):
  - diffusion_models/Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors (17.14 GB)
  - loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors (703.8 MB)
  - loras/WanAnimate_relight_lora_fp16.safetensors (1.34 GB)  [relighting for Mix mode]
  - text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors (6.27 GB)
  - clip_vision/clip_vision_h.safetensors (1.18 GB)
  - vae/wan_2.1_vae.safetensors (242.1 MB)

For 12GB VRAM: Use GGUF Q4_K_M quant of the diffusion model instead of FP8.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Literal

from local_ai_video_studio.generation_config import GenerationDefaults, ResolutionPreset


# ---------------------------------------------------------------------------
# Model filenames — discovered via ComfyUI /object_info and official workflow
# ---------------------------------------------------------------------------
UNET_MODEL_FP8 = "Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors"
UNET_MODEL_GGUF_Q4 = "Wan2.2-Animate-14B-Q4_K_M.gguf"  # For 12GB VRAM
TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
VAE_MODEL = "wan_2.1_vae.safetensors"
CLIP_VISION_MODEL = "clip_vision_h.safetensors"
LORA_LIGHTX2V = "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"
LORA_RELIGHT = "WanAnimate_relight_lora_fp16.safetensors"

# Resolution presets (multiples of 16 for WanAnimateToVideo)
RESOLUTION_PRESETS: Dict[str, Dict[str, int]] = {
    "832x480": {"width": 832, "height": 480},
    "960x544": {"width": 960, "height": 544},
    "1280x704": {"width": 1280, "height": 704},
}


class WorkflowBuildError(Exception):
    """Raised when workflow parameters cannot be resolved."""


def _clamp_int(value: Any, minimum: int, maximum: int, default: int) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, result))


def _clamp_float(value: Any, minimum: float, maximum: float, default: float) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, result))


def normalize_length(length: Any) -> int:
    """Wan latent requires (length - 1) % 4 == 0, i.e. 4n+1 frames."""
    value = _clamp_int(length, 1, 16384, GenerationDefaults.LENGTH)
    remainder = (value - 1) % 4
    if remainder:
        value += 4 - remainder
    return value


def normalize_resolution(width: Any, height: Any) -> tuple[int, int]:
    """Constrain width/height to Wan-safe multiples of 16."""
    w = _clamp_int(width, 16, 16384, GenerationDefaults.WIDTH)
    h = _clamp_int(height, 16, 16384, GenerationDefaults.HEIGHT)
    w = max(16, (w // 16) * 16)
    h = max(16, (h // 16) * 16)
    return w, h


def _resolve_seed(seed: Optional[int], randomize: bool) -> Dict[str, Any]:
    """Return seed payload plus the control_after_generate flag value."""
    if seed is None or seed < 0:
        return {"value": 0, "control_after_generate": "randomize"}
    return {"value": int(seed), "control_after_generate": "randomize" if randomize else "fixed"}


def build_wan22_animate_workflow(
    prompt: str,
    negative_prompt: Optional[str],
    width: int,
    height: int,
    length: int,
    fps: float,
    steps: int,
    cfg: float,
    shift: float,
    seed: Optional[int],
    randomize_seed: bool,
    sampler_name: str,
    scheduler: str,
    reference_image: Optional[str],       # ComfyUI filename for character ref
    reference_video: Optional[str],       # ComfyUI filename for motion ref
    mode: Literal["mix", "move"],         # Mix = replacement, Move = animation
    filename_prefix: str = "video/wan22_animate",
    resolution_preset: Optional[str] = None,
    use_gguf: bool = True,                       # Use GGUF Q4_K_M for 12GB VRAM
    lora_lightx2v_strength: float = 1.0,
    lora_relight_strength: float = 1.0,
    continue_motion_max_frames: int = 5,
    video_frame_offset: int = 0,
    # Preprocessing settings
    pose_preprocess_resolution: int = 512,
    enable_face_preprocess: bool = True,
    enable_pose_preprocess: bool = True,
    sam2_model_name: str = "sam2_hiera_base_plus.safetensors",
    points_positive: Optional[str] = None,       # JSON string from PointsEditor
    points_negative: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an API-format ComfyUI prompt for Wan 2.2 Animate.

    Args:
        prompt: Positive text prompt (required)
        negative_prompt: Negative prompt (None = system default, "" = explicit empty)
        width: Target video width (multiple of 16)
        height: Target video height (multiple of 16)
        length: Number of frames (4n+1 format, default 81 for 5s@16fps)
        fps: Output video FPS
        steps: Denoising steps
        cfg: Classifier-free guidance scale
        shift: Shift value for model sampling (WAN-specific)
        seed: Random seed (None or negative = randomize)
        randomize_seed: Whether to randomize the seed if fixed
        sampler_name: Sampler algorithm name
        scheduler: Scheduler type
        reference_image: ComfyUI filename for character reference image
        reference_video: ComfyUI filename for motion reference video
        mode: "mix" (character replacement) or "move" (pose transfer)
        filename_prefix: Output filename prefix
        resolution_preset: Optional preset name (e.g., "832x480")
        use_gguf: Use GGUF Q4_K_M model instead of FP8 (for 12GB VRAM)
        lora_lightx2v_strength: Strength for LightX2V distillation LoRA
        lora_relight_strength: Strength for Relighting LoRA (Mix mode only)
        continue_motion_max_frames: Frames to carry over for chaining
        video_frame_offset: Frame offset for chaining segments
        pose_preprocess_resolution: Resolution for DWPreprocessor
        enable_face_preprocess: Enable face keypoint extraction
        enable_pose_preprocess: Enable body pose extraction
        sam2_model_name: SAM2 model filename
        points_positive: Positive points JSON for PointsEditor (character region)
        points_negative: Negative points JSON for PointsEditor (background region)

    Returns:
        Dict representing the ComfyUI workflow nodes

    Raises:
        WorkflowBuildError: If prompt is empty or required inputs missing
    """
    if not prompt or not str(prompt).strip():
        raise WorkflowBuildError("A positive prompt is required")

    if mode not in ("mix", "move"):
        raise WorkflowBuildError(f"Invalid mode '{mode}'. Must be 'mix' or 'move'")

    if mode == "mix" and not reference_image:
        raise WorkflowBuildError("Mix mode requires a reference_image (character image)")

    if not reference_video:
        raise WorkflowBuildError("A reference_video (motion source) is required")

    if resolution_preset:
        preset = RESOLUTION_PRESETS.get(str(resolution_preset).lower())
        if not preset:
            raise WorkflowBuildError(
                f"Unknown resolution preset '{resolution_preset}'. "
                f"Available: {', '.join(sorted(RESOLUTION_PRESETS))}"
            )
        width, height = preset["width"], preset["height"]

    width, height = normalize_resolution(width, height)
    length = normalize_length(length)
    fps = _clamp_float(fps, 1.0, 120.0, GenerationDefaults.FPS)
    steps = _clamp_int(steps, 1, 10000, GenerationDefaults.STEPS)
    cfg = _clamp_float(cfg, 0.0, 100.0, GenerationDefaults.CFG)
    shift = _clamp_float(shift, 0.0, 100.0, GenerationDefaults.SHIFT)
    seed_payload = _resolve_seed(seed, randomize_seed)
    continue_motion_max_frames = _clamp_int(continue_motion_max_frames, 1, 1000, 5)
    video_frame_offset = _clamp_int(video_frame_offset, 0, 100000, 0)
    pose_preprocess_resolution = _clamp_int(pose_preprocess_resolution, 256, 1024, 512)

    # Determine model filename
    unet_model = UNET_MODEL_GGUF_Q4 if use_gguf else UNET_MODEL_FP8
    unet_loader_class = "UnetLoaderGGUF" if use_gguf else "UNETLoader"

    nodes: Dict[str, Any] = {}

    # ============================================================
    # 1. MODEL LOADERS
    # ============================================================
    node_id = 1
    if use_gguf:
        nodes[str(node_id)] = {
            "class_type": unet_loader_class,
            "inputs": {
                "unet_name": unet_model,
                "dequant_dtype": "default",
                "patch_dtype": "default",
                "patch_on_device": False,
                "enable_fp16_accumulation": False,
                "attention_override": "none",
            },
            "_meta": {"title": "Load Diffusion Model (Wan 2.2 Animate GGUF)"},
        }
    else:
        nodes[str(node_id)] = {
            "class_type": unet_loader_class,
            "inputs": {
                "unet_name": unet_model,
                "weight_dtype": "default",
            },
            "_meta": {"title": "Load Diffusion Model (Wan 2.2 Animate FP8)"},
        }
    unet_loader_id = str(node_id)

    node_id = 2
    nodes[str(node_id)] = {
        "class_type": "CLIPLoader",
        "inputs": {
            "clip_name": TEXT_ENCODER,
            "type": "wan",
            "device": "default",
        },
        "_meta": {"title": "Load CLIP (UMt5 XXL FP8)"},
    }
    clip_loader_id = str(node_id)

    node_id = 3
    nodes[str(node_id)] = {
        "class_type": "VAELoader",
        "inputs": {
            "vae_name": VAE_MODEL,
        },
        "_meta": {"title": "Load VAE (Wan 2.1)"},
    }
    vae_loader_id = str(node_id)

    node_id = 4
    nodes[str(node_id)] = {
        "class_type": "CLIPVisionLoader",
        "inputs": {
            "clip_name": CLIP_VISION_MODEL,
        },
        "_meta": {"title": "Load CLIP Vision"},
    }
    clip_vision_loader_id = str(node_id)

    # ============================================================
    # 2. LORA LOADERS
    # ============================================================
    # LightX2V distillation LoRA (speed)
    node_id = 5
    nodes[str(node_id)] = {
        "class_type": "LoraLoaderModelOnly",
        "inputs": {
            "model": [unet_loader_id, 0],
            "lora_name": LORA_LIGHTX2V,
            "strength_model": lora_lightx2v_strength,
        },
        "_meta": {"title": "Load LightX2V LoRA"},
    }
    lora_lightx2v_id = str(node_id)

    # Relighting LoRA (Mix mode only)
    if mode == "mix":
        node_id = 6
        nodes[str(node_id)] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {
                "model": [lora_lightx2v_id, 0],
                "lora_name": LORA_RELIGHT,
                "strength_model": lora_relight_strength,
            },
            "_meta": {"title": "Load Relighting LoRA"},
        }
        lora_relight_id = str(node_id)
        model_after_loras = lora_relight_id
    else:
        model_after_loras = lora_lightx2v_id

    # ============================================================
    # 3. MODEL SAMPLING SHIFT
    # ============================================================
    node_id = 7
    nodes[str(node_id)] = {
        "class_type": "ModelSamplingSD3",
        "inputs": {
            "model": [model_after_loras, 0],
            "shift": shift,
        },
        "_meta": {"title": "Model Sampling Shift"},
    }
    model_sampling_id = str(node_id)

    # ============================================================
    # 4. TEXT CONDITIONING
    # ============================================================
    node_id = 8
    nodes[str(node_id)] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": str(prompt).strip(), "clip": [clip_loader_id, 0]},
        "_meta": {"title": "Positive Prompt"},
    }
    positive_clip_id = str(node_id)

    node_id = 9
    nodes[str(node_id)] = {
        "class_type": "CLIPTextEncode",
        "inputs": {
            "text": negative_prompt if negative_prompt is not None else "",
            "clip": [clip_loader_id, 0],
        },
        "_meta": {"title": "Negative Prompt"},
    }
    negative_clip_id = str(node_id)

    # ============================================================
    # 5. CLIP VISION ENCODING (character identity)
    # ============================================================
    if reference_image:
        node_id = 10
        nodes[str(node_id)] = {
            "class_type": "LoadImage",
            "inputs": {"image": str(reference_image)},
            "_meta": {"title": "Load Character Reference Image"},
        }
        ref_image_loader_id = str(node_id)

        node_id = 11
        nodes[str(node_id)] = {
            "class_type": "CLIPVisionEncode",
            "inputs": {
                "clip_vision": [clip_vision_loader_id, 0],
                "image": [ref_image_loader_id, 0],
                "crop": "none",
            },
            "_meta": {"title": "CLIP Vision Encode (Character Identity)"},
        }
        clip_vision_encode_id = str(node_id)
    else:
        clip_vision_encode_id = None
        ref_image_loader_id = None

    # ============================================================
    # 6. REFERENCE VIDEO LOADING & PREPROCESSING
    # ============================================================
    node_id = 12
    nodes[str(node_id)] = {
        "class_type": "LoadVideo",
        "inputs": {"file": str(reference_video)},
        "_meta": {"title": "Load Reference Video"},
    }
    load_video_id = str(node_id)

    node_id = 13
    nodes[str(node_id)] = {
        "class_type": "GetVideoComponents",
        "inputs": {"video": [load_video_id, 0]},
        "_meta": {"title": "Get Video Components"},
    }
    get_video_components_id = str(node_id)

    # Scale video for preprocessing (prevent oversized input)
    node_id = 14
    nodes[str(node_id)] = {
        "class_type": "ImageScale",
        "inputs": {
            "image": [get_video_components_id, 0],  # images output
            "upscale_method": "lanczos",
            "width": 512,
            "height": 512,
            "crop": "center",
        },
        "_meta": {"title": "Scale Video for Preprocessing"},
    }
    video_scale_id = str(node_id)

    # PixelPerfectResolution for DWPreprocessor - uses widget_values for width/height
    node_id = 15
    nodes[str(node_id)] = {
        "class_type": "PixelPerfectResolution",
        "inputs": {
            "original_image": [get_video_components_id, 0],
        },
        "_meta": {"title": "Pixel Perfect Resolution"},
    }
    nodes[str(node_id)]["widgets_values"] = [
        pose_preprocess_resolution,
        pose_preprocess_resolution,
        "Just Resize"
    ]

    # DWPreprocessor for POSE (body + hands) - detect_body=enable, detect_face=disable, detect_hand=disable
    if enable_pose_preprocess:
        node_id = 16
        nodes[str(node_id)] = {
            "class_type": "DWPreprocessor",
            "inputs": {
                "image": [video_scale_id, 0],
                "resolution": pose_preprocess_resolution,
            },
            "_meta": {"title": "DWPreprocessor (Pose)"},
        }
        # widget_values: [detect_hand, detect_body, detect_face, resolution, bbox_detector, pose_estimator, scale_stick]
        nodes[str(node_id)]["widgets_values"] = [
            "disable", "enable", "disable",
            pose_preprocess_resolution,
            "yolox_l.onnx",
            "dw-ll_ucoco_384_bs5.torchscript.pt",
            "disable"
        ]
        dw_pose_id = str(node_id)
    else:
        dw_pose_id = None

    # DWPreprocessor for FACE - detect_face=enable, detect_body=enable, detect_hand=enable
    if enable_face_preprocess:
        node_id = 17
        nodes[str(node_id)] = {
            "class_type": "DWPreprocessor",
            "inputs": {
                "image": [video_scale_id, 0],
                "resolution": pose_preprocess_resolution,
            },
            "_meta": {"title": "DWPreprocessor (Face)"},
        }
        # widget_values: [detect_hand, detect_body, detect_face, resolution, bbox_detector, pose_estimator, scale_stick]
        nodes[str(node_id)]["widgets_values"] = [
            "enable", "enable", "enable",
            pose_preprocess_resolution,
            "yolox_l.onnx",
            "dw-ll_ucoco_384_bs5.torchscript.pt",
            "disable"
        ]
        dw_face_id = str(node_id)
    else:
        dw_face_id = None

    # ============================================================
    # 7. CHARACTER MASKING (Mix mode only) - SAM2 + PointsEditor
    # ============================================================
    if mode == "mix":
        # DownloadAndLoadSAM2Model - required inputs: model, segmentor, device, precision
        node_id = 18
        nodes[str(node_id)] = {
            "class_type": "DownloadAndLoadSAM2Model",
            "inputs": {
                "model": sam2_model_name,
                "segmentor": "video",
                "device": "cuda",
                "precision": "fp16",
            },
            "_meta": {"title": "Download and Load SAM2 Model"},
        }
        sam2_loader_id = str(node_id)

        # PointsEditor for character selection (needs first frame as bg_image)
        # Get first frame from video - requires length parameter
        node_id = 19
        nodes[str(node_id)] = {
            "class_type": "ImageFromBatch",
            "inputs": {
                "image": [get_video_components_id, 0],
                "batch_index": 0,
                "length": 1,
            },
            "_meta": {"title": "Get First Frame for PointsEditor"},
        }
        first_frame_id = str(node_id)

        node_id = 20
        points_store = points_positive or '{"positive":[{"x":256,"y":256}],"negative":[{"x":0,"y":0}]}'
        # PointsEditor requires: points_store, coordinates, neg_coordinates, bbox_store, bboxes, bbox_format, width, height, normalize
        # coordinates and neg_coordinates are derived from points_store
        nodes[str(node_id)] = {
            "class_type": "PointsEditor",
            "inputs": {
                "bg_image": [first_frame_id, 0],
                "points_store": points_store,
                "coordinates": '[{"x":256,"y":256}]',  # default from points_store positive
                "neg_coordinates": '[{"x":0,"y":0}]',  # default from points_store negative
                "bbox_store": '[{}]',
                "bboxes": '[{}]',
                "bbox_format": "xyxy",
                "width": 512,
                "height": 512,
                "normalize": False,
            },
            "_meta": {"title": "Points Editor (Character Selection)"},
        }
        points_editor_id = str(node_id)

        # Sam2Segmentation - requires: sam2_model, image, keep_model_loaded
        node_id = 21
        nodes[str(node_id)] = {
            "class_type": "Sam2Segmentation",
            "inputs": {
                "sam2_model": [sam2_loader_id, 0],
                "image": [video_scale_id, 0],
                "keep_model_loaded": False,
                "coordinates_positive": [points_editor_id, 0],  # positive_coords
                "coordinates_negative": [points_editor_id, 1] if points_negative else None,
            },
            "_meta": {"title": "SAM2 Segmentation (Character Mask)"},
        }
        sam2_seg_id = str(node_id)

        # GrowMask - requires: mask, expand, tapered_corners
        node_id = 22
        nodes[str(node_id)] = {
            "class_type": "GrowMask",
            "inputs": {
                "mask": [sam2_seg_id, 0],
                "expand": 10,
                "tapered_corners": True,
            },
            "_meta": {"title": "Grow Mask"},
        }
        grow_mask_id = str(node_id)

        # BlockifyMask (align to 32px blocks) - requires: masks, block_size
        node_id = 23
        nodes[str(node_id)] = {
            "class_type": "BlockifyMask",
            "inputs": {
                "masks": [grow_mask_id, 0],
                "block_size": 32,
            },
            "_meta": {"title": "Blockify Mask"},
        }
        blockify_mask_id = str(node_id)

        # DrawMaskOnImage for preview (optional)
        node_id = 24
        nodes[str(node_id)] = {
            "class_type": "DrawMaskOnImage",
            "inputs": {
                "image": [video_scale_id, 0],
                "mask": [blockify_mask_id, 0],
            },
            "_meta": {"title": "Draw Mask Preview"},
        }
        # We don't use this output in the main graph

        character_mask_id = blockify_mask_id
        background_video_id = video_scale_id  # Scaled video as background
    else:
        character_mask_id = None
        background_video_id = None

    # ============================================================
    # 8. WANANIMATETOVIDEO (Core generation node)
    # ============================================================
    node_id = 25
    wananimate_inputs: Dict[str, Any] = {
        "positive": [positive_clip_id, 0],
        "negative": [negative_clip_id, 0],
        "vae": [vae_loader_id, 0],
        "width": width,
        "height": height,
        "length": length,
        "batch_size": 1,
        "continue_motion_max_frames": continue_motion_max_frames,
        "video_frame_offset": video_frame_offset,
    }
    if clip_vision_encode_id:
        wananimate_inputs["clip_vision_output"] = [clip_vision_encode_id, 0]
    if ref_image_loader_id:
        wananimate_inputs["reference_image"] = [ref_image_loader_id, 0]
    if dw_face_id:
        wananimate_inputs["face_video"] = [dw_face_id, 0]
    if dw_pose_id:
        wananimate_inputs["pose_video"] = [dw_pose_id, 0]
    if mode == "mix":
        wananimate_inputs["background_video"] = [background_video_id, 0]
        wananimate_inputs["character_mask"] = [character_mask_id, 0]
    # continue_motion is for chaining - omitted for single segment

    nodes[str(node_id)] = {
        "class_type": "WanAnimateToVideo",
        "inputs": wananimate_inputs,
        "_meta": {"title": "WanAnimateToVideo (Mix Mode)" if mode == "mix" else "WanAnimateToVideo (Move Mode)"},
    }
    wananimate_id = str(node_id)

    # ============================================================
    # 9. SAMPLER
    # ============================================================
    node_id = 26
    nodes[str(node_id)] = {
        "class_type": "KSamplerAdvanced",
        "inputs": {
            "model": [model_sampling_id, 0],
            "positive": [wananimate_id, 0],  # WanAnimateToVideo outputs conditioning
            "negative": [wananimate_id, 1],  # WanAnimateToVideo outputs negative conditioning
            "latent_image": [wananimate_id, 2],  # WanAnimateToVideo outputs latent
            "add_noise": "enable",
            "noise_seed": seed_payload["value"],
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "start_at_step": 0,
            "end_at_step": 10000,
            "return_with_leftover_noise": "disable",
            "control_after_generate": seed_payload["control_after_generate"],
        },
        "_meta": {"title": "KSampler (Advanced)"},
    }
    sampler_id = str(node_id)

    # ============================================================
    # 10. DECODE & SAVE
    # ============================================================
    node_id = 27
    nodes[str(node_id)] = {
        "class_type": "VAEDecodeTiled",
        "inputs": {
            "samples": [sampler_id, 0],
            "vae": [vae_loader_id, 0],
            "tile_size": 512,
            "overlap": 64,
            "temporal_size": 64,
            "temporal_overlap": 8,
        },
        "_meta": {"title": "VAE Decode (Tiled)"},
    }
    decode_id = str(node_id)

    # Create video with audio in a single node
    node_id = 28
    nodes[str(node_id)] = {
        "class_type": "CreateVideo",
        "inputs": {
            "images": [decode_id, 0],
            "fps": fps,
            "audio": [get_video_components_id, 1],  # audio output
        },
        "_meta": {"title": "Create Video with Audio"},
    }
    create_video_id = str(node_id)

    node_id = 29
    nodes[str(node_id)] = {
        "class_type": "SaveVideo",
        "inputs": {
            "video": [create_video_id, 0],
            "filename_prefix": filename_prefix,
            "format": "auto",
            "codec": "auto",
        },
        "_meta": {"title": "Save Video"},
    }

    return nodes


def build_wan22_animate_workflow_ext(
    prompt: str,
    negative_prompt: Optional[str] = None,
    width: int = GenerationDefaults.WIDTH,
    height: int = GenerationDefaults.HEIGHT,
    length: int = 81,
    fps: float = GenerationDefaults.FPS,
    steps: int = GenerationDefaults.STEPS,
    cfg: float = GenerationDefaults.CFG,
    shift: float = GenerationDefaults.SHIFT,
    seed: Optional[int] = None,
    randomize_seed: bool = GenerationDefaults.RANDOMIZE_SEED,
    sampler_name: str = GenerationDefaults.SAMPLER.value,
    scheduler: str = GenerationDefaults.SCHEDULER.value,
    reference_image: Optional[str] = None,
    reference_video: Optional[str] = None,
    mode: Literal["mix", "move"] = "mix",
    filename_prefix: str = "video/wan22_animate",
    resolution_preset: Optional[str] = None,
    use_gguf: bool = True,
    lora_lightx2v_strength: float = 1.0,
    lora_relight_strength: float = 1.0,
    continue_motion_max_frames: int = 5,
    video_frame_offset: int = 0,
    pose_preprocess_resolution: int = 512,
    enable_face_preprocess: bool = True,
    enable_pose_preprocess: bool = True,
    sam2_model_name: str = "sam2_hiera_base_plus.safetensors",
    points_positive: Optional[str] = None,
    points_negative: Optional[str] = None,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Build Wan 2.2 Animate workflow with extended output summary."""
    workflow = build_wan22_animate_workflow(
        prompt=prompt,
        negative_prompt=negative_prompt,
        width=width,
        height=height,
        length=length,
        fps=fps,
        steps=steps,
        cfg=cfg,
        shift=shift,
        seed=seed,
        randomize_seed=randomize_seed,
        sampler_name=sampler_name,
        scheduler=scheduler,
        reference_image=reference_image,
        reference_video=reference_video,
        mode=mode,
        filename_prefix=filename_prefix,
        resolution_preset=resolution_preset,
        use_gguf=use_gguf,
        lora_lightx2v_strength=lora_lightx2v_strength,
        lora_relight_strength=lora_relight_strength,
        continue_motion_max_frames=continue_motion_max_frames,
        video_frame_offset=video_frame_offset,
        pose_preprocess_resolution=pose_preprocess_resolution,
        enable_face_preprocess=enable_face_preprocess,
        enable_pose_preprocess=enable_pose_preprocess,
        sam2_model_name=sam2_model_name,
        points_positive=points_positive,
        points_negative=points_negative,
    )

    summary = {
        "mode": mode,
        "width": width,
        "height": height,
        "length": length,
        "fps": fps,
        "steps": steps,
        "cfg": cfg,
        "shift": shift,
        "seed": seed,
        "model": UNET_MODEL_GGUF_Q4 if use_gguf else UNET_MODEL_FP8,
        "use_gguf": use_gguf,
        "reference_image": reference_image,
        "reference_video": reference_video,
        "lora_lightx2v_strength": lora_lightx2v_strength,
        "lora_relight_strength": lora_relight_strength if mode == "mix" else 0.0,
        "continue_motion_max_frames": continue_motion_max_frames,
        "video_frame_offset": video_frame_offset,
        "pose_preprocess_resolution": pose_preprocess_resolution,
        "enable_face_preprocess": enable_face_preprocess,
        "enable_pose_preprocess": enable_pose_preprocess,
        "node_count": len(workflow),
    }

    return workflow, summary


def get_wan22_animate_template() -> Dict[str, Any]:
    """Get a Wan 2.2 Animate workflow template with placeholder values."""
    return build_wan22_animate_workflow(
        prompt="placeholder",
        negative_prompt="",
        width=GenerationDefaults.WIDTH,
        height=GenerationDefaults.HEIGHT,
        length=81,
        fps=GenerationDefaults.FPS,
        steps=GenerationDefaults.STEPS,
        cfg=GenerationDefaults.CFG,
        shift=GenerationDefaults.SHIFT,
        seed=0,
        randomize_seed=False,
        sampler_name=GenerationDefaults.SAMPLER.value,
        scheduler=GenerationDefaults.SCHEDULER.value,
        reference_image="character_ref.png",
        reference_video="motion_ref.mp4",
        mode="mix",
        use_gguf=True,
        lora_lightx2v_strength=1.0,
        lora_relight_strength=1.0,
        continue_motion_max_frames=5,
        video_frame_offset=0,
        pose_preprocess_resolution=512,
        enable_face_preprocess=True,
        enable_pose_preprocess=True,
        sam2_model_name="sam2_hiera_base_plus.safetensors",
        points_positive=None,
        points_negative=None,
    )


def describe_workflow(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """Summarise a built workflow for UI display / logging."""
    wananimate = None
    for node_id, node in workflow.items():
        if node.get("class_type") == "WanAnimateToVideo":
            wananimate = node
            break

    inputs = wananimate.get("inputs", {}) if wananimate else {}
    sampler = None
    for node_id, node in workflow.items():
        if node.get("class_type") in ("KSampler", "KSamplerAdvanced"):
            sampler = node.get("inputs", {})
            break

    save = None
    for node_id, node in workflow.items():
        if node.get("class_type") == "SaveVideo":
            save = node.get("inputs", {})
            break

    mode = "mix" if "background_video" in inputs else "move"

    return {
        "mode": mode,
        "width": inputs.get("width"),
        "height": inputs.get("height"),
        "length": inputs.get("length"),
        "steps": sampler.get("steps") if sampler else None,
        "cfg": sampler.get("cfg") if sampler else None,
        "sampler_name": sampler.get("sampler_name") if sampler else None,
        "scheduler": sampler.get("scheduler") if sampler else None,
        "seed": sampler.get("noise_seed") if sampler else None,
        "shift": None,  # Would need to trace ModelSamplingSD3
        "filename_prefix": save.get("filename_prefix") if save else None,
        "node_count": len(workflow),
        "has_reference_image": "reference_image" in inputs,
        "has_reference_video": True,  # Required
        "has_character_mask": "character_mask" in inputs,
        "has_background_video": "background_video" in inputs,
    }


def validate_workflow(workflow: Dict[str, Any]) -> List[str]:
    """Return a list of structural problems in a built workflow."""
    errors: List[str] = []

    # Required nodes for WAN 2.2 Animate (base)
    required_nodes = ["1", "2", "3", "4", "5", "8", "9", "12", "13", "25", "26", "27", "28", "29"]
    for node_id in required_nodes:
        if node_id not in workflow:
            errors.append(f"Workflow missing required node {node_id}")

    # Mix mode additional required nodes
    wananimate_node = workflow.get("25", {})
    if wananimate_node.get("inputs", {}).get("character_mask") is not None:
        mix_required = ["18", "19", "20", "21", "22", "23"]
        for node_id in mix_required:
            if node_id not in workflow:
                errors.append(f"Mix mode workflow missing required node {node_id}")

    referenced: set[str] = set()
    wananimate_id = "25"

    for node_id, node in workflow.items():
        if not isinstance(node, dict):
            errors.append(f"Node {node_id} is not an object")
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            errors.append(f"Node {node_id} has no inputs")
            continue

        class_type = node.get("class_type", "")

        # Check LoadImage nodes have non-empty image
        if class_type == "LoadImage":
            img = inputs.get("image", "")
            if not img or not str(img).strip():
                errors.append(f"LoadImage node {node_id} has empty image input")

        # Check LoadVideo
        if class_type == "LoadVideo":
            vid = inputs.get("file", "")
            if not vid or not str(vid).strip():
                errors.append(f"LoadVideo node {node_id} has empty video input")

        # Check model/vae/clip name inputs are not empty
        if class_type in ("UNETLoader", "UnetLoaderGGUF"):
            unet_name = inputs.get("unet_name", "")
            if not unet_name or not str(unet_name).strip():
                errors.append(f"{class_type} node {node_id} has empty model name")
        elif class_type == "CLIPLoader":
            clip_name = inputs.get("clip_name", "")
            if not clip_name or not str(clip_name).strip():
                errors.append(f"CLIPLoader node {node_id} has empty clip_name")
        elif class_type == "VAELoader":
            vae_name = inputs.get("vae_name", "")
            if not vae_name or not str(vae_name).strip():
                errors.append(f"VAELoader node {node_id} has empty vae_name")
        elif class_type == "CLIPVisionLoader":
            clip_name = inputs.get("clip_name", "")
            if not clip_name or not str(clip_name).strip():
                errors.append(f"CLIPVisionLoader node {node_id} has empty clip_name")
        elif class_type == "DownloadAndLoadSAM2Model":
            for req in ("model", "segmentor", "device", "precision"):
                val = inputs.get(req, "")
                if not val or not str(val).strip():
                    errors.append(f"DownloadAndLoadSAM2Model node {node_id} missing required input: {req}")
        elif class_type == "ImageFromBatch":
            length_val = inputs.get("length", "")
            if not length_val or not str(length_val).strip():
                errors.append(f"ImageFromBatch node {node_id} missing required input: length")
        elif class_type == "PointsEditor":
            for req in ("points_store", "coordinates", "neg_coordinates", "bbox_store", "bboxes", "bbox_format", "width", "height", "normalize"):
                val = inputs.get(req)
                if val is None or val == "":
                    errors.append(f"PointsEditor node {node_id} missing required input: {req}")
        elif class_type == "Sam2Segmentation":
            if "keep_model_loaded" not in inputs:
                errors.append(f"Sam2Segmentation node {node_id} missing required input: keep_model_loaded")
        elif class_type == "GrowMask":
            for req in ("expand", "tapered_corners"):
                if req not in inputs:
                    errors.append(f"GrowMask node {node_id} missing required input: {req}")
        elif class_type == "BlockifyMask":
            if "block_size" not in inputs:
                errors.append(f"BlockifyMask node {node_id} missing required input: block_size")

        # Collect references
        for key, value in inputs.items():
            if isinstance(value, list) and len(value) == 2 and all(
                isinstance(part, (str, int)) for part in value
            ):
                referenced.add(value[0])

    # Check dangling references
    for node_id in referenced:
        if node_id not in workflow:
            errors.append(f"Dangling link reference: [{node_id}, 0] not defined")

    # Check for exactly one WanAnimateToVideo node
    wananimate_nodes = [k for k, v in workflow.items()
                        if isinstance(v, dict) and v.get("class_type") == "WanAnimateToVideo"]
    if len(wananimate_nodes) != 1:
        errors.append(f"Expected exactly 1 WanAnimateToVideo node, found {len(wananimate_nodes)}")

    # Check sampler references WanAnimateToVideo
    sampler_node = None
    for node_id, node in workflow.items():
        if node.get("class_type") in ("KSampler", "KSamplerAdvanced"):
            sampler_node = node
            break

    if sampler_node:
        pos_ref = sampler_node.get("inputs", {}).get("positive", [])
        neg_ref = sampler_node.get("inputs", {}).get("negative", [])
        latent_ref = sampler_node.get("inputs", {}).get("latent_image", [])
        if pos_ref != [wananimate_id, 0]:
            errors.append(f"Sampler positive should reference WanAnimateToVideo[{wananimate_id}, 0], got {pos_ref}")
        if neg_ref != [wananimate_id, 1]:
            errors.append(f"Sampler negative should reference WanAnimateToVideo[{wananimate_id}, 1], got {neg_ref}")
        if latent_ref != [wananimate_id, 2]:
            errors.append(f"Sampler latent should reference WanAnimateToVideo[{wananimate_id}, 2], got {latent_ref}")

    return errors


def workflow_to_json(workflow: Dict[str, Any]) -> str:
    """Serialise a workflow for storage in the database."""
    return json.dumps(workflow, ensure_ascii=False)


__all__ = [
    "UNET_MODEL_FP8",
    "UNET_MODEL_GGUF_Q4",
    "TEXT_ENCODER",
    "VAE_MODEL",
    "CLIP_VISION_MODEL",
    "LORA_LIGHTX2V",
    "LORA_RELIGHT",
    "RESOLUTION_PRESETS",
    "build_wan22_animate_workflow",
    "build_wan22_animate_workflow_ext",
    "get_wan22_animate_template",
    "describe_workflow",
    "validate_workflow",
    "workflow_to_json",
    "normalize_length",
    "normalize_resolution",
    "WorkflowBuildError",
]