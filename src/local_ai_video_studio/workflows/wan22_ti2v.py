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
  - ModelSamplingSD3      (model, shift)
  - KSampler / KSamplerAdvanced
  - VAEDecodeTiled / VAEDecode
  - CreateVideo           (images, fps, audio?, ...)
  - SaveVideo             (video, filename_prefix, format, codec)
  - LoadImage             (image)

Note on multi-reference handling:
  - Wan22ImageToVideoLatent accepts only a single start_image (batch_size=1)
  - The *primary* reference (first entry, or an explicit start_image) is the single
    image the model conditions on; extra references are reported via
    'ignored_reference_images' and are NOT wired into the graph
  - WanPhantomSubjectToVideo and WanAnimate2ToVideo are NOT compatible with TI2V-5B
    (they are for different Wan variants)
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

# Import defaults from unified config (single source of truth)
from local_ai_video_studio.generation_config import (
    GenerationDefaults,
    ResolutionPreset,
)

# ---------------------------------------------------------------------------
# Model filenames — discovered via ComfyUI /object_info on this server.
# ---------------------------------------------------------------------------
UNET_MODEL = "wan2.2_ti2v_5B_fp16.safetensors"
TEXT_ENCODER = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
VAE_MODEL = "wan2.2_vae.safetensors"

# Resolution presets honoured by TI2V-5B (multiples of 32).
#
# Measured on ComfyUI 0.46.0 + wan2.2_ti2v_5B_fp16 (RTX 5070 12 GB): sub-480p
# resolutions are unstable — identical prompts/seeds repeatedly produced
# posterised, banded output (576x320, 512x288, 256x256 showed it most; some
# runs at 576x320 were clean, others at the same seed were not). From 480p up
# the same prompts and seeds rendered cleanly every time. Only 480p..1080p is
# therefore offered, with 832x480 (the resolution every verified clean run
# used) as the default.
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
    """Constrain width/height to Wan-safe multiples of 32."""
    w = _clamp_int(width, 32, 16384, GenerationDefaults.WIDTH)
    h = _clamp_int(height, 32, 16384, GenerationDefaults.HEIGHT)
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
    width: int = GenerationDefaults.WIDTH,
    height: int = GenerationDefaults.HEIGHT,
    length: int = GenerationDefaults.LENGTH,
    fps: float = GenerationDefaults.FPS,
    steps: int = GenerationDefaults.STEPS,
    cfg: float = GenerationDefaults.CFG,
    shift: float = GenerationDefaults.SHIFT,
    seed: Optional[int] = None,
    randomize_seed: bool = GenerationDefaults.RANDOMIZE_SEED,
    sampler_name: str = GenerationDefaults.SAMPLER.value,
    scheduler: str = GenerationDefaults.SCHEDULER.value,
    start_image: Optional[str] = None,
    reference_images: Optional[List[str]] = None,
    filename_prefix: str = "video/local_ai_video_studio",
    resolution_preset: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an API-format ComfyUI prompt for Wan 2.2 TI2V-5B.

    ``start_image`` (a ComfyUI input filename) is the *only* image the model
    conditions on: it is loaded via LoadImage and fed into
    ``Wan22ImageToVideoLatent.start_image``, which encodes it into the 48-channel
    Wan 2.2 latent and emits a noise mask pinning the conditioned frames.
    Without it the workflow performs text-to-video.

    ``reference_images`` is a list of ComfyUI filenames (e.g. character
    references). The *primary* reference is the first entry, which is promoted
    to ``start_image`` when no explicit ``start_image`` was supplied.
    ``Wan22ImageToVideoLatent`` accepts only a single image (batch_size=1), so
    any further references are NOT wired into the graph; they are reported via
    ``build_wan22_ti2v_workflow_ext`` as ``ignored_reference_images`` rather
    than being silently discarded.

    Negative prompt semantics:
    - None (default): Use system default negative prompt
    - "" (empty string): Explicit empty negative prompt (no negative conditioning)
    - "text": Use the provided negative prompt

    Args:
        prompt: Positive text prompt (required)
        negative_prompt: Negative prompt (see semantics above)
        width: Target video width (multiple of 32)
        height: Target video height (multiple of 32)
        length: Number of frames (4n+1 format)
        fps: Output video FPS
        steps: Denoising steps
        cfg: Classifier-free guidance scale
        shift: Shift value for model sampling
        seed: Random seed (None or negative = randomize)
        randomize_seed: Whether to randomize the seed if fixed
        sampler_name: Sampler algorithm name
        scheduler: Scheduler type
        start_image: ComfyUI filename for explicit start image (I2V mode)
        reference_images: List of ComfyUI filenames for reference images
        filename_prefix: Output filename prefix
        resolution_preset: Optional preset name (e.g., "832x480")

    Returns:
        Dict representing the ComfyUI workflow nodes

    Raises:
        WorkflowBuildError: If prompt is empty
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
    fps = _clamp_float(fps, 1.0, 120.0, GenerationDefaults.FPS)
    steps = _clamp_int(steps, 1, 10000, GenerationDefaults.STEPS)
    cfg = _clamp_float(cfg, 0.0, 100.0, GenerationDefaults.CFG)
    shift = _clamp_float(shift, 0.0, 100.0, GenerationDefaults.SHIFT)
    seed_payload = _resolve_seed(seed, randomize_seed)

    # Normalize reference_images to a list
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
                "text": (
                    negative_prompt
                    if negative_prompt is not None
                    else ""
                ),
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
                "positive": ["6", 0],
                "negative": ["7", 0],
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
                "control_after_generate": seed_payload["control_after_generate"],
            },
            "_meta": {"title": "KSampler (Advanced)"},
        },
    }

    # --- reference / start image resolution -----------------------------
    reference_images = reference_images or []
    conditioning_image = start_image
    if conditioning_image is None and reference_images:
        conditioning_image = reference_images[0]

    # References beyond the primary one are NOT wired into the graph: Wan 2.2
    # TI2V-5B conditions on a single image. They are reported through
    # build_wan22_ti2v_workflow_ext as ``ignored_reference_images``.
    #
    # The primary image is loaded exactly once, as node "5". Any additional
    # reference keeps a LoadImage node so ComfyUI validates the filename, but it
    # is deliberately left unconnected.
    extra_references = [r for r in reference_images if r != conditioning_image]
    for i, ref_img in enumerate(extra_references):
        nodes[str(50 + i)] = {
            "class_type": "LoadImage",
            "inputs": {"image": str(ref_img)},
            "_meta": {"title": f"Load Reference Image {i + 1}"},
        }

    # --- latent construction ------------------------------------------------
    nodes["12"] = {
        "class_type": "Wan22ImageToVideoLatent",
        "inputs": {
            "vae": ["3", 0],
            "width": width,
            "height": height,
            "length": length,
            "batch_size": 1,
        },
        "_meta": {"title": "Wan 2.2 TI2V Latent"},
    }
    if conditioning_image:
        nodes["5"] = {
            "class_type": "LoadImage",
            "inputs": {"image": str(conditioning_image)},
            "_meta": {"title": "Load Conditioning Image"},
        }
        nodes["12"]["inputs"]["start_image"] = ["5", 0]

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


