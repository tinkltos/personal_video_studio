"""
Tests for Wan 2.2 Animate Motion Transfer workflow builder.
"""
import pytest
from local_ai_video_studio.workflows.wan22_animate import (
    build_wan22_animate_workflow,
    build_wan22_animate_workflow_ext,
    validate_workflow,
    describe_workflow,
    WorkflowBuildError,
)
from local_ai_video_studio.generation_config import (
    create_generation_config,
    MotionTransferMode,
    GenerationDefaults,
)


class TestBuildWan22AnimateWorkflow:
    """Tests for the Wan 2.2 Animate workflow builder."""

    def test_move_mode_builds_valid_workflow(self):
        """Move mode (pose transfer) should build a valid workflow."""
        wf = build_wan22_animate_workflow(
            prompt="A woman dancing",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="move",
            width=832,
            height=480,
            length=81,
            steps=4,
            cfg=1.0,
        )
        
        errors = validate_workflow(wf)
        assert errors == [], f"Validation errors: {errors}"
        
        desc = describe_workflow(wf)
        assert desc["mode"] == "move"
        assert desc["width"] == 832
        assert desc["height"] == 480
        assert desc["length"] == 81
        assert desc["has_character_mask"] is False
        assert desc["has_background_video"] is False

    def test_move_mode_default_values(self):
        """Move mode should use validated defaults."""
        wf = build_wan22_animate_workflow(
            prompt="test",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="move",
        )
        
        desc = describe_workflow(wf)
        assert desc["width"] == 832
        assert desc["height"] == 480
        assert desc["length"] == 81
        assert desc["steps"] == 20
        assert desc["cfg"] == 5.0

    def test_mix_mode_requires_reference_image(self):
        """Mix mode should require reference_image."""
        with pytest.raises(WorkflowBuildError, match="Mix mode requires a reference_image"):
            build_wan22_animate_workflow(
                prompt="test",
                reference_video="ref.mp4",
                mode="mix",
            )

    def test_mix_mode_builds_valid_workflow(self):
        """Mix mode (character replacement) should build a valid workflow with SAM2."""
        wf = build_wan22_animate_workflow(
            prompt="test",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="mix",
        )
        
        errors = validate_workflow(wf)
        assert errors == [], f"Validation errors: {errors}"
        
        desc = describe_workflow(wf)
        assert desc["mode"] == "mix"
        assert desc["has_character_mask"] is True
        assert desc["has_background_video"] is True

    def test_mix_mode_includes_sam2_nodes(self):
        """Mix mode should include SAM2 segmentation nodes."""
        wf = build_wan22_animate_workflow(
            prompt="test",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="mix",
        )
        
        # Check for SAM2 nodes
        node_types = [node.get("class_type") for node in wf.values()]
        assert "DownloadAndLoadSAM2Model" in node_types
        assert "Sam2Segmentation" in node_types
        assert "PointsEditor" in node_types
        assert "GrowMask" in node_types
        assert "BlockifyMask" in node_types

    def test_move_mode_excludes_sam2_nodes(self):
        """Move mode should NOT include SAM2 segmentation nodes."""
        wf = build_wan22_animate_workflow(
            prompt="test",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="move",
        )
        
        node_types = [node.get("class_type") for node in wf.values()]
        assert "DownloadAndLoadSAM2Model" not in node_types
        assert "Sam2Segmentation" not in node_types
        assert "PointsEditor" not in node_types
        assert "GrowMask" not in node_types
        assert "BlockifyMask" not in node_types

    def test_builder_params_from_config(self):
        """GenerationConfig.to_builder_params should produce valid builder params."""
        from local_ai_video_studio.generation_config import create_generation_config, MotionTransferMode
        
        config = create_generation_config(
            prompt="A woman dancing",
            project_id=1,
            workflow_id="wan22_animate",
            motion_transfer_mode=MotionTransferMode.MOVE,
            reference_video_id=1,
            reference_image_id=1,
            width=832,
            height=480,
            length=81,
            fps=16,
            steps=4,
            cfg=1.0,
            shift=8.0,
            seed=42,
            randomize_seed=True,
            sampler_name="uni_pc",
            scheduler="simple",
        )
        
        params = config.to_builder_params()
        assert params["mode"] == "move"
        assert params["width"] == 832
        assert params["height"] == 480
        assert params["steps"] == 4
        assert params["cfg"] == 1.0
        assert params["sampler_name"] == "uni_pc"
        assert params["scheduler"] == "simple"
        assert "reference_video_id" not in params
        assert "reference_image_id" not in params

    def test_extended_builder_returns_summary(self):
        """Extended builder should return workflow and summary."""
        wf, summary = build_wan22_animate_workflow_ext(
            prompt="test",
            reference_image="char.png",
            reference_video="ref.mp4",
            mode="move",
            width=832,
            height=480,
            length=81,
        )
        
        assert isinstance(wf, dict)
        assert isinstance(summary, dict)
        assert summary["mode"] == "move"
        assert summary["width"] == 832
        assert summary["model"] == "Wan2.2-Animate-14B-Q4_K_M.gguf"
        assert summary["use_gguf"] is True

    def test_invalid_mode_raises_error(self):
        """Invalid mode should raise WorkflowBuildError."""
        with pytest.raises(WorkflowBuildError, match="Invalid mode"):
            build_wan22_animate_workflow(
                prompt="test",
                reference_image="char.png",
                reference_video="ref.mp4",
                mode="invalid",
            )

    def test_missing_reference_video_raises_error(self):
        """Missing reference_video should raise WorkflowBuildError."""
        with pytest.raises(WorkflowBuildError, match="reference_video"):
            build_wan22_animate_workflow(
                prompt="test",
                reference_image="char.png",
                mode="move",
            )


class TestGenerationConfigMotionTransfer:
    """Tests for GenerationConfig with motion transfer fields."""

    def test_motion_transfer_fields_in_api_response(self):
        """Motion transfer fields should appear in API response."""
        from local_ai_video_studio.generation_config import create_generation_config, MotionTransferMode
        
        config = create_generation_config(
            prompt="test",
            project_id=1,
            workflow_id="wan22_animate",
            motion_transfer_mode=MotionTransferMode.MOVE,
            reference_video_id=1,
            reference_image_id=2,
        )
        
        response = config.to_api_response()
        assert response["motion_transfer_mode"] == "move"
        assert response["reference_video_id"] == 1
        assert response["reference_image_id"] == 2

    def test_motion_transfer_mode_none_by_default(self):
        """motion_transfer_mode should be None by default for non-animate workflows."""
        from local_ai_video_studio.generation_config import create_generation_config
        
        config = create_generation_config(
            prompt="test",
            project_id=1,
            workflow_id="wan22_ti2v",
        )
        
        assert config.motion_transfer_mode is None
        assert config.reference_video_id is None
        assert config.reference_image_id is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])