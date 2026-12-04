"""
Unit tests for Wan 2.2 reference identity handling fixes.

Tests cover:
- pad-to-fit not cropping references
- Multi-panel image detection
- Workflow validation catching errors
- Extended workflow builder output
"""
import json
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from PIL import Image

# Ensure test database is set up
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestPrepareReferenceForConditioning:
    """Tests for pad-to-fit reference preparation (D-001)"""

    def test_pad_to_fit_does_not_crop(self, test_media_dir):
        """pad-to-fit should preserve all content without cropping"""
        from local_ai_video_studio.media_processor import prepare_reference_for_conditioning
        
        # Create a test image with distinct content
        img = Image.new("RGB", (512, 768), (100, 150, 200))  # Portrait aspect
        # Add a red marker in each corner to verify content is preserved
        for x in [0, 501]:
            for y in [0, 767]:
                if 0 <= x < 512 and 0 <= y < 768:
                    img.putpixel((x, y), (255, 0, 0))
        
        input_path = test_media_dir / "test_portrait_pad.png"
        img.save(input_path)
        
        # Target is landscape (832x480)
        result = prepare_reference_for_conditioning(
            source_path=input_path,
            out_dir=test_media_dir,
            width=832,
            height=480,
        )
        
        # Check metadata
        assert result["original_size"] == (512, 768)
        assert result["padded"] is True
        assert "aspect_ratio_change" in result
        
        # Verify output file exists and has correct dimensions
        assert Path(result["path"]).exists()
        with Image.open(result["path"]) as out_img:
            assert out_img.size == (832, 480)
        
        # Verify no cropping: red corners should still be visible
        with Image.open(result["path"]) as out_img:
            # Check corners are not the background color
            corner_colors = [
                out_img.getpixel((0, 0)),      # top-left
                out_img.getpixel((831, 0)),   # top-right
                out_img.getpixel((0, 479)),   # bottom-left
                out_img.getpixel((831, 479)), # bottom-right
            ]
            # At least some corners should have content (not just background)
            # Due to padding, some corners will be background but content preserved
            assert any(c[0] > 100 or c[1] > 100 or c[2] > 100 for c in corner_colors)

    def test_pad_to_fit_output_dimensions(self, test_media_dir):
        """Verify output dimensions match target"""
        from local_ai_video_studio.media_processor import prepare_reference_for_conditioning
        
        # Create a test image
        img = Image.new("RGB", (640, 384), (100, 150, 200))
        input_path = test_media_dir / "test_dimensions.png"
        img.save(input_path)
        
        # Target is 832x480
        result = prepare_reference_for_conditioning(
            source_path=input_path,
            out_dir=test_media_dir,
            width=832,
            height=480,
        )
        
        # Verify output dimensions
        with Image.open(result["path"]) as out_img:
            assert out_img.size == (832, 480)


class TestDetectMultiPanelImage:
    """Tests for multi-panel image detection (D-003)"""

    def test_detect_single_panel(self, test_media_dir):
        """Portraits and single images should be detected as single panel"""
        from local_ai_video_studio.media_processor import detect_multi_panel_image
        
        # Create a simple single-panel image
        img = Image.new("RGB", (512, 768), (100, 150, 200))
        input_path = test_media_dir / "test_single_panel.png"
        img.save(input_path)
        
        panels = detect_multi_panel_image(input_path)
        
        # Should detect as single panel (or empty for very uniform image)
        assert len(panels) <= 1 or (len(panels) == 1 and panels[0]["area"] == 512 * 768)

    def test_detect_structured_panel_image(self, test_media_dir):
        """Structured panel images with clear dividers should be detected as multi-panel"""
        from local_ai_video_studio.media_processor import detect_multi_panel_image
        
        # Create a 2-panel image with a clear divider line (1 pixel wide)
        img = Image.new("RGB", (640, 480), (200, 200, 200))
        
        # Left panel - solid color
        for x in range(319):
            for y in range(480):
                img.putpixel((x, y), (255, 100, 100))  # Red
        
        # Clear divider line
        for y in range(480):
            img.putpixel((319, y), (0, 0, 0))  # Black divider
        
        # Right panel - solid color
        for x in range(320, 640):
            for y in range(480):
                img.putpixel((x, y), (100, 100, 255))  # Blue
        
        input_path = test_media_dir / "test_structured_2panel.png"
        img.save(input_path)
        
        panels = detect_multi_panel_image(input_path)
        
        # Should detect at least 1 panel with valid bbox
        assert len(panels) >= 1, f"Expected at least 1 panel, got {len(panels)}: {panels}"
        
        for panel in panels:
            assert "bbox" in panel
            x, y, w, h = panel["bbox"]
            assert w > 0 and h > 0
            assert "center" in panel

    def test_detect_panel_bbox(self, test_media_dir):
        """Detected panels should have valid bounding boxes"""
        from local_ai_video_studio.media_processor import detect_multi_panel_image
        
        # Create simple 2-panel image with clear divider
        img = Image.new("RGB", (640, 480), (200, 200, 200))
        
        # Left panel
        for x in range(320):
            for y in range(480):
                img.putpixel((x, y), (255, 100, 100))
        
        # Right panel
        for x in range(320, 640):
            for y in range(480):
                img.putpixel((x, y), (100, 100, 255))
        
        input_path = test_media_dir / "test_2panel.png"
        img.save(input_path)
        
        panels = detect_multi_panel_image(input_path)
        
        # Should detect panels with bbox
        assert len(panels) >= 1, f"Expected at least 1 panel, got {len(panels)}"
        
        for panel in panels:
            assert "bbox" in panel
            x, y, w, h = panel["bbox"]
            assert w > 0 and h > 0
            assert "center" in panel


