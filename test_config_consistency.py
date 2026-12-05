#!/usr/bin/env python3
"""
Configuration Consistency Tests

Verifies that:
1. Mode-specific defaults are correctly applied
2. Frontend Move_DEFAULTS match backend GenerationDefaults.for_mode(MOVE)
3. Explicit overrides are respected
4. No silent default substitution occurs
"""
import sys
sys.path.insert(0, '/Users/taras/Documents/local-ai-video-studio/src')

from local_ai_video_studio.generation_config import (
    GenerationDefaults,
    GenerationConfig,
    GenerationConfigBase,
    MotionTransferMode,
    ResolutionPreset,
    SamplerName,
    SchedulerType,
)

def test_move_mode_defaults():
    """Test Move mode uses LightX2V validated defaults (4 steps, cfg=1.0, 81 frames)"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.steps == 4, f"Move steps: expected 4, got {resolved.steps}"
    assert resolved.cfg == 1.0, f"Move cfg: expected 1.0, got {resolved.cfg}"
    assert resolved.length == 81, f"Move length: expected 81, got {resolved.length}"
    assert resolved.fps == 16.0, f"Move fps: expected 16.0, got {resolved.fps}"
    assert resolved.width == 832, f"Move width: expected 832, got {resolved.width}"
    assert resolved.height == 480, f"Move height: expected 480, got {resolved.height}"
    assert resolved.sampler_name == SamplerName.UNI_PC
    assert resolved.scheduler == SchedulerType.SIMPLE
    assert resolved.shift == 8.0
    assert resolved.randomize_seed == True
    
    # Check log contains mode info
    assert any("move" in log and "steps=4" in log for log in resolved.normalization_log)
    
    print("✅ Move mode defaults correct")

def test_mix_mode_defaults():
    """Test Mix mode uses standard defaults (20 steps, cfg=5.0, 81 frames)"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MIX,
        reference_video_id=1,
        reference_image_id=1,
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.steps == 20, f"Mix steps: expected 20, got {resolved.steps}"
    assert resolved.cfg == 5.0, f"Mix cfg: expected 5.0, got {resolved.cfg}"
    assert resolved.length == 81, f"Mix length: expected 81, got {resolved.length}"
    
    assert any("mix" in log and "steps=20" in log for log in resolved.normalization_log)
    
    print("✅ Mix mode defaults correct")

def test_ti2v_defaults_unchanged():
    """Test TI2V-5B defaults are unchanged (backwards compatibility)"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_ti2v",
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.steps == 20, f"TI2V steps: expected 20, got {resolved.steps}"
    assert resolved.cfg == 5.0, f"TI2V cfg: expected 5.0, got {resolved.cfg}"
    assert resolved.length == 49, f"TI2V length: expected 49, got {resolved.length}"
    assert resolved.fps == 16.0
    assert resolved.width == 832
    assert resolved.height == 480
    
    print("✅ TI2V defaults unchanged")

def test_explicit_overrides_respected():
    """Test that explicit user values are not silently replaced by defaults"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
        steps=10,      # Explicit override
        cfg=2.5,       # Explicit override
        length=121,    # Explicit override
        fps=24.0,      # Explicit override
        width=960,     # Explicit override
        height=544,    # Explicit override
        shift=10.0,    # Explicit override
        sampler_name=SamplerName.EULER,
        scheduler=SchedulerType.KARRAS,
        randomize_seed=False,
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.steps == 10, f"Override steps: expected 10, got {resolved.steps}"
    assert resolved.cfg == 2.5, f"Override cfg: expected 2.5, got {resolved.cfg}"
    assert resolved.length == 121, f"Override length: expected 121, got {resolved.length}"
    assert resolved.fps == 24.0, f"Override fps: expected 24.0, got {resolved.fps}"
    assert resolved.width == 960, f"Override width: expected 960, got {resolved.width}"
    assert resolved.height == 544, f"Override height: expected 544, got {resolved.height}"
    assert resolved.shift == 10.0, f"Override shift: expected 10.0, got {resolved.shift}"
    assert resolved.sampler_name == SamplerName.EULER
    assert resolved.scheduler == SchedulerType.KARRAS
    assert resolved.randomize_seed == False
    
    print("✅ Explicit overrides respected")

def test_resolution_preset_overrides():
    """Test resolution preset overrides width/height"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
        resolution_preset=ResolutionPreset.P_544,  # 960x544
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.width == 960
    assert resolved.height == 544
    assert resolved.resolution_preset == ResolutionPreset.P_544
    assert any("960x544" in log for log in resolved.normalization_log)
    
    print("✅ Resolution preset overrides work")

def test_resolution_clamping():
    """Test resolution clamping to valid multiples"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
        width=833,   # Not multiple of 16
        height=481,  # Not multiple of 16
    )
    resolved = GenerationConfig.from_base(config)
    
    # Wan2.2 Animate uses multiples of 16
    assert resolved.width == 832  # Clamped down to multiple of 16
    assert resolved.height == 480  # Clamped down to multiple of 16
    assert any("clamped" in log for log in resolved.normalization_log)
    
    print("✅ Resolution clamping works")