def build_wan22_ti2v_workflow_ext(
    prompt: str,
    negative_prompt: Optional[str] = None,
    width: int = GenerationDefaults.WIDTH,
    height: int = GenerationDefaults.HEIGHT,
    length: int = GenerationDefaults.LENGTH,
    fps: float = GenerationDefaults.FPS,
    steps: int = GenerationDefaults.STEPS,
    cfg: float = GenerationDefaults.CFG,
    shift: float = GenerationDefaults.SHIFT,
    seed: Optional[int] = None,
    randomize_seed: bool = GenerationDefaults.RANDOMIZE_SEED,
    sampler_name: str = GenerationDefaults.SAMPLER.value,
    scheduler: str = GenerationDefaults.SCHEDULER.value,
    start_image: Optional[str] = None,
    reference_images: Optional[List[str]] = None,
    filename_prefix: str = "video/local_ai_video_studio",
    resolution_preset: Optional[str] = None,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Build Wen 2.2 TI2V workflow with extended output.

    Same as build_wan22_ti2v_workflow but returns a tuple of (nodes, summary)
    where summary contains metadata about the build process.

    Returns:
        Tuple of (workflow_nodes, summary_dict) where summary_dict contains:
            - 'conditioning_image': The ComfyUI filename used for start_image
            - 'ignored_reference_images': List of reference images that were ignored
              (only when > 1 reference provided, due to Wan22ImageToVideoLatent
              limitation of batch_size=1)
            - 'total_references': Total number of references processed
    """
    # Build the workflow using the standard builder
    workflow = build_wan22_ti2v_workflow(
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
        start_image=start_image,
        reference_images=reference_images,
        filename_prefix=filename_prefix,
        resolution_preset=resolution_preset,
    )

    # Compute summary
    ref_list = reference_images or []
    total_refs = len(ref_list)
    conditioning_image = None
    ignored = []

    if start_image:
        # Explicit start_image takes precedence
        conditioning_image = start_image
        # All reference_images are ignored since start_image is used
        ignored = ref_list
    elif ref_list:
        # First reference becomes the conditioning image
        conditioning_image = ref_list[0]
        # Wan22ImageToVideoLatent conditions on a single image, so every
        # reference after the first is ignored (reported, not silently dropped).
        if total_refs > 1:
            ignored = ref_list[1:]

    summary = {
        "conditioning_image": conditioning_image,
        "ignored_reference_images": ignored,
        "total_references": total_refs,
    }

    return workflow, summary


def get_wan22_ti2v_template() -> Dict[str, Any]:
    """Get a Wan 2.2 TI2V workflow template with placeholder values.

    Returns:
        Workflow JSON template that can be used as a base
    """
    # Build with a placeholder prompt
    return build_wan22_ti2v_workflow(
        prompt="placeholder",
        negative_prompt="",
        width=GenerationDefaults.WIDTH,
        height=GenerationDefaults.HEIGHT,
        length=GenerationDefaults.LENGTH,
        fps=GenerationDefaults.FPS,
        steps=GenerationDefaults.STEPS,
        cfg=GenerationDefaults.CFG,
        shift=GenerationDefaults.SHIFT,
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

    # Separate primary conditioning image from additional references
    primary_image = None
    reference_images = []
    for node_id, node in workflow.items():
        if node.get("class_type") == "LoadImage":
            img = node.get("inputs", {}).get("image", "")
            if not img or img == "placeholder":
                continue
            if node_id == "5":
                # This is the primary conditioning image (start_image)
                primary_image = img
            else:
                # Additional references (nodes 50, 51, ...)
                reference_images.append(img)

    # Mode: I2V if primary conditioning image exists, T2V otherwise
    mode = "image-to-video" if primary_image is not None else "text-to-video"

    return {
        "mode": mode,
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
        "primary_image": primary_image,
        "reference_images": reference_images,
        "has_primary_image": primary_image is not None,
        "has_references": len(reference_images) > 0 or primary_image is not None,
    }


def validate_workflow(workflow: Dict[str, Any]) -> List[str]:
    """Return a list of structural problems in a built workflow.

    Validates:
        - All required inputs are present for key nodes
        - No dangling references
        - Exactly one latent node (node 12)
        - No incompatible node types (WanImageToVideo has 16 channels, incompatible with Wan 2.2)
        - LoadImage nodes have non-empty image inputs
        - Sampler references latent, not conditioning

    Returns:
        List of error messages (empty if valid)
    """
    errors: List[str] = []

    # Required nodes for WAN 2.2 TI2V
    required_nodes = ["1", "2", "3", "6", "7", "10", "12", "20", "21", "22"]
    for node_id in required_nodes:
        if node_id not in workflow:
            errors.append(f"Workflow missing required node {node_id}")

    referenced: set[str] = set()
    latent_node_id = "12"
    conditioning_node_id = "11"

    for node_id, node in workflow.items():
        if not isinstance(node, dict):
            errors.append(f"Node {node_id} is not an object")
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            errors.append(f"Node {node_id} has no inputs")
            continue

        # Check class_type
        class_type = node.get("class_type", "")

        # Detect incompatible WanImageToVideo (Wan 2.1, 16 channels)
        if class_type == "WanImageToVideo":
            errors.append(
                f"Node {node_id}: WanImageToVideo is incompatible with Wan 2.2 TI2V-5B "
                "(this node expects 16-channel latent, Wan 2.2 requires 48 channels). "
                "Use Wan22ImageToVideoLatent instead."
            )

        # Check for required inputs in key nodes
        # ComfyUI links can be [node_id, output_index] where output_index can be str or int
        for key, value in inputs.items():
            if isinstance(value, list) and len(value) == 2 and all(
                isinstance(part, (str, int)) for part in value
            ):
                referenced.add(value[0])

        # Check LoadImage nodes have non-empty image
        if class_type == "LoadImage":
            img = inputs.get("image", "")
            if not img or not str(img).strip():
                errors.append(f"LoadImage node {node_id} has empty image input")

        # Check model/vae/clip name inputs are not empty
        if class_type == "UNETLoader":
            unet_name = inputs.get("unet_name", "")
            if not unet_name or not str(unet_name).strip():
                errors.append(f"UNETLoader node {node_id} has empty unet_name")
        elif class_type == "CLIPLoader":
            clip_name = inputs.get("clip_name", "")
            if not clip_name or not str(clip_name).strip():
                errors.append(f"CLIPLoader node {node_id} has empty clip_name")
        elif class_type == "VAELoader":
            vae_name = inputs.get("vae_name", "")
            if not vae_name or not str(vae_name).strip():
                errors.append(f"VAELoader node {node_id} has empty vae_name")

    # Check dangling references
    for node_id in referenced:
        if node_id not in workflow:
            errors.append(f"Dangling link reference: [{node_id}, 0] not defined")

    # Check for exactly one latent node
    latent_nodes = [k for k, v in workflow.items() 
                    if isinstance(v, dict) and v.get("class_type") == "Wan22ImageToVideoLatent"]
    if len(latent_nodes) != 1:
        errors.append(f"Expected exactly 1 Wan22ImageToVideoLatent node, found {len(latent_nodes)}")

    # Check sampler references latent node, not conditioning
    sampler_node = workflow.get("10", {})
    if sampler_node.get("class_type") in ("KSampler", "KSamplerAdvanced"):
        latent_ref = sampler_node.get("inputs", {}).get("latent_image", [])
        if latent_ref != ["12", 0]:
            errors.append(
                f"Sampler node 10 should reference latent node 12, "
                f"got {latent_ref}"
            )

    # Ensure SaveVideo and decode nodes exist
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
    "build_wan22_ti2v_workflow_ext",
    "get_wan22_ti2v_template",
    "describe_workflow",
    "validate_workflow",
    "workflow_to_json",
    "normalize_length",
    "normalize_resolution",
    "WorkflowBuildError",
]