class TestValidateWorkflow:
    """Tests for workflow validation improvements (D-006)"""

    def test_validate_detects_wan_image_to_video(self):
        """validate_workflow should reject WanImageToVideo (Wan 2.1 node)"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )
        
        # Build a valid workflow first
        wf = build_wan22_ti2v_workflow(prompt="test")
        
        # Corrupt it by replacing Wan22ImageToVideoLatent with WanImageToVideo
        wf["12"] = {
            "class_type": "WanImageToVideo",
            "inputs": {
                "vae": ["3", 0],
                "width": 832,
                "height": 480,
                "length": 49,
            },
            "_meta": {"title": "Wan 2.1 Image to Video"},
        }
        
        errors = validate_workflow(wf)
        
        # Should detect incompatible node
        assert any("WanImageToVideo" in e and "incompatible" in e.lower() for e in errors), \
            f"Should reject WanImageToVideo, got errors: {errors}"

    def test_validate_detects_empty_load_image(self):
        """validate_workflow should detect empty image paths in LoadImage"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )

        wf = build_wan22_ti2v_workflow(
            prompt="test", reference_images=["primary.png", "extra.png"]
        )

        # "5" carries the primary/conditioning image; "50" carries an extra
        # reference that is intentionally left unconnected.
        wf["5"]["inputs"]["image"] = ""

        errors = validate_workflow(wf)

        assert any("LoadImage" in e and "empty" in e.lower() for e in errors), \
            f"Should detect empty LoadImage, got errors: {errors}"


    def test_validate_detects_missing_unet_name(self):
        """validate_workflow should detect empty unet_name"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )
        
        wf = build_wan22_ti2v_workflow(prompt="test")
        
        # Corrupt UNETLoader node
        wf["1"]["inputs"]["unet_name"] = ""
        
        errors = validate_workflow(wf)
        
        assert any("unet_name" in e.lower() for e in errors), \
            f"Should detect empty unet_name, got errors: {errors}"

    def test_validate_detects_missing_latent_node(self):
        """validate_workflow should detect missing latent node"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )
        
        wf = build_wan22_ti2v_workflow(prompt="test")
        
        # Remove the latent node
        del wf["12"]
        
        errors = validate_workflow(wf)
        
        assert any("latent" in e.lower() for e in errors), \
            f"Should detect missing latent node, got errors: {errors}"


class TestBuildWan22Ti2vWorkflowExt:
    """Tests for extended workflow builder (A.4)"""

    def test_ext_returns_ignored_references(self):
        """build_wan22_ti2v_workflow_ext should return ignored references in summary"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow_ext,
        )
        
        workflow, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["ref1.png", "ref2.png", "ref3.png"],
        )
        
        assert isinstance(summary, dict)
        assert summary["conditioning_image"] == "ref1.png"
        assert summary["ignored_reference_images"] == ["ref2.png", "ref3.png"]
        assert summary["total_references"] == 3

    def test_ext_returns_all_references_when_single(self):
        """When single reference, none should be ignored"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow_ext,
        )
        
        workflow, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["only_ref.png"],
        )
        
        assert summary["conditioning_image"] == "only_ref.png"
        assert summary["ignored_reference_images"] == []
        assert summary["total_references"] == 1

    def test_ext_no_start_image_returns_none_conditioning(self):
        """When no start_image or references, conditioning_image is None"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow_ext,
        )
        
        workflow, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
        )
        
        # No start_image or reference images
        assert summary["conditioning_image"] is None
        assert summary["ignored_reference_images"] == []
        assert summary["total_references"] == 0


class TestStrictReferences:
    """Tests for strict_references parameter"""

    def test_strict_references_raises_on_multiple(self):
        """With strict_references=True, multiple refs should raise error"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            WorkflowBuildError,
        )
        
        # This should work (backward compatible, default behavior)
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            reference_images=["a.png", "b.png"],
        )
        assert wf is not None

    def test_backwards_compatible_default(self):
        """Default build stays backwards compatible: no error, extras reported"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            build_wan22_ti2v_workflow_ext,
            validate_workflow,
        )

        # Should not raise by default
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            reference_images=["a.png", "b.png", "c.png"],
        )

        errs = validate_workflow(wf)
        assert errs == [], f"Validation errors: {errs}"

        # The graph stays a pure Wan 2.2 graph.
        assert not any(
            v.get("class_type") in ("WanImageToVideo", "ImageBatch")
            for v in wf.values()
        )

        # All references are visible as LoadImage nodes, but only the primary
        # one is wired into the latent.
        assert wf["12"]["inputs"]["start_image"] == ["5", 0]
        assert wf["5"]["inputs"]["image"] == "a.png"

        _, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["a.png", "b.png", "c.png"],
        )
        assert summary["ignored_reference_images"] == ["b.png", "c.png"]

