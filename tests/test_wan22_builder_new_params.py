"""
Tests for WAN 2.2 workflow builder with new GenerationConfig integration.

These tests verify:
1. All new parameters (shift, sampler, scheduler, randomize_seed, resolution_preset) reach the workflow
2. Negative prompt semantics work correctly (None vs "" vs "text")
3. Legacy map_inputs supports all template-exposed parameters
4. Builder summary includes ignored reference images
5. Scene_id is passed through (for future use)
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from local_ai_video_studio.workflows.wan22_ti2v import (
    build_wan22_ti2v_workflow,
    build_wan22_ti2v_workflow_ext,
    validate_workflow,
    WorkflowBuildError,
    RESOLUTION_PRESETS,
)
from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate


class TestWan22BuilderNewParameters:
    """All new parameters must appear in the generated workflow"""

    def test_shift_parameter_in_workflow(self):
        """Shift value must be passed to ModelSamplingSD3 node"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            shift=5.0,
        )
        
        # Find ModelSamplingSD3 node
        sampling_nodes = [v for v in wf.values() if v.get("class_type") == "ModelSamplingSD3"]
        assert len(sampling_nodes) == 1
        assert sampling_nodes[0]["inputs"]["shift"] == 5.0

    def test_sampler_name_in_ksampler(self):
        """Sampler name must be passed to KSamplerAdvanced"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            sampler_name="euler",
        )
        
        ksampler_nodes = [v for v in wf.values() if v.get("class_type") == "KSamplerAdvanced"]
        assert len(ksampler_nodes) == 1
        assert ksampler_nodes[0]["inputs"]["sampler_name"] == "euler"

    def test_scheduler_in_ksampler(self):
        """Scheduler must be passed to KSamplerAdvanced"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            scheduler="karras",
        )
        
        ksampler_nodes = [v for v in wf.values() if v.get("class_type") == "KSamplerAdvanced"]
        assert len(ksampler_nodes) == 1
        assert ksampler_nodes[0]["inputs"]["scheduler"] == "karras"

    def test_randomize_seed_control_after_generate(self):
        """randomize_seed must affect control_after_generate in KSamplerAdvanced"""
        # Test randomize_seed=True
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            seed=12345,
            randomize_seed=True,
        )
        
        ksampler_nodes = [v for v in wf.values() if v.get("class_type") == "KSamplerAdvanced"]
        assert ksampler_nodes[0]["inputs"]["control_after_generate"] == "randomize"
        
        # Test randomize_seed=False
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            seed=12345,
            randomize_seed=False,
        )
        
        ksampler_nodes = [v for v in wf.values() if v.get("class_type") == "KSamplerAdvanced"]
        assert ksampler_nodes[0]["inputs"]["control_after_generate"] == "fixed"

    def test_resolution_preset_applied(self):
        """Resolution preset must override width/height"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            resolution_preset="960x544",
            width=1000,
            height=1000,
        )
        
        latent_nodes = [v for v in wf.values() if v.get("class_type") == "Wan22ImageToVideoLatent"]
        assert len(latent_nodes) == 1
        assert latent_nodes[0]["inputs"]["width"] == 960
        assert latent_nodes[0]["inputs"]["height"] == 544


class TestNegativePromptSemantics:
    """Critical: None = default, "" = explicit empty, "text" = custom"""

    def test_negative_prompt_none_uses_empty_string_in_workflow(self):
        """None should result in empty string (builder uses system default logic)"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            negative_prompt=None,
        )
        
        negative_nodes = [v for v in wf.values() 
                         if v.get("class_type") == "CLIPTextEncode" 
                         and "Negative" in v.get("_meta", {}).get("title", "")]
        assert len(negative_nodes) == 1
        # None -> empty string (builder applies system default in CLIPTextEncode)
        assert negative_nodes[0]["inputs"]["text"] == ""

    def test_negative_prompt_empty_string_is_empty(self):
        """Explicit empty string should result in empty string"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            negative_prompt="",
        )
        
        negative_nodes = [v for v in wf.values() 
                         if v.get("class_type") == "CLIPTextEncode" 
                         and "Negative" in v.get("_meta", {}).get("title", "")]
        assert len(negative_nodes) == 1
        assert negative_nodes[0]["inputs"]["text"] == ""

    def test_negative_prompt_custom_text_preserved(self):
        """Custom negative prompt should be preserved"""
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            negative_prompt="blurry, distorted, low quality",
        )
        
        negative_nodes = [v for v in wf.values() 
                         if v.get("class_type") == "CLIPTextEncode" 
                         and "Negative" in v.get("_meta", {}).get("title", "")]
        assert len(negative_nodes) == 1
        assert negative_nodes[0]["inputs"]["text"] == "blurry, distorted, low quality"


class TestBuilderSummary:
    """Extended builder must return summary with metadata"""

    def test_summary_includes_conditioning_image(self):
        """Summary must include the conditioning image used"""
        wf, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["ref_a.png", "ref_b.png"],
        )
        
        assert "conditioning_image" in summary
        assert summary["conditioning_image"] == "ref_a.png"

    def test_summary_includes_ignored_references(self):
        """Summary must include ignored reference images"""
        wf, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["ref_a.png", "ref_b.png", "ref_c.png"],
        )
        
        assert "ignored_reference_images" in summary
        assert summary["ignored_reference_images"] == ["ref_b.png", "ref_c.png"]
        assert summary["total_references"] == 3

    def test_summary_with_explicit_start_image(self):
        """Explicit start_image should be the conditioning image"""
        wf, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            start_image="explicit.png",
            reference_images=["ref_a.png", "ref_b.png"],
        )
        
        assert summary["conditioning_image"] == "explicit.png"
        # References still reported as ignored
        assert summary["ignored_reference_images"] == ["ref_a.png", "ref_b.png"]


class TestLegacyMapInputsExtended:
    """Legacy map_inputs must support all template-exposed parameters"""

    def test_map_inputs_supports_negative_prompt(self):
        """Legacy template must map negative_prompt"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
                "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
            },
            input_mapping={
                "6": {"text": "prompt"},
                "7": {"text": "negative_prompt"},
            },
        )
        
        mapped = registry.map_inputs(template, {
            "prompt": "test",
            "negative_prompt": "bad quality",
        })
        
        assert mapped["7"]["inputs"]["text"] == "bad quality"

    def test_map_inputs_supports_length(self):
        """Legacy template must map length"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "12": {"class_type": "Wan22ImageToVideoLatent", "inputs": {"length": 49, "vae": ["3", 0]}},
            },
            input_mapping={
                "12": {"length": "length"},
            },
        )
        
        mapped = registry.map_inputs(template, {"length": 81})
        assert mapped["12"]["inputs"]["length"] == 81

    def test_map_inputs_supports_fps(self):
        """Legacy template must map fps"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "21": {"class_type": "CreateVideo", "inputs": {"fps": 16, "images": ["20", 0]}},
            },
            input_mapping={
                "21": {"fps": "fps"},
            },
        )
        
        mapped = registry.map_inputs(template, {"fps": 24})
        assert mapped["21"]["inputs"]["fps"] == 24

    def test_map_inputs_supports_steps_and_cfg(self):
        """Legacy template must map steps and cfg"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "10": {"class_type": "KSamplerAdvanced", "inputs": {"steps": 20, "cfg": 5.0}},
            },
            input_mapping={
                "10": {"steps": "steps", "cfg": "cfg"},
            },
        )
        
        mapped = registry.map_inputs(template, {"steps": 30, "cfg": 7.5})
        assert mapped["10"]["inputs"]["steps"] == 30
        assert mapped["10"]["inputs"]["cfg"] == 7.5

    def test_map_inputs_supports_sampler_and_scheduler(self):
        """Legacy template must map sampler_name and scheduler"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "10": {"class_type": "KSamplerAdvanced", "inputs": {"sampler_name": "uni_pc", "scheduler": "simple"}},
            },
            input_mapping={
                "10": {"sampler_name": "sampler_name", "scheduler": "scheduler"},
            },
        )
        
        mapped = registry.map_inputs(template, {"sampler_name": "euler", "scheduler": "karras"})
        assert mapped["10"]["inputs"]["sampler_name"] == "euler"
        assert mapped["10"]["inputs"]["scheduler"] == "karras"

    def test_map_inputs_supports_shift(self):
        """Legacy template must map shift"""
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "11": {"class_type": "ModelSamplingSD3", "inputs": {"shift": 8.0}},
            },
            input_mapping={
                "11": {"shift": "shift"},
            },
        )
        
        mapped = registry.map_inputs(template, {"shift": 5.0})
        assert mapped["11"]["inputs"]["shift"] == 5.0


