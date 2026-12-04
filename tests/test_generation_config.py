"""
Tests for unified GenerationConfig contract.

These tests verify:
1. Negative prompt semantics: None (default) vs "" (explicit empty) vs "text" (custom)
2. All parameters propagate from API to workflow builder
3. Resolution presets override width/height
4. Length normalization to 4n+1
5. Width/height clamping to multiples of 32
6. Default values from GenerationDefaults
7. Validation and normalization logging
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from local_ai_video_studio.generation_config import (
    GenerationConfig,
    GenerationConfigBase,
    GenerationDefaults,
    ResolutionPreset,
    SamplerName,
    SchedulerType,
    create_generation_config,
)


class TestGenerationDefaults:
    """Test that default values are correctly defined"""

    def test_defaults_exist(self):
        assert GenerationDefaults.WIDTH == 832
        assert GenerationDefaults.HEIGHT == 480
        assert GenerationDefaults.LENGTH == 49
        assert GenerationDefaults.FPS == 16.0
        assert GenerationDefaults.STEPS == 20
        assert GenerationDefaults.CFG == 5.0
        assert GenerationDefaults.SHIFT == 8.0
        assert GenerationDefaults.SAMPLER == SamplerName.UNI_PC
        assert GenerationDefaults.SCHEDULER == SchedulerType.SIMPLE
        assert GenerationDefaults.SEED is None
        assert GenerationDefaults.RANDOMIZE_SEED is True
        assert GenerationDefaults.NEGATIVE_PROMPT is None
        assert GenerationDefaults.RESOLUTION_PRESET is None


class TestNegativePromptSemantics:
    """Critical test: None = default, "" = explicit empty, "text" = custom"""

    def test_negative_prompt_none_uses_default(self):
        """None means use system default (handled by builder)"""
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            negative_prompt=None,
        )
        config = GenerationConfig.from_base(base)
        # None should be preserved for builder to apply default
        assert config.negative_prompt is None

    def test_negative_prompt_empty_string_is_explicit_empty(self):
        """Empty string means no negative conditioning"""
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            negative_prompt="",
        )
        config = GenerationConfig.from_base(base)
        # Empty string should be preserved (explicit empty)
        assert config.negative_prompt == ""

    def test_negative_prompt_custom_text(self):
        """Custom text should be preserved"""
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            negative_prompt="blurry, low quality",
        )
        config = GenerationConfig.from_base(base)
        assert config.negative_prompt == "blurry, low quality"

    def test_negative_prompt_from_api_form_data(self):
        """API form data should preserve the distinction"""
        # When field is not sent at all -> None
        # When field sent as empty string -> ""
        # When field sent with value -> "value"
        base1 = GenerationConfigBase(prompt="test", project_id=1)
        assert base1.negative_prompt is None

        base2 = GenerationConfigBase(prompt="test", project_id=1, negative_prompt="")
        assert base2.negative_prompt == ""

        base3 = GenerationConfigBase(prompt="test", project_id=1, negative_prompt="bad")
        assert base3.negative_prompt == "bad"


class TestResolutionPreset:
    """Resolution preset overrides width/height"""

    def test_preset_480p(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            resolution_preset=ResolutionPreset.P_480,
            width=1000,
            height=1000,
        )
        config = GenerationConfig.from_base(base)
        assert config.width == 832
        assert config.height == 480
        assert any("832x480" in log for log in config.normalization_log)

    def test_preset_544p(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            resolution_preset=ResolutionPreset.P_544,
        )
        config = GenerationConfig.from_base(base)
        assert config.width == 960
        assert config.height == 544

    def test_preset_704p(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            resolution_preset=ResolutionPreset.P_704,
        )
        config = GenerationConfig.from_base(base)
        assert config.width == 1280
        assert config.height == 704


class TestResolutionClamping:
    """Width/height clamped to multiples of 32"""

    def test_width_clamped_to_32_multiple(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            width=802,  # Not multiple of 32 (802 % 32 = 2)
            height=480,
        )
        config = GenerationConfig.from_base(base)
        assert config.width == 800  # 802 -> 800 (nearest 32 multiple down)
        assert any("clamped" in log for log in config.normalization_log)

    def test_height_clamped_to_32_multiple(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            width=832,
            height=502,  # Not multiple of 32 (502 % 32 = 6)
        )
        config = GenerationConfig.from_base(base)
        assert config.height == 480  # 502 -> 480
        assert any("clamped" in log for log in config.normalization_log)

    def test_minimum_32(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            width=64,
            height=64,
        )
        config = GenerationConfig.from_base(base)
        # 64 is already a multiple of 32
        assert config.width == 64
        assert config.height == 64


class TestLengthNormalization:
    """Length normalized to 4n+1 format"""

    def test_length_normalized_to_4n_plus_1(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            length=50,  # 50 % 4 = 2, not 4n+1
        )
        config = GenerationConfig.from_base(base)
        assert config.length == 53  # 50 -> 53 (next 4n+1)
        assert any("normalized" in log for log in config.normalization_log)

    def test_length_already_4n_plus_1(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            length=49,  # 49 = 4*12 + 1
        )
        config = GenerationConfig.from_base(base)
        assert config.length == 49
        # No normalization log for already valid

    def test_length_minimum_1(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            length=1,
        )
        config = GenerationConfig.from_base(base)
        assert config.length == 1  # 1 = 4*0 + 1


class TestSeedHandling:
    """Seed normalization and randomization"""

    def test_none_seed_is_random(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            seed=None,
        )
        config = GenerationConfig.from_base(base)
        assert config.seed is None

    def test_negative_seed_is_random(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            seed=-1,
        )
        config = GenerationConfig.from_base(base)
        assert config.seed is None

    def test_positive_seed_preserved(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            seed=12345,
        )
        config = GenerationConfig.from_base(base)
        assert config.seed == 12345

    def test_string_seed_parsed(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            seed="42",
        )
        config = GenerationConfig.from_base(base)
        assert config.seed == 42


class TestAllParametersPropagate:
    """All parameters must reach the builder"""

    def test_all_parameters_in_builder_params(self):
        base = GenerationConfigBase(
            prompt="test prompt",
            project_id=1,
            negative_prompt="bad quality",
            width=832,
            height=480,
            length=49,
            fps=16.0,
            steps=20,
            cfg=5.0,
            seed=12345,
            shift=8.0,
            sampler_name=SamplerName.UNI_PC,
            scheduler=SchedulerType.SIMPLE,
            randomize_seed=True,
            resolution_preset=ResolutionPreset.P_480,
            character_id=42,
            scene_id=7,
            workflow_id="wan22_ti2v",
        )
        config = GenerationConfig.from_base(base)
        params = config.to_builder_params()

        # Verify all parameters present
        assert params["prompt"] == "test prompt"
        assert params["negative_prompt"] == "bad quality"
        assert params["width"] == 832
        assert params["height"] == 480
        assert params["length"] == 49
        assert params["fps"] == 16.0
        assert params["steps"] == 20
        assert params["cfg"] == 5.0
        assert params["seed"] == 12345
        assert params["shift"] == 8.0
        assert params["sampler_name"] == "uni_pc"
        assert params["scheduler"] == "simple"
        assert params["randomize_seed"] is True
        assert params["resolution_preset"] == "832x480"

    def test_optional_parameters_default_when_none(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
        )
        config = GenerationConfig.from_base(base)
        params = config.to_builder_params()

        assert params["width"] == GenerationDefaults.WIDTH
        assert params["height"] == GenerationDefaults.HEIGHT
        assert params["length"] == GenerationDefaults.LENGTH
        assert params["fps"] == GenerationDefaults.FPS
        assert params["steps"] == GenerationDefaults.STEPS
        assert params["cfg"] == GenerationDefaults.CFG
        assert params["shift"] == GenerationDefaults.SHIFT
        assert params["sampler_name"] == GenerationDefaults.SAMPLER.value
        assert params["scheduler"] == GenerationDefaults.SCHEDULER.value
        assert params["randomize_seed"] == GenerationDefaults.RANDOMIZE_SEED


class TestValidationAndClamping:
    """Values clamped to valid ranges"""

    def test_fps_clamped(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            fps=200.0,  # Above max
        )
        config = GenerationConfig.from_base(base)
        assert config.fps == 120.0  # Max

    def test_steps_clamped(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            steps=20000,  # Above max
        )
        config = GenerationConfig.from_base(base)
        assert config.steps == 10000

    def test_cfg_clamped(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            cfg=150.0,  # Above max
        )
        config = GenerationConfig.from_base(base)
        assert config.cfg == 100.0

    def test_shift_clamped(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            shift=150.0,  # Above max
        )
        config = GenerationConfig.from_base(base)
        assert config.shift == 100.0


class TestFactoryFunction:
    """create_generation_config factory function"""

    def test_factory_creates_config(self):
        config = create_generation_config(
            prompt="test",
            project_id=1,
            width=832,
            height=480,
        )
        assert isinstance(config, GenerationConfig)
        assert config.prompt == "test"
        assert config.project_id == 1
        assert config.width == 832
        assert config.height == 480

    def test_factory_applies_defaults(self):
        config = create_generation_config(
            prompt="test",
            project_id=1,
        )
        assert config.width == GenerationDefaults.WIDTH
        assert config.height == GenerationDefaults.HEIGHT


class TestApiResponse:
    """API response serialization"""

    def test_to_api_response_includes_all_fields(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            negative_prompt="bad",
            width=832,
            height=480,
            character_id=42,
            scene_id=7,
        )
        config = GenerationConfig.from_base(base)
        response = config.to_api_response()

        assert response["prompt"] == "test"
        assert response["negative_prompt"] == "bad"
        assert response["width"] == 832
        assert response["height"] == 480
        assert response["character_id"] == 42
        assert response["scene_id"] == 7
        assert "normalization_log" in response
        assert "validation_warnings" in response


class TestWorkflowIdDefaults:
    """Workflow ID handling"""

    def test_workflow_id_defaults_to_wan22_ti2v(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
        )
        config = GenerationConfig.from_base(base)
        assert config.workflow_id == "wan22_ti2v"

    def test_custom_workflow_id_preserved(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            workflow_id="custom_workflow",
        )
        config = GenerationConfig.from_base(base)
        assert config.workflow_id == "custom_workflow"


class TestEnumValidation:
    """Enum values properly validated"""

    def test_sampler_name_enum(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            sampler_name="euler",
        )
        config = GenerationConfig.from_base(base)
        assert config.sampler_name == SamplerName.EULER

    def test_scheduler_enum(self):
        base = GenerationConfigBase(
            prompt="test",
            project_id=1,
            scheduler="karras",
        )
        config = GenerationConfig.from_base(base)
        assert config.scheduler == SchedulerType.KARRAS

    def test_invalid_sampler_raises(self):
        with pytest.raises(ValueError):
            GenerationConfigBase(
                prompt="test",
                project_id=1,
                sampler_name="invalid_sampler",
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])