def test_length_normalization():
    """Test length normalization to 4n+1"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
        length=80,  # Not 4n+1
    )
    resolved = GenerationConfig.from_base(config)
    
    assert resolved.length == 81  # Normalized to 4n+1
    assert any("normalized" in log for log in resolved.normalization_log)
    
    print("✅ Length normalization works")

def test_negative_prompt_semantics():
    """Test None vs empty string vs custom negative prompt"""
    # None = system default
    config1 = GenerationConfigBase(
        prompt="test", project_id=1, workflow_id="wan22_ti2v",
        negative_prompt=None
    )
    resolved1 = GenerationConfig.from_base(config1)
    assert resolved1.negative_prompt is None
    
    # Empty string = explicit empty
    config2 = GenerationConfigBase(
        prompt="test", project_id=1, workflow_id="wan22_ti2v",
        negative_prompt=""
    )
    resolved2 = GenerationConfig.from_base(config2)
    assert resolved2.negative_prompt == ""
    
    # Custom text
    config3 = GenerationConfigBase(
        prompt="test", project_id=1, workflow_id="wan22_ti2v",
        negative_prompt="ugly, blurry"
    )
    resolved3 = GenerationConfig.from_base(config3)
    assert resolved3.negative_prompt == "ugly, blurry"
    
    print("✅ Negative prompt semantics preserved")

def test_frontend_move_defaults_match_backend():
    """Verify frontend MOVE_DEFAULTS constants match backend GenerationDefaults.for_mode(MOVE)"""
    # These are the values from frontend/src/pages/MotionTransfer.tsx MOVE_DEFAULTS
    frontend_defaults = {
        "width": 832,
        "height": 480,
        "length": 81,
        "fps": 16,
        "steps": 4,
        "cfg": 1.0,
        "shift": 8.0,
        "samplerName": "uni_pc",
        "scheduler": "simple",
        "randomizeSeed": True,
    }
    
    backend_defaults = GenerationDefaults.for_mode(MotionTransferMode.MOVE, "wan22_animate")
    
    assert frontend_defaults["width"] == backend_defaults.WIDTH
    assert frontend_defaults["height"] == backend_defaults.HEIGHT
    assert frontend_defaults["length"] == backend_defaults.LENGTH
    assert frontend_defaults["fps"] == backend_defaults.FPS
    assert frontend_defaults["steps"] == backend_defaults.STEPS
    assert frontend_defaults["cfg"] == backend_defaults.CFG
    assert frontend_defaults["shift"] == backend_defaults.SHIFT
    assert frontend_defaults["samplerName"] == backend_defaults.SAMPLER.value
    assert frontend_defaults["scheduler"] == backend_defaults.SCHEDULER.value
    assert frontend_defaults["randomizeSeed"] == backend_defaults.RANDOMIZE_SEED
    
    print("✅ Frontend MOVE_DEFAULTS match backend")

def test_to_builder_params_includes_all_resolved():
    """Test that to_builder_params includes all resolved values for workflow builder"""
    config = GenerationConfigBase(
        prompt="test",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=1,
        reference_image_id=1,
    )
    resolved = GenerationConfig.from_base(config)
    params = resolved.to_builder_params()
    
    required_keys = [
        "prompt", "negative_prompt", "width", "height", "length", "fps",
        "steps", "cfg", "seed", "randomize_seed", "shift",
        "sampler_name", "scheduler", "resolution_preset", "mode"
    ]
    
    for key in required_keys:
        assert key in params, f"Missing key in builder params: {key}"
    
    # Verify mode is included
    assert params["mode"] == "move"
    
    print("✅ to_builder_params includes all required keys")

def test_snapshot_records_effective_config():
    """Test that GenerationSnapshot would record the effective configuration"""
    config = GenerationConfigBase(
        prompt="test character dancing",
        project_id=1,
        workflow_id="wan22_animate",
        motion_transfer_mode=MotionTransferMode.MOVE,
        reference_video_id=42,
        reference_image_id=7,
        steps=4,
        cfg=1.0,
        length=81,
    )
    resolved = GenerationConfig.from_base(config)
    
    # These are the values that should be recorded in GenerationSnapshot
    sampler_str = resolved.sampler_name.value if hasattr(resolved.sampler_name, 'value') else str(resolved.sampler_name)
    scheduler_str = resolved.scheduler.value if hasattr(resolved.scheduler, 'value') else str(resolved.scheduler)
    mode_str = resolved.motion_transfer_mode.value if resolved.motion_transfer_mode and hasattr(resolved.motion_transfer_mode, 'value') else str(resolved.motion_transfer_mode)
    
    snapshot_fields = {
        "resolution": f"{resolved.width}x{resolved.height}",
        "fps": resolved.fps,
        "frame_count": resolved.length,
        "duration_seconds": resolved.length / resolved.fps,
        "steps": resolved.steps,
        "cfg": resolved.cfg,
        "sampler": sampler_str,
        "scheduler": scheduler_str,
        "shift": resolved.shift,
        "seed": resolved.seed or 0,
        "model_specific_params": {
            "motion_transfer_mode": mode_str,
            "reference_video_id": resolved.reference_video_id,
            "reference_image_id": resolved.reference_image_id,
        }
    }
    
    assert snapshot_fields["resolution"] == "832x480"
    assert snapshot_fields["steps"] == 4
    assert snapshot_fields["cfg"] == 1.0
    assert snapshot_fields["frame_count"] == 81
    assert snapshot_fields["model_specific_params"]["motion_transfer_mode"] == "move"
    assert snapshot_fields["model_specific_params"]["reference_video_id"] == 42
    assert snapshot_fields["model_specific_params"]["reference_image_id"] == 7
    
    print("✅ Snapshot records effective config correctly")

if __name__ == "__main__":
    test_move_mode_defaults()
    test_mix_mode_defaults()
    test_ti2v_defaults_unchanged()
    test_explicit_overrides_respected()
    test_resolution_preset_overrides()
    test_resolution_clamping()
    test_length_normalization()
    test_negative_prompt_semantics()
    test_frontend_move_defaults_match_backend()
    test_to_builder_params_includes_all_resolved()
    test_snapshot_records_effective_config()
    
    print("\n✅ All configuration consistency tests passed!")