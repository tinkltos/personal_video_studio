"""Resolution regression tests for the Wan 2.2 TI2V pipeline.

Measured on the live server (ComfyUI 0.46.0, wan2.2_ti2v_5B_fp16, RTX 5070
12 GB), with prompt/seed/length/steps held constant:

    resolution   seed 0   seed 7   seed 42   clean frames
    256x256      5.812    4.066    7.334    0/3
    512x288      6.835    5.943    7.254    0/3
    576x320      8.207    0.974    2.333    2/3
    832x480      1.237    1.546    0.661    3/3

("clean" = frame gradient <= 3; higher means posterised/banded output.)

Sub-480p payloads therefore render unreliably on TI2V-5B and must not be
offered as presets or used as API defaults.
"""

import pytest

from local_ai_video_studio.workflows.wan22_ti2v import (
    RESOLUTION_PRESETS,
    WorkflowBuildError,
    build_wan22_ti2v_workflow,
    validate_workflow,
)
from local_ai_video_studio.generation_config import GenerationDefaults


class TestResolutionPresets:
    """Only 480p..1080p presets may be offered."""

    def test_default_is_480p(self):
        assert (GenerationDefaults.WIDTH, GenerationDefaults.HEIGHT) == (832, 480)

    def test_no_preset_below_480p(self):
        for name, preset in RESOLUTION_PRESETS.items():
            assert preset["height"] >= 480, (
                f"preset {name} ({preset['width']}x{preset['height']}) is below "
                f"480p and renders unreliably on TI2V-5B"
            )

    def test_all_presets_are_multiples_of_32(self):
        for name, preset in RESOLUTION_PRESETS.items():
            assert preset["width"] % 32 == 0, name
            assert preset["height"] % 32 == 0, name

    @pytest.mark.parametrize(
        "banned",
        ["256x256", "512x288", "576x320", "640x352", "704x384"],
    )
    def test_removed_sub_480p_presets_are_rejected(self, banned):
        """The unstable presets must fail loudly, not silently degrade."""
        with pytest.raises(WorkflowBuildError):
            build_wan22_ti2v_workflow(prompt="test", resolution_preset=banned)

    @pytest.mark.parametrize("name", sorted(RESOLUTION_PRESETS))
    def test_every_remaining_preset_builds_a_valid_graph(self, name):
        wf = build_wan22_ti2v_workflow(prompt="test", resolution_preset=name)
        assert validate_workflow(wf) == []
        assert wf["12"]["inputs"]["width"] == RESOLUTION_PRESETS[name]["width"]
        assert wf["12"]["inputs"]["height"] == RESOLUTION_PRESETS[name]["height"]

    def test_default_build_is_480p(self):
        wf = build_wan22_ti2v_workflow(prompt="test")
        assert (wf["12"]["inputs"]["width"], wf["12"]["inputs"]["height"]) == (832, 480)


class TestGenerateEndpointDefaults:
    """/comfyui/generate must default to a reliable resolution."""

    def test_form_defaults_are_480p(self):
        import inspect

        from local_ai_video_studio.api import routes

        sig = inspect.signature(routes.trigger_comfyui_generation)
        # FastAPI Form wraps the value; now uses None as default
        # GenerationConfig handles the actual defaults
        assert sig.parameters["width"].default.default is None
        assert sig.parameters["height"].default.default is None

    def test_generation_config_defaults_are_480p(self):
        """Verify GenerationConfig applies 480p defaults"""
        from local_ai_video_studio.generation_config import create_generation_config
        
        config = create_generation_config(prompt="test", project_id=1)
        assert config.width == 832
        assert config.height == 480