"""
Unified Generation Configuration Contract

This module defines the single canonical configuration schema for video generation,
shared across Frontend, API, Backend Job Processing, and Workflow Builders.

All generation parameters flow through this contract to ensure traceability
and prevent silent overrides or ignored settings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator


class SamplerName(str, Enum):
    """Supported sampler algorithms for WAN 2.2"""
    UNI_PC = "uni_pc"
    EULER = "euler"
    EULER_ANCESTRAL = "euler_ancestral"
    DPM_PP_2M = "dpmpp_2m"
    DPM_PP_2M_SDE = "dpmpp_2m_sde"
    DPM_PP_SDE = "dpmpp_sde"
    DDIM = "ddim"
    LCM = "lcm"


class MotionTransferMode(str, Enum):
    """Motion transfer modes for Wan 2.2 Animate"""
    MOVE = "move"  # Pose transfer - animate character with source video motion
    MIX = "mix"    # Character replacement - replace person in video (EXPERIMENTAL)


class SchedulerType(str, Enum):
    """Supported schedulers for WAN 2.2"""
    SIMPLE = "simple"
    NORMAL = "normal"
    KARRAS = "karras"
    EXPONENTIAL = "exponential"
    POLYEXPONENTIAL = "polyexponential"
    SGM_UNIFORM = "sgm_uniform"
    AYS_SDE = "ays_sde"


class ResolutionPreset(str, Enum):
    """Supported resolution presets for WAN 2.2 TI2V-5B (480p+ only)"""
    P_480 = "832x480"
    P_544 = "960x544"
    P_704 = "1280x704"


# Default values - single source of truth
class GenerationDefaults:
    """Centralized default values for all generation parameters"""
    # Base defaults (TI2V-5B)
    WIDTH = 832
    HEIGHT = 480
    LENGTH = 49
    FPS = 16.0
    STEPS = 20
    CFG = 5.0
    SHIFT = 8.0
    SAMPLER = SamplerName.UNI_PC
    SCHEDULER = SchedulerType.SIMPLE
    SEED: Optional[int] = None
    RANDOMIZE_SEED = True
    NEGATIVE_PROMPT: Optional[str] = None  # None = use system default, "" = explicit empty
    RESOLUTION_PRESET: Optional[ResolutionPreset] = None

    # Mode-specific overrides for Wan 2.2 Animate
    # Validated Move mode (LightX2V distilled): 4 steps, cfg=1.0, 5s@16fps=81 frames
    @classmethod
    def for_mode(cls, mode: Optional[MotionTransferMode], workflow_id: str) -> "GenerationDefaults":
        """Return defaults adjusted for the specific mode/workflow."""
        if workflow_id == "wan22_animate" and mode == MotionTransferMode.MOVE:
            # Move mode with LightX2V distillation LoRA
            return cls(
                WIDTH=832,
                HEIGHT=480,
                LENGTH=81,
                FPS=16.0,
                STEPS=4,
                CFG=1.0,
                SHIFT=8.0,
                SAMPLER=SamplerName.UNI_PC,
                SCHEDULER=SchedulerType.SIMPLE,
                SEED=None,
                RANDOMIZE_SEED=True,
                NEGATIVE_PROMPT=None,
                RESOLUTION_PRESET=None,
            )
        if workflow_id == "wan22_animate" and mode == MotionTransferMode.MIX:
            # Mix mode (experimental) - uses more steps, standard CFG
            return cls(
                WIDTH=832,
                HEIGHT=480,
                LENGTH=81,
                FPS=16.0,
                STEPS=20,
                CFG=5.0,
                SHIFT=8.0,
                SAMPLER=SamplerName.UNI_PC,
                SCHEDULER=SchedulerType.SIMPLE,
                SEED=None,
                RANDOMIZE_SEED=True,
                NEGATIVE_PROMPT=None,
                RESOLUTION_PRESET=None,
            )
        # Default: TI2V-5B base defaults
        return cls()

    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


class GenerationConfigBase(BaseModel):
    """
    Base generation configuration with all supported parameters.
    
    This is the canonical contract. All layers (Frontend, API, Job, Builder)
    must use this or a compatible subset.
    """
    # Required
    prompt: str = Field(..., min_length=1, max_length=8192, description="Positive prompt")
    
    # Optional with explicit semantics
    negative_prompt: Optional[str] = Field(
        default=None,
        description="Negative prompt. None = system default, '' = explicit empty, 'text' = custom"
    )
    
    # Resolution
    width: Optional[int] = Field(
        default=None, ge=64, le=2048,
        description="Target width (will be clamped to multiple of 32)"
    )
    height: Optional[int] = Field(
        default=None, ge=64, le=2048,
        description="Target height (will be clamped to multiple of 32)"
    )
    resolution_preset: Optional[ResolutionPreset] = Field(
        default=None, description="Resolution preset (overrides width/height)"
    )
    
    # Video parameters
    length: Optional[int] = Field(
        default=None, ge=1, le=16384,
        description="Number of frames (will be normalized to 4n+1)"
    )
    fps: Optional[float] = Field(
        default=None, ge=0.1,
        description="Output video FPS (clamped to 1-120)"
    )
    
    # Sampling parameters
    steps: Optional[int] = Field(
        default=None, ge=1,
        description="Denoising steps (clamped to 1-10000)"
    )
    cfg: Optional[float] = Field(
        default=None, ge=0.0,
        description="Classifier-free guidance scale (clamped to 0-100)"
    )
    seed: Optional[int] = Field(
        default=None, ge=-1,
        description="Random seed. None or -1 = randomize"
    )
    randomize_seed: Optional[bool] = Field(
        default=None,
        description="Whether to randomize seed after generation"
    )
    
    # WAN-specific advanced parameters
    shift: Optional[float] = Field(
        default=None, ge=0.0,
        description="Model sampling shift (WAN-specific, clamped to 0-100)"
    )
    sampler_name: Optional[SamplerName] = Field(
        default=None, description="Sampler algorithm"
    )
    scheduler: Optional[SchedulerType] = Field(
        default=None, description="Scheduler type"
    )
    
    # Conditioning
    character_id: Optional[int] = Field(
        default=None, ge=1,
        description="Character ID for reference images"
    )
    scene_id: Optional[int] = Field(
        default=None, ge=1,
        description="Scene ID for context (future use)"
    )
    workflow_id: str = Field(
        default="wan22_ti2v", min_length=1,
        description="Workflow identifier"
    )
    
    # Motion Transfer (Wan 2.2 Animate)
    motion_transfer_mode: Optional[MotionTransferMode] = Field(
        default=None, description="Motion transfer mode: 'move' (pose transfer) or 'mix' (character replacement)"
    )
    reference_video_id: Optional[int] = Field(
        default=None, ge=1, description="Reference video ID for motion source"
    )
    reference_image_id: Optional[int] = Field(
        default=None, ge=1, description="Reference image ID for character identity"
    )
    
    # Project context
    project_id: int = Field(..., ge=1, description="Project ID")
    
    @field_validator("negative_prompt", mode="before")
    @classmethod
    def _normalize_negative_prompt(cls, v: Any) -> Optional[str]:
        """Preserve explicit empty string vs None distinction"""
        if v is None:
            return None
        if isinstance(v, str):
            return v  # Keep empty string as-is
        return str(v)
    
    @field_validator("seed", mode="before")
    @classmethod
    def _normalize_seed(cls, v: Any) -> Optional[int]:
        """Normalize seed: empty/None/-1 -> None (random)"""
        if v is None or v == "" or v == -1:
            return None
        if isinstance(v, str):
            try:
                v = int(v)
            except ValueError:
                return None
        if v < 0:
            return None
        return v
    
    @model_validator(mode="after")
    def _validate_resolution_preset(self) -> "GenerationConfigBase":
        """If resolution_preset is set, it takes precedence over width/height"""
        if self.resolution_preset and (self.width is not None or self.height is not None):
            # Preset wins - width/height will be overridden in normalization
            pass
        return self
    
    model_config = {
        "use_enum_values": True,
        "validate_assignment": True,
    }


class GenerationConfig(GenerationConfigBase):
    """
    Complete generation configuration with resolved defaults and normalization.
    
    This is the internal representation used after validation and default resolution.
    All values are guaranteed to be valid and within acceptable ranges.
    """
    # Resolved values (never None after resolution)
    width: int = Field(default=GenerationDefaults.WIDTH)
    height: int = Field(default=GenerationDefaults.HEIGHT)
    length: int = Field(default=GenerationDefaults.LENGTH)
    fps: float = Field(default=GenerationDefaults.FPS)
    steps: int = Field(default=GenerationDefaults.STEPS)
    cfg: float = Field(default=GenerationDefaults.CFG)
    shift: float = Field(default=GenerationDefaults.SHIFT)
    sampler_name: SamplerName = Field(default=GenerationDefaults.SAMPLER)
    scheduler: SchedulerType = Field(default=GenerationDefaults.SCHEDULER)
    seed: Optional[int] = Field(default=None)  # None means randomize
    randomize_seed: bool = Field(default=GenerationDefaults.RANDOMIZE_SEED)
    negative_prompt: Optional[str] = Field(default=None)  # Preserves None vs "" distinction
    
    # Motion Transfer (Wan 2.2 Animate)
    motion_transfer_mode: Optional[MotionTransferMode] = Field(default=None)
    reference_video_id: Optional[int] = Field(default=None)
    reference_image_id: Optional[int] = Field(default=None)
    
    # Metadata
    normalization_log: List[str] = Field(default_factory=list)
    validation_warnings: List[str] = Field(default_factory=list)
    
    @classmethod
    def from_base(cls, base: GenerationConfigBase) -> "GenerationConfig":
        """Create resolved config from base config, applying defaults and normalization"""
        # Determine mode-specific defaults
        mode_defaults = GenerationDefaults.for_mode(base.motion_transfer_mode, base.workflow_id)
        
        config = cls(
            prompt=base.prompt,
            negative_prompt=base.negative_prompt,
            project_id=base.project_id,
            workflow_id=base.workflow_id,
            character_id=base.character_id,
            scene_id=base.scene_id,
            motion_transfer_mode=base.motion_transfer_mode,
            reference_video_id=base.reference_video_id,
            reference_image_id=base.reference_image_id,
        )
        
        # Apply resolution preset first
        if base.resolution_preset:
            preset_value = base.resolution_preset.value if isinstance(base.resolution_preset, ResolutionPreset) else str(base.resolution_preset)
            preset_map = {
                "832x480": (832, 480),
                "960x544": (960, 544),
                "1280x704": (1280, 704),
            }
            config.width, config.height = preset_map[preset_value]
            config.resolution_preset = base.resolution_preset
            config.normalization_log.append(f"Resolution preset {preset_value} applied")
        else:
            config.width = base.width or mode_defaults.WIDTH
            config.height = base.height or mode_defaults.HEIGHT
            config.resolution_preset = base.resolution_preset
        
        # Normalize resolution to multiples of 32 (Wan2.2 Animate requires multiples of 16, TI2V multiples of 32)
        resolution_multiple = 16 if base.workflow_id == "wan22_animate" else 32
        config.width = max(resolution_multiple, (config.width // resolution_multiple) * resolution_multiple)
        config.height = max(resolution_multiple, (config.height // resolution_multiple) * resolution_multiple)
        if base.width is not None and config.width != base.width:
            config.normalization_log.append(f"Width clamped from {base.width} to {config.width} (multiple of {resolution_multiple})")
        if base.height is not None and config.height != base.height:
            config.normalization_log.append(f"Height clamped from {base.height} to {config.height} (multiple of {resolution_multiple})")
        
        # Length normalization to 4n+1
        config.length = base.length or mode_defaults.LENGTH
        remainder = (config.length - 1) % 4
        if remainder:
            original = config.length
            config.length += 4 - remainder
            config.normalization_log.append(f"Length normalized from {original} to {config.length} (4n+1)")
        
        # Apply remaining defaults (use is not None to allow 0 as valid value)
        config.fps = base.fps if base.fps is not None else mode_defaults.FPS
        config.steps = base.steps if base.steps is not None else mode_defaults.STEPS
        config.cfg = base.cfg if base.cfg is not None else mode_defaults.CFG
        config.shift = base.shift if base.shift is not None else mode_defaults.SHIFT
        config.sampler_name = base.sampler_name if base.sampler_name is not None else mode_defaults.SAMPLER
        config.scheduler = base.scheduler if base.scheduler is not None else mode_defaults.SCHEDULER
        config.seed = base.seed  # Can be None
        config.randomize_seed = base.randomize_seed if base.randomize_seed is not None else mode_defaults.RANDOMIZE_SEED
        config.negative_prompt = base.negative_prompt  # Preserves None vs ""
        
        # Clamp values to valid ranges
        config.fps = max(1.0, min(120.0, config.fps))
        config.steps = max(1, min(10000, config.steps))
        config.cfg = max(0.0, min(100.0, config.cfg))
        config.shift = max(0.0, min(100.0, config.shift))
        
        # Log which defaults were applied
        if base.motion_transfer_mode:
            mode_str = base.motion_transfer_mode.value if hasattr(base.motion_transfer_mode, 'value') else str(base.motion_transfer_mode)
            config.normalization_log.append(f"Mode-specific defaults applied: {mode_str} (steps={config.steps}, cfg={config.cfg}, length={config.length})")
        
        return config
    
    def to_builder_params(self) -> Dict[str, Any]:
        """Convert to parameters for workflow builder"""
        params = {
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "width": self.width,
            "height": self.height,
            "length": self.length,
            "fps": self.fps,
            "steps": self.steps,
            "cfg": self.cfg,
            "seed": self.seed,
            "randomize_seed": self.randomize_seed,
            "shift": self.shift,
            "sampler_name": self.sampler_name.value if isinstance(self.sampler_name, SamplerName) else self.sampler_name,
            "scheduler": self.scheduler.value if isinstance(self.scheduler, SchedulerType) else self.scheduler,
            "resolution_preset": self.resolution_preset.value if isinstance(self.resolution_preset, ResolutionPreset) else self.resolution_preset,
        }
        # Add motion transfer specific parameters
        if self.motion_transfer_mode:
            params["mode"] = self.motion_transfer_mode.value if isinstance(self.motion_transfer_mode, MotionTransferMode) else self.motion_transfer_mode
        # Note: reference_video_id and reference_image_id are database IDs, not ComfyUI filenames.
        # The caller must resolve IDs to ComfyUI filenames before passing to the builder.
        return params
    
    def to_api_response(self) -> Dict[str, Any]:
        """Serialize for API response with metadata"""
        return {
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "width": self.width,
            "height": self.height,
            "length": self.length,
            "fps": self.fps,
            "steps": self.steps,
            "cfg": self.cfg,
            "seed": self.seed,
            "randomize_seed": self.randomize_seed,
            "shift": self.shift,
            "sampler_name": self.sampler_name.value if isinstance(self.sampler_name, SamplerName) else self.sampler_name,
            "scheduler": self.scheduler.value if isinstance(self.scheduler, SchedulerType) else self.scheduler,
            "resolution_preset": self.resolution_preset.value if isinstance(self.resolution_preset, ResolutionPreset) else self.resolution_preset,
            "character_id": self.character_id,
            "scene_id": self.scene_id,
            "workflow_id": self.workflow_id,
            "project_id": self.project_id,
            "motion_transfer_mode": self.motion_transfer_mode.value if isinstance(self.motion_transfer_mode, MotionTransferMode) else self.motion_transfer_mode,
            "reference_video_id": self.reference_video_id,
            "reference_image_id": self.reference_image_id,
            "normalization_log": self.normalization_log,
            "validation_warnings": self.validation_warnings,
        }


def create_generation_config(
    prompt: str,
    project_id: int,
    **kwargs
) -> GenerationConfig:
    """Factory function to create a GenerationConfig from raw parameters"""
    base = GenerationConfigBase(prompt=prompt, project_id=project_id, **kwargs)
    return GenerationConfig.from_base(base)