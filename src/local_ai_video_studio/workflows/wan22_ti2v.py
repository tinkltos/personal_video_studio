"""
Wan 2.2 TI2V-5B workflow builder.

Builds ComfyUI API-format prompt JSON for the hybrid Wan 2.2 TI2V-5B model
(text-to-video and image-to-video) using only nodes verified against the live
ComfyUI /object_info endpoint.

Verified node inventory (ComfyUI 0.46.0, host 192.168.0.108:8188):
  - UNETLoader            (unet_name, weight_dtype)
  - CLIPLoader            (clip_name, type, device)
  - VAELoader             (vae_name)
  - CLIPTextEncode        (text, clip)
  - Wan22ImageToVideoLatent (vae, width, height, length, batch_size, start_image?)
  - WanImageToVideo       (positive, negative, vae, width, height, length,
                           batch_size, clip_vision_output?, start_image?, ref_pad_image?)
  - ModelSamplingSD3      (model, shift)
  - KSampler / KSamplerAdvanced
  - VAEDecodeTiled / VAEDecode
  - CreateVideo           (images, fps, audio?, ...)
  - SaveVideo             (video, filename_prefix, format, codec)
  - LoadImage             (image)
  - ImageBatch            (image1, image2) - deprecated but available
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Model filenames — discovered via ComfyUI /object_info on this server.
# ---------------------------------------------------------------------------
UNET_MODEL = "wan2.2_ti2v_5B_fp16.safetensors"
TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
VAE_MODEL = "wan2.2_vae.safetensors"

# Resolution presets honoured by TI2V-5B (multples of 32).
RESOLUTION_PRESETS: Dict[str, Dict[str, int]] = {
    "576x320": {"width": 576, "height": 320},
    "640x352": {"width": 640, "height": 352},
    "704x384": {"width": 704, "height": 384},
    "832x480": {"width": 832, "height": 480},
    "960x544": {"width": 960, "height": 544},
    "1280x704": {"width": 1280, "height": 704},
}

DEFAULT_WIDTH = 704
DEFAULT_HEIGHT = 384
DEFAULT_LENGTH = 49          # frames (4n+1 form for Wan temporal VAE)
DEFAULT_FPS = 16.0
DEFAULT_STEPS = 20
DEFAULT_CFG = 5.0
DEFAULT_SHIFT = 8.0
DEFAULT_SAMPLER = "uni_pc"
DEFAULT_SCHEDULER = "simple"
DEFAULT_NEGATIVE_PROMPT = (
    "色调艳丽，过曝，静态，模糊，低分辨率，低质量，变形，畸形，残缺，多余肢体，"
    "水印，字幕，文字，logo，噪点，最差质量"
)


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
    value = _clamp_int(length, 1, 16384, DEFAULT_LENGTH)
    remainder = (value - 1) % 4
    if remainder:
        value += 4 - remainder
    return value


def normalize_resolution(width: Any, height: Any) -> tuple[int, int]:
    """Constrain width/height to Wan-safe multiples of 32."""
    w = _clamp_int(width, 32, 16384, DEFAULT_WIDTH)
    h = _clamp_int(height, 32, 16384, DEFAULT_HEIGHT)
    w = max(32, (w // 32) * 32)
    h = max(32, (h // 32) * 32)
    return w, h


def _resolve_seed(seed: Optional[int], randomize: bool) -> Dict[str, Any]:
    """Return seed payload plus the control_after_generate flag value."""
    if seed is None or seed < 0:
        return {"value": 0, "control_after_generate": "randomize"}
    return {"value": int(seed), "control_after_generate": "randomize" if randomize else "fixed"}


def build_wan22_ti2v_workflow(
    prompt: str,
    negative_prompt: Optional[str] = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    length: int = DEFAULT_LENGTH,
    fps: float = DEFAULT_FPS,
    steps: int = DEFAULT_STEPS,
    cfg: float = DEFAULT_CFG,
    shift: float = DEFAULT_SHIFT,
    seed: Optional[int] = None,
    randomize_seed: bool = True,
    sampler_name: str = DEFAULT_SAMPLER,
    scheduler: str = DEFAULT_SCHEDULER,
    start_image: Optional[str] = None,
    reference_images: Optional[List[str]] = None,
    filename_prefix: str = "video/local_ai_video_studio",
    resolution_preset: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an API-format ComfyUI prompt for Wan 2.2 TI2V-5B.

    When ``start_image`` (a ComfyUI input filename) is supplied, the image is
    loaded via LoadImage and fed into Wan22ImageToVideoLatent for image-to-video.
    Without it the workflow performs text-to-video.

    When ``reference_images`` is supplied, each reference is loaded via LoadImage
    and wired appropriately (start_image -> latent node, ref_pad_image -> identity
    conditioning, additional images via ImageBatch if available).
    """
    if not prompt or not str(prompt).strip():
        raise WorkflowBuildError("A positive prompt is required")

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
    fps = _clamp_float(fps, 1.0, 120.0, DEFAULT_FPS)
    steps = _clamp_int(steps, 1, 10000, DEFAULT_STEPS)
    cfg = _clamp_float(cfg, 0.0, 100.0, DEFAULT_CFG)
    shift = _clamp_float(shift, 0.0, 100.0, DEFAULT_SHIFT)
    seed_payload = _resolve_seed(seed, randomize_seed)

    # Normalize reference_images to a list
    reference_images = reference_images or []

    nodes: Dict[str, Any] = {
        # --- model loaders -------------------------------------------------
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": UNET_MODEL,
                "weight_dtype": "default",
            },
            "_meta": {"title": "Load Diffusion Model (Wan 2.2 TI2V-5B)"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": TEXT_ENCODER,
                "type": "wan",
                "device": "default",
            },
            "_meta": {"title": "Load CLIP (UMt5 XXL FP8)"},
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {
                "vae_name": VAE_MODEL,
            },
            "_meta": {"title": "Load VAE (Wan 2.2)"},
        },
        # --- conditioning ---------------------------------------------------
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": str(prompt).strip(), "clip": ["2", 0]},
            "_meta": {"title": "Positive Prompt"},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": negative_prompt if negative_prompt else DEFAULT_NEGATIVE_PROMPT,
                "clip": ["2", 0],
            },
            "_meta": {"title": "Negative Prompt"},
        },
        # --- sampler configuration -----------------------------------------
        "4": {
            "class_type": "ModelSamplingSD3",
            "inputs": {"model": ["1", 0], "shift": shift},
            "_meta": {"title": "Model Sampling Shift"},
        },
        # --- sampler --------------------------------------------------------
        "10": {
            "class_type": "KSamplerAdvanced",
            "inputs": {
                "model": ["4", 0],
                "positive": ["11", 0],
                "negative": ["11", 1],
                "latent_image": ["12", 0],
                "add_noise": "enable",
                "noise_seed": seed_payload["value"],
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "start_at_step": 0,
                "end_at_step": 10000,
                "return_with_leftover_noise": "disable",
            },
            "_meta": {"title": "KSampler (Advanced)"},
        },
    }

    # --- Handle reference images ---
    load_image_nodes = {}
    start_image_node_id = None
    ref_pad_image_node_id = None

    if reference_images:
        for i, ref_img in enumerate(reference_images):
            node_id = str(50 + i)  # Use 50+ for reference LoadImage nodes
            load_image_nodes[node_id] = {
                "class_type": "LoadImage",
                "inputs": {"image": str(ref_img)},
                "_meta": {"title": f"Load Reference Image {i + 1}"},
            }
            # Nodes must be part of the returned graph, not just bookkeeping.
            nodes[node_id] = load_image_nodes[node_id]

        start_image_node_id = "50"  # First reference image node

    # --- latent construction ------------------------------------------------
    if start_image:
        # Image-to-video: load the still and feed it to the Wan 2.2 latent node.
        nodes["5"] = {
            "class_type": "LoadImage",
            "inputs": {"image": str(start_image)},
            "_meta": {"title": "Load Start Image"},
        }
        nodes["11"] = {
            "class_type": "WanImageToVideo",
            "inputs": {
                "positive": ["6", 0],
                "negative": ["7", 0],
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
                "start_image": ["5", 0],
            },
            "_meta": {"title": "Wan 2.2 Image to Video"},
        }
        nodes["12"] = {
            "class_type": "Wan22ImageToVideoLatent",
            "inputs": {
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
                "start_image": ["5", 0],
            },
            "_meta": {"title": "Wan 2.2 I2V Latent"},
        }
    elif reference_images:
        # Text-to-video with reference images as start_image for latent
        nodes["11"] = {
            "class_type": "WanImageToVideo",
            "inputs": {
                "positive": ["6", 0],
                "negative": ["7", 0],
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
            },
            "_meta": {"title": "Wan 2.2 Conditioning"},
        }
        nodes["12"] = {
            "class_type": "Wan22ImageToVideoLatent",
            "inputs": {
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
            },
            "_meta": {"title": "Wan 2.2 Empty Latent"},
        }
    else:
        # Text-to-video: noise-only latent.
        nodes["11"] = {
            "class_type": "WanImageToVideo",
            "inputs": {
                "positive": ["6", 0],
                "negative": ["7", 0],
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
            },
            "_meta": {"title": "Wan 2.2 Conditioning"},
        }
        nodes["12"] = {
            "class_type": "Wan22ImageToVideoLatent",
            "inputs": {
                "vae": ["3", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
            },
            "_meta": {"title": "Wan 2.2 Empty Latent"},
        }

    # --- Wire reference images into the workflow ---
    if reference_images:
        first_ref_node = start_image_node_id

        # First reference -> start_image on latent node (if no explicit start_image)
        if first_ref_node and not start_image:
            nodes["12"]["inputs"]["start_image"] = [first_ref_node, 0]

        # Always wire first reference to ref_pad_image on WanImageToVideo.
        # ref_pad_image fills the padding frames of the image conditioning with
        # this image instead of gray, anchoring identity without pinning frames.
        nodes["11"]["inputs"]["ref_pad_image"] = [first_ref_node, 0]

        # Additional references are batched with ImageBatch and their combined
        # tensor is wired to ref_pad_image, so no reference is discarded.
        # ImageBatch only declares image1/image2 inputs, so chaining batches is
        # the only way to combine more than two references.
        if len(reference_images) > 1:
            previous_output = [first_ref_node, 0]
            for i, node_id in enumerate(sorted(load_image_nodes, key=lambda n: int(n))[1:]):
                batch_node_id = str(60 + i)
                nodes[batch_node_id] = {
                    "class_type": "ImageBatch",
                    "inputs": {
                        "image1": previous_output,
                        "image2": [node_id, 0],
                    },
                    "_meta": {"title": f"ImageBatch (references {i + 1}+{i + 2})"},
                }
                previous_output = [batch_node_id, 0]

            # Wire the final batch to ref_pad_image
            nodes["11"]["inputs"]["ref_pad_image"] = previous_output

    # --- decode + save ------------------------------------------------------
    nodes["20"] = {
        "class_type": "VAEDecodeTiled",
        "inputs": {
            "samples": ["10", 0],
            "vae": ["3", 0],
            "tile_size": 512,
            "overlap": 64,
            "temporal_size": 64,
            "temporal_overlap": 8,
        },
        "_meta": {"title": "VAE Decode (Tiled)"},
    }
    nodes["21"] = {
        "class_type": "CreateVideo",
        "inputs": {"images": ["20", 0], "fps": fps},
        "_meta": {"title": "Create Video"},
    }
    nodes["22"] = {
        "class_type": "SaveVideo",
        "inputs": {
            "video": ["21", 0],
            "filename_prefix": filename_prefix,
            "format": "auto",
            "codec": "auto",
        },
        "_meta": {"title": "Save Video"},
    }

    return nodes


def get_wan22_ti2v_template() -> Dict[str, Any]:
    """Get a Wan 2.2 TI2V workflow template with placeholder values.
    
    Returns:
        Workflow JSON template that can be used as a base
    """
    # Build with a placeholder prompt
    return build_wan22_ti2v_workflow(
        prompt="placeholder",
        negative_prompt="",
        width=DEFAULT_WIDTH,
        height=DEFAULT_HEIGHT,
        length=DEFAULT_LENGTH,
        fps=DEFAULT_FPS,
        steps=DEFAULT_STEPS,
        cfg=DEFAULT_CFG,
        shift=DEFAULT_SHIFT,
        seed=0,
        randomize_seed=False,
    )


def describe_workflow(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """Summarise a built workflow for UI display / logging."""
    latent = workflow.get("12", {}).get("inputs", {})
    sampler = workflow.get("10", {}).get("inputs", {})
    save = workflow.get("22", {}).get("inputs", {})
    positive = workflow.get("6", {}).get("inputs", {}).get("text", "")
    has_image = "5" in workflow
    
    # Check for reference images
    reference_images = []
    for node_id, node in workflow.items():
        if node.get("class_type") == "LoadImage" and node_id != "5":
            img = node.get("inputs", {}).get("image", "")
            if img and img != "placeholder":
                reference_images.append(img)
    
    return {
        "mode": "image-to-video" if has_image else "text-to-video",
        "width": latent.get("width"),
        "height": latent.get("height"),
        "length": latent.get("length"),
        "steps": sampler.get("steps"),
        "cfg": sampler.get("cfg"),
        "sampler_name": sampler.get("sampler_name"),
        "scheduler": sampler.get("scheduler"),
        "seed": sampler.get("noise_seed"),
        "shift": workflow.get("4", {}).get("inputs", {}).get("shift"),
        "filename_prefix": save.get("filename_prefix"),
        "prompt": positive,
        "node_count": len(workflow),
        "reference_images": reference_images,
        "has_references": len(reference_images) > 0,
    }


def validate_workflow(workflow: Dict[str, Any]) -> List[str]:
    """Return a list of structural problems in a built workflow."""
    errors: List[str] = []

    referenced: set[str] = set()
    for node_id, node in workflow.items():
        if not isinstance(node, dict):
            errors.append(f"Node {node_id} is not an object")
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            errors.append(f"Node {node_id} has no inputs")
            continue
        for key, value in inputs.items():
            if isinstance(value, list) and len(value) == 2 and all(
                isinstance(part, str) for part in value
            ):
                referenced.add(value[0])
            
            # Check LoadImage nodes have non-empty image
            if node.get("class_type") == "LoadImage":
                img = inputs.get("image", "")
                if not img or not str(img).strip():
                    errors.append(f"LoadImage node {node_id} has empty image input")

    for node_id in referenced:
        if node_id not in workflow:
            errors.append(f"Dangling link reference: [{node_id}, 0] not defined")

    # Exactly one output/sink node is required.
    if "22" not in workflow:
        errors.append("Workflow has no SaveVideo output node")

    if "10" not in workflow:
        errors.append("Workflow has no sampler node")

    return errors


def workflow_to_json(workflow: Dict[str, Any]) -> str:
    """Serialise a workflow for storage in the database."""
    return json.dumps(workflow, ensure_ascii=False)


__all__ = [
    "UNET_MODEL",
    "TEXT_ENCODER",
    "VAE_MODEL",
    "RESOLUTION_PRESETS",
    "build_wan22_ti2v_workflow",
    "get_wan22_ti2v_template",
    "describe_workflow",
    "validate_workflow",
    "workflow_to_json",
    "normalize_length",
    "normalize_resolution",
    "WorkflowBuildError",
]