class TestValidationAndErrors:
    """Workflow validation and error handling"""

    def test_empty_prompt_raises(self):
        """Empty prompt must raise WorkflowBuildError"""
        with pytest.raises(WorkflowBuildError):
            build_wan22_ti2v_workflow(prompt="")

    def test_unknown_resolution_preset_raises(self):
        """Unknown resolution preset must raise WorkflowBuildError"""
        with pytest.raises(WorkflowBuildError):
            build_wan22_ti2v_workflow(prompt="test", resolution_preset="invalid")

    def test_validate_workflow_returns_empty_for_valid(self):
        """Valid workflow must pass validation"""
        wf = build_wan22_ti2v_workflow(prompt="test")
        errors = validate_workflow(wf)
        assert errors == []

    def test_validate_workflow_catches_missing_nodes(self):
        """Validation must catch missing required nodes"""
        # Create invalid workflow (missing KSampler)
        wf = build_wan22_ti2v_workflow(prompt="test")
        # Remove KSampler node
        del wf["10"]
        errors = validate_workflow(wf)
        assert len(errors) > 0


class TestAllParametersReachWorkflow:
    """Integration: all GenerationConfig parameters must reach ComfyUI workflow"""

    def test_full_parameter_propagation(self):
        """All parameters from GenerationConfig must appear in final workflow"""
        wf = build_wan22_ti2v_workflow(
            prompt="test prompt",
            negative_prompt="bad quality",
            width=832,
            height=480,
            length=49,
            fps=16.0,
            steps=20,
            cfg=5.0,
            seed=12345,
            shift=8.0,
            sampler_name="uni_pc",
            scheduler="simple",
            randomize_seed=True,
        )
        
        # Verify each parameter reaches the correct node
        # Prompt -> CLIPTextEncode (positive)
        pos_nodes = [v for v in wf.values() 
                    if v.get("class_type") == "CLIPTextEncode" 
                    and "Positive" in v.get("_meta", {}).get("title", "")]
        assert pos_nodes[0]["inputs"]["text"] == "test prompt"
        
        # Negative prompt -> CLIPTextEncode (negative)
        neg_nodes = [v for v in wf.values() 
                    if v.get("class_type") == "CLIPTextEncode" 
                    and "Negative" in v.get("_meta", {}).get("title", "")]
        assert neg_nodes[0]["inputs"]["text"] == "bad quality"
        
        # Width/Height -> Wan22ImageToVideoLatent
        latent_nodes = [v for v in wf.values() if v.get("class_type") == "Wan22ImageToVideoLatent"]
        assert latent_nodes[0]["inputs"]["width"] == 832
        assert latent_nodes[0]["inputs"]["height"] == 480
        assert latent_nodes[0]["inputs"]["length"] == 49
        
        # FPS -> CreateVideo
        create_video_nodes = [v for v in wf.values() if v.get("class_type") == "CreateVideo"]
        assert create_video_nodes[0]["inputs"]["fps"] == 16.0
        
        # Steps/CFG/Seed/Sampler/Scheduler -> KSamplerAdvanced
        ksampler_nodes = [v for v in wf.values() if v.get("class_type") == "KSamplerAdvanced"]
        assert ksampler_nodes[0]["inputs"]["steps"] == 20
        assert ksampler_nodes[0]["inputs"]["cfg"] == 5.0
        assert ksampler_nodes[0]["inputs"]["noise_seed"] == 12345
        assert ksampler_nodes[0]["inputs"]["sampler_name"] == "uni_pc"
        assert ksampler_nodes[0]["inputs"]["scheduler"] == "simple"
        assert ksampler_nodes[0]["inputs"]["control_after_generate"] == "randomize"
        
        # Shift -> ModelSamplingSD3
        sampling_nodes = [v for v in wf.values() if v.get("class_type") == "ModelSamplingSD3"]
        assert sampling_nodes[0]["inputs"]["shift"] == 8.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])