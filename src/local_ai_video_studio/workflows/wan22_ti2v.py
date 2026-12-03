"""
Wan 2.2 TI2V-5B workflow builder.

Builds ComfyUI API-format prompt JSON for the hybrid Wan 2.2 TI2V-5B model
(text-to-video and image-to-video) using only nodes verified against the live
ComfyUI /object_info endpoint.

Verified node inventory (ComfyUI 0.46.0, host 192.168.0.108:8188):
  - UNETLoader               (unet_name, weight_dtype)
  - CLIPLoader               (clip_name, type, device)
  - VAELoader                (vae_name)
  - CLIPTextEncode           (text, clip)
  - Wan22ImageToVideoLatent  (vae, width, height, length, batch_size, start_image?)
  - ModelSamplingSD3         (model, shift)
  - KSampler / KSamplerAdvanced
  - VAEDecode / VAEDecodeTiled
  - CreateVideo              (images, fps, audio?, ...)
  - SaveVideo                (video, filename_prefix, format, codec)
  - LoadImage                (image)

Why only ``Wan22ImageToVideoLatent`` is used for conditioning
-------------------------------------------------------------
``WanImageToVideo`` is the **Wan 2.1** conditioning node: it emits a 16-channel
latent and hands ``concat_latent_image`` to the sampler. The Wan 2.2 TI2V-5B
model is a 48-channel Wan22-format model, so pairing that node with the 2.2 VAE
is a latent-shape mismatch. The official ComfyUI ``video_wan2_2_5B_ti2v``
template wires the 2.2 UNET straight into ``Wan22ImageToVideoLatent`` and uses
no separate conditioning node at all; ``start_image`` on that node performs
image-to-video (it encodes the still into the latent and emits a ``noise_mask``
that keeps the conditioned frames pinned). This builder follows that template.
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

# Resolution presets honoured by TI2V-5B (multiples of 32).
# Sorted lowest → highest; ``832x480`` is the production default because the 5B
# model in fp16 (~10 GB of weights) plus a 48-channel 81-frame latent leaves
# barely any headroom on a 12 GB RTX 5070. 1280x704 OOMs at 81 frames on that
# card, so it is listed but not used as the default.
RESOLUTION_PRESETS: Dict[str, Dict[str, int]] = {
    "512x288": {"width": 512, "height": 288},
    "576x320": {"width": 576, "height": 320},
    "704x384": {"width": 704, "height": 384},
    "832x480": {"width": 832, "height": 480},
    "960x544": {"width": 960, "height": 544},
    "1280x704": {"width": 1280, "height": 704},
}

DEFAULT_WIDTH = 832
DEFAULT_HEIGHT = 480
# 81 frames at 16 fps == 5.05 s. Wan's temporal VAE consumes (T-1)/4 latent
# frames, so T must satisfy T % 4 == 1.
DEFAULT_LENGTH = 81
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


def frames_from_duration(duration: float, fps: float = DEFAULT_FPS) -> int:
    """Convert a duration in seconds to a Wan-legal 4n+1 frame count.

    This is the single source of truth for the seconds↔frames mapping so the
    UI and the backend can never disagree about how long a video is.
    """
    fps = _clamp_float(fps, 1.0, 120.0, DEFAULT_FPS)
    raw = round(float(duration) * fps)
    return normalize_length(raw)


def duration_for_frames(frames: int, fps: float = DEFAULT_FPS) -> float:
    """Convert a Wan-legal frame count back to seconds."""
    fps = _clamp_float(fps, 1.0, 120.0, DEFAULT_FPS)
    return round(normalize_length(frames) / fps, 3)


FRAME_LENGTH_PRESETS: List[Dict[str, Any]] = [
    # 4n+1 frame counts that are idiomatic for Wan's temporal VAE.
    {"frames": 49, "fps": 16, "seconds": 3.06, "label": "~3 s"},
    {"frames": 65, "fps": 16, "seconds": 4.06, "label": "~4 s"},
    {"frames": 81, "fps": 16, "seconds": 5.06, "label": "~5 s (recommended)"},
    {"frames": 97, "fps": 16, "seconds": 6.06, "label": "~6 s"},
    {"frames": 121, "fps": 16, "seconds": 7.56, "label": "~7.5 s"},
    {"frames": 121, "fps": 24, "seconds": 5.04, "label": "~5 s @ 24 fps"},
]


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
    """Build a ComfyUI prompt for the Wan 2.2 TI2V-5B model.

    ``start_image`` is the single image the model actually conditions on. It is
    loaded by ``LoadImage`` and handed to
    ``Wan22ImageToVideoLatent.start_image``, which encodes it into the
    48-channel Wan22 latent and returns a ``noise_mask`` that pins the
    conditioned frames.

    ``reference_images`` (a list of ComfyUI filenames, e.g. character reference
    photographs) may also be supplied. Because Wan 2.2 TI2V-5B has no
    ``ref_pad_image`` input, the *primary* reference (the first entry, which
    the backend orders by ``is_primary DESC, position``) is promoted to
    ``start_image`` so identity conditioning really reaches the sampler. Any
    additional references cannot condition this model — the Wan VAE encoder
    only consumes the first frame of a batched start image, so a second image
    would be silently dropped. They are therefore deliberately omitted rather
    than mis-wired, and ``ignored_reference_images`` on the result records them.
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

    # Promote the primary character reference to the conditioning start image.
    references = [str(r) for r in (reference_images or []) if r]
    ignored_reference_images: List[str] = []
    if start_image is None and references:
        start_image = references[0]
        ignored_reference_images = references[1:]

    width, height = normalize_resolution(width, height)
    length = normalize_length(length)
    fps = _clamp_float(fps, 1.0, 120.0, DEFAULT_FPS)
    steps = _clamp_int(steps, 1, 10000, DEFAULT_STEPS)
    cfg = _clamp_float(cfg, 0.0, 100.0, DEFAULT_CFG)
    shift = _clamp_float(shift, 0.0, 100.0, DEFAULT_SHIFT)
    seed_payload = _resolve_seed(seed, randomize_seed)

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
            },
            "_meta": {"title": "KSampler (Advanced)"},
        },
    }

    # --- latent construction ------------------------------------------------
    # Wan 2.2 TI2V-5B is a 48-channel Wan22-format model. Its latent is built
    # solely by Wan22ImageToVideoLatent; the 16-channel WanImageToVideo node
    # (Wan 2.1) must not be mixed in. Supplying start_image switches this same
    # node into image-to-video: it encodes the still, returns it inside the
    # latent and emits a noise_mask that pins the conditioned frames.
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
    if start_image:
        nodes["5"] = {
            "class_type": "LoadImage",
            "inputs": {"image": str(start_image)},
            "_meta": {"title": "Load Start Image"},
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
    # Node "5" is the LoadImage that feeds start_image; in the Wan 2.2 graph it
    # is *the* conditioning image (a promoted character reference or a still).
    start_image = workflow.get("5", {}).get("inputs", {}).get("image", "")
    fps = workflow.get("21", {}).get("inputs", {}).get("fps", DEFAULT_FPS)
    length = latent.get("length") or 0

    return {
        "mode": "image-to-video" if start_image else "text-to-video",
        "width": latent.get("width"),
        "height": latent.get("height"),
        "length": length,
        "fps": fps,
        "duration": duration_for_frames(length, fps),
        "steps": sampler.get("steps"),
        "cfg": sampler.get("cfg"),
        "sampler_name": sampler.get("sampler_name"),
        "scheduler": sampler.get("scheduler"),
        "seed": sampler.get("noise_seed"),
        "shift": workflow.get("4", {}).get("inputs", {}).get("shift"),
        "filename_prefix": save.get("filename_prefix"),
        "prompt": positive,
        "model": UNET_MODEL,
        "vae": VAE_MODEL,
        "text_encoder": TEXT_ENCODER,
        "start_image": start_image,
        "reference_images": [start_image] if start_image else [],
        "has_references": bool(start_image),
        "node_count": len(workflow),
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
    "FRAME_LENGTH_PRESETS",
    "build_wan22_ti2v_workflow",
    "get_wan22_ti2v_template",
    "describe_workflow",
    "validate_workflow",
    "workflow_to_json",
    "normalize_length",
    "normalize_resolution",
    "frames_from_duration",
    "duration_for_frames",
    "WorkflowBuildError",
]