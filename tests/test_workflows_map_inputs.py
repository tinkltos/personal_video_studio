"""
Unit tests for workflow map_inputs function.

Tests cover:
- map_inputs not mutating original template
- Working with both flat and template formats
- Proper removal of mapped keys
"""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestMapInputsDoesNotMutate:
    """Tests that map_inputs doesn't modify the original template"""

    def test_flat_map_not_mutated(self, client):
        """map_inputs should not mutate flat node map template"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        # Create original workflow with input mapping
        original_wf = {
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": "{{placeholder}}", "clip": ["2", 0]},
            },
            "12": {
                "class_type": "Wan22ImageToVideoLatent",
                "inputs": {"width": 704, "height": 384},
            },
        }
        
        original_copy = copy.deepcopy(original_wf)
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json=original_wf,
            input_mapping={
                "6": {"text": "prompt"},
                "12": {"width": "width", "height": "height"},
            },
        )
        
        # Call map_inputs
        mapped = registry.map_inputs(template, {
            "prompt": "my prompt",
            "width": 832,
            "height": 480,
        })
        
        # Verify original template is unchanged
        assert template.workflow_json == original_copy, \
            "Original template was mutated!"

    def test_template_format_not_mutated(self, client):
        """map_inputs should not mutate template format with 'prompt' key"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        original_template = {
            "prompt": {
                "6": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "{{placeholder}}", "clip": ["2", 0]},
                },
            },
            "input_mapping": {
                "6": {"text": "prompt"},
            },
        }
        
        original_copy = copy.deepcopy(original_template)
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json=original_template,
        )
        
        # Call map_inputs
        mapped = registry.map_inputs(template, {
            "prompt": "my prompt",
        })
        
        # Verify original template is unchanged
        assert template.workflow_json == original_copy, \
            "Original template was mutated!"


class TestMapInputsFlatFormat:
    """Tests for map_inputs with flat node map format"""

    def test_flat_map_mapping_works(self, client):
        """map_inputs should correctly map inputs for flat format"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="wan22_ti2v",
            description="Test",
            workflow_type="video",
            workflow_json={
                "6": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "", "clip": ["2", 0]},
                },
                "12": {
                    "class_type": "Wan22ImageToVideoLatent",
                    "inputs": {"width": 704, "height": 384, "vae": ["3", 0]},
                },
                "10": {
                    "class_type": "KSamplerAdvanced",
                    "inputs": {
                        "steps": 20, "cfg": 5.0, 
                        "model": ["1", 0], "positive": ["6", 0], 
                        "negative": ["7", 0], "latent_image": ["12", 0]
                    },
                },
                "1": {
                    "class_type": "UNETLoader",
                    "inputs": {"unet_name": "", "weight_dtype": "default"},
                },
                "2": {
                    "class_type": "CLIPLoader",
                    "inputs": {"clip_name": "", "type": "wan"},
                },
                "3": {
                    "class_type": "VAELoader",
                    "inputs": {"vae_name": ""},
                },
                "7": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "", "clip": ["2", 0]},
                },
                "22": {
                    "class_type": "SaveVideo",
                    "inputs": {"video": ["21", 0], "filename_prefix": "test"},
                },
                "21": {
                    "class_type": "CreateVideo",
                    "inputs": {"images": ["20", 0], "fps": 16},
                },
                "20": {
                    "class_type": "VAEDecodeTiled",
                    "inputs": {"samples": ["10", 0], "vae": ["3", 0]},
                },
            },
            input_mapping={
                "6": {"text": "prompt"},
                "7": {"text": "negative_prompt"},
                "12": {"width": "width", "height": "height"},
                "1": {"unet_name": "unet_name"},
                "2": {"clip_name": "clip_name"},
                "3": {"vae_name": "vae_name"},
                "10": {"steps": "steps", "cfg": "cfg", "noise_seed": "seed"},
            },
        )
        
        mapped = registry.map_inputs(template, {
            "prompt": "test prompt",
            "negative_prompt": "bad quality",
            "width": 832,
            "height": 480,
            "unet_name": "test.safetensors",
            "clip_name": "test_clip.safetensors",
            "vae_name": "test_vae.safetensors",
            "steps": 25,
            "cfg": 7.5,
        })
        
        # Verify mappings
        assert mapped["6"]["inputs"]["text"] == "test prompt"
        assert mapped["7"]["inputs"]["text"] == "bad quality"
        assert mapped["12"]["inputs"]["width"] == 832
        assert mapped["12"]["inputs"]["height"] == 480
        assert mapped["1"]["inputs"]["unet_name"] == "test.safetensors"
        assert mapped["2"]["inputs"]["clip_name"] == "test_clip.safetensors"
        assert mapped["3"]["inputs"]["vae_name"] == "test_vae.safetensors"
        assert mapped["10"]["inputs"]["steps"] == 25
        assert mapped["10"]["inputs"]["cfg"] == 7.5

    def test_flat_map_removes_input_keys(self, client):
        """map_inputs should remove mapped keys from top level"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "6": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": "", "clip": ["2", 0]},
                },
            },
            input_mapping={
                "6": {"text": "prompt"},
            },
        )
        
        mapped = registry.map_inputs(template, {
            "prompt": "test",
            "width": 832,  # Not in input_mapping, should be removed
            "height": 480,  # Not in input_mapping, should be removed
            "seed": 12345,  # Not in input_mapping, should be removed
        })
        
        # These keys should not exist at top level
        assert "width" not in mapped
        assert "height" not in mapped
        assert "seed" not in mapped


class TestMapInputsTemplateFormat:
    """Tests for map_inputs with template format (has 'prompt' key)"""

    def test_template_format_mapping_works(self, client):
        """map_inputs should correctly map inputs for template format"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "prompt": {
                    "2": {
                        "class_type": "CLIPTextEncode",
                        "inputs": {"text": "{{placeholder}}", "clip": ["1", 0]},
                    },
                },
            },
            input_mapping={
                "2": {"text": "prompt"},
            },
        )
        
        mapped = registry.map_inputs(template, {
            "prompt": "test prompt",
        })
        
        # Should map to the prompt section at node level
        assert mapped["prompt"]["2"]["text"] == "test prompt"
        
        # Should remove input_mapping
        assert "input_mapping" not in mapped

    def test_template_format_removes_input_mapping(self, client):
        """map_inputs should remove input_mapping from result"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "prompt": {
                    "6": {
                        "class_type": "CLIPTextEncode",
                        "inputs": {"text": "", "clip": ["2", 0]},
                    },
                },
                "input_mapping": {
                    "6": {"text": "prompt"},
                },
            },
            input_mapping={
                "6": {"text": "prompt"},
            },
        )
        
        mapped = registry.map_inputs(template, {
            "prompt": "test prompt",
            "width": 832,  # Extra key
        })
        
        # input_mapping should be removed
        assert "input_mapping" not in mapped
        
        # Extra top-level keys should be removed
        assert "width" not in mapped


class TestMapInputsPreservesStructure:
    """Tests that map_inputs preserves workflow structure"""

    def test_preserves_node_structure(self, client):
        """map_inputs should preserve all nodes in the workflow"""
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        template = WorkflowTemplate(
            name="test",
            description="Test",
            workflow_type="video",
            workflow_json={
                "1": {"class_type": "UNETLoader", "inputs": {"name": ""}},
                "2": {"class_type": "CLIPLoader", "inputs": {"name": ""}},
                "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
                "10": {"class_type": "KSampler", "inputs": {"steps": 10}},
            },
            input_mapping={
                "6": {"text": "prompt"},
            },
        )
        
        mapped = registry.map_inputs(template, {"prompt": "test"})
        
        # All original nodes should still exist
        assert "1" in mapped
        assert "2" in mapped
        assert "6" in mapped
        assert "10" in mapped
        
        # All should have input_mapping attribute
        for node in mapped.values():
            if isinstance(node, dict):
                assert "inputs" in node, "Node should have inputs"