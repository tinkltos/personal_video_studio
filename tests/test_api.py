"""
Backend tests for character references, workflow building, and generation worker.

These tests cover:
1. Wan workflow builder validity
2. Character creation with multiple reference photos
3. Reference persistence and retrieval
4. Reference deletion and isolation
5. Character update adds photos, keeps existing
6. map_inputs works on flat Wan node map
7. Generation job creation with character references
8. Generation worker transitions job to completed
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import text

from local_ai_video_studio import generation_worker
from local_ai_video_studio.database import get_db
from local_ai_video_studio.workflows.wan22_ti2v import (
    build_wan22_ti2v_workflow,
    describe_workflow,
    validate_workflow,
)

# Ensure test database is set up
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestWorkflowBuilder:
    """Tests for the Wan workflow builder (T-201)"""

    def test_build_wan22_ti2v_workflow_returns_dict(self, client):
        """build_wan22_ti2v_workflow(prompt="x") must return a dict"""
        # Import the builder
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
            describe_workflow,
        )
        
        wf = build_wan22_ti2v_workflow(prompt="a woman walking in a sunlit street")
        assert isinstance(wf, dict), f"D-001 regression: builder returns {type(wf).__name__}"
        
    def test_validate_workflow_returns_empty_list(self, client):
        """validate_workflow must return [] for valid workflow"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )
        
        wf = build_wan22_ti2v_workflow(prompt="test prompt")
        errs = validate_workflow(wf)
        assert errs == [], f"Validation errors: {errs}"
        
    def test_describe_workflow_reports_correctly(self, client):
        """describe_workflow reports reference images for basic workflow"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            describe_workflow,
        )
        
        wf = build_wan22_ti2v_workflow(prompt="test prompt")
        desc = describe_workflow(wf)
        
        assert desc["mode"] == "text-to-video"
        assert desc["width"] == 832
        assert desc["height"] == 480
        assert desc["length"] == 49
        assert desc["reference_images"] == []
        assert desc["has_references"] == False

    def test_reference_images_wiring(self, client):
        """T-301: primary reference is promoted to the single conditioning image"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            build_wan22_ti2v_workflow_ext,
            validate_workflow,
        )

        wf = build_wan22_ti2v_workflow(
            prompt="test",
            reference_images=["ref_a.png", "ref_b.png"],
            width=704,
            height=384,
            length=49,
            steps=12,
        )

        errs = validate_workflow(wf)
        assert errs == [], f"Validation errors: {errs}"

        # No Wan 2.1 conditioning node may appear in a Wan 2.2 graph.
        assert not any(
            v.get("class_type") == "WanImageToVideo" for v in wf.values()
        ), "WanImageToVideo (Wan 2.1, 16ch) must not be mixed into the Wan 2.2 graph"
        assert not any(
            v.get("class_type") == "ImageBatch" for v in wf.values()
        ), "ImageBatch must not be used to merge references"

        # The primary reference becomes the single conditioning image, loaded
        # exactly once.
        assert wf["12"]["inputs"]["start_image"] == ["5", 0]
        assert wf["5"]["inputs"]["image"] == "ref_a.png"

        loaded = [
            v["inputs"]["image"]
            for v in wf.values()
            if v.get("class_type") == "LoadImage"
        ]
        assert loaded.count("ref_a.png") == 1, loaded

        # The extra reference is reported, not silently dropped.
        _, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["ref_a.png", "ref_b.png"],
        )
        assert summary["conditioning_image"] == "ref_a.png"
        assert summary["ignored_reference_images"] == ["ref_b.png"]


    def test_reference_images_with_start_image(self, client):
        """An explicit start_image wins over the reference list"""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow,
            validate_workflow,
        )

        wf = build_wan22_ti2v_workflow(
            prompt="test",
            start_image="start.png",
            reference_images=["ref_a.png", "ref_b.png"],
        )

        errs = validate_workflow(wf)
        assert errs == [], f"Validation errors: {errs}"

        # The explicit start_image is the image the model conditions on.
        assert wf["5"]["inputs"]["image"] == "start.png"
        assert wf["12"]["inputs"]["start_image"] == ["5", 0]

        # References are not merged into the conditioning path.
        assert not any(
            v.get("class_type") in ("WanImageToVideo", "ImageBatch")
            for v in wf.values()
        )


    def test_reference_images_multiple_batched(self):
        """AC-05 (4): only the primary reference conditions; extras are reported."""
        from local_ai_video_studio.workflows.wan22_ti2v import (
            build_wan22_ti2v_workflow_ext,
            validate_workflow,
        )

        wf, summary = build_wan22_ti2v_workflow_ext(
            prompt="test",
            reference_images=["a.png", "b.png", "c.png"],
        )

        errs = validate_workflow(wf)
        assert errs == [], f"Validation errors: {errs}"

        # Wan 2.2 TI2V-5B conditions on ONE image; no batching node is used.
        assert not any(
            v.get("class_type") in ("WanImageToVideo", "ImageBatch")
            for v in wf.values()
        )

        # Exactly one LoadImage feeds the latent, carrying the primary ref.
        assert wf["12"]["inputs"]["start_image"] == ["5", 0]
        assert wf["5"]["inputs"]["image"] == "a.png"

        # Additional references are reported rather than silently dropped.
        assert summary["conditioning_image"] == "a.png"
        assert summary["ignored_reference_images"] == ["b.png", "c.png"]
        assert summary["total_references"] == 3

        # The extra references still have LoadImage nodes (ComfyUI validates the
        # filenames) but they are deliberately left unconnected.
        dangling = [
            (node_id, ref)
            for node_id, node in wf.items()
            if node.get("class_type") == "LoadImage"
            for ref in [node["inputs"]["image"]]
            if ref != "a.png"
        ]
        assert {ref for _, ref in dangling} == {"b.png", "c.png"}, dangling


class TestCharacterReferences:
    """Tests for character reference photographs (AC-02)"""

    def test_character_creation_with_reference_photos(self, client, test_media_dir):
        """AC-02 (1): Create character with 2 multipart reference photos → 201"""
        # First create a project
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project", "description": "For reference test"}
        )
        assert project_response.status_code == 201
        project_id = project_response.json()["id"]
        
        # Create sample images
        from PIL import Image
        ref_a_path = test_media_dir / "ref_a.png"
        ref_b_path = test_media_dir / "ref_b.png"
        
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_a_path)
        img = Image.new("RGB", (512, 512), (200, 150, 100))
        img.save(ref_b_path)
        
        # Create character with reference photos
        with open(ref_a_path, "rb") as f_a, open(ref_b_path, "rb") as f_b:
            response = client.post(
                f"/api/projects/{project_id}/characters",
                data={
                    "name": "Test Character",
                    "description": "Character with reference photos",
                },
                files={
                    "reference_photos": ("ref_a.png", f_a, "image/png"),
                    "reference_photos": ("ref_b.png", f_b, "image/png"),
                }
            )
        
        # Note: FastAPI allows multiple files with same field name
        # Let's use the correct approach
        files = [
            ("reference_photos", ("ref_a.png", open(ref_a_path, "rb"), "image/png")),
            ("reference_photos", ("ref_b.png", open(ref_b_path, "rb"), "image/png")),
        ]
        
        response = client.post(
            f"/api/projects/{project_id}/characters",
            data={
                "name": "Test Character",
                "description": "Character with reference photos",
            },
            files=files
        )
        
        assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"
        data = response.json()
        
        # Check response contains reference_photos
        assert "reference_photos" in data, "Response missing reference_photos field"
        assert len(data["reference_photos"]) == 2, f"Expected 2 reference_photos, got {len(data['reference_photos'])}"
        
        # Check file paths exist on disk
        for photo in data["reference_photos"]:
            assert "filename" in photo
            assert "file_path" in photo
            assert os.path.exists(photo["file_path"]), f"File not found: {photo['file_path']}"

    def test_character_reference_persistence_and_retrieval(self, client, test_media_dir):
        """AC-02 (4-5): GET /characters/{id} and /references return same photos"""
        # Create project
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 2", "description": "For persistence test"}
        )
        project_id = project_response.json()["id"]
        
        # Create sample images
        from PIL import Image
        ref_a_path = test_media_dir / "ref_persist_a.png"
        ref_b_path = test_media_dir / "ref_persist_b.png"
        
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_a_path)
        img = Image.new("RGB", (512, 512), (200, 150, 100))
        img.save(ref_b_path)
        
        # Create character
        files = [
            ("reference_photos", ("ref_persist_a.png", open(ref_a_path, "rb"), "image/png")),
            ("reference_photos", ("ref_persist_b.png", open(ref_b_path, "rb"), "image/png")),
        ]
        
        response = client.post(
            f"/api/projects/{project_id}/characters",
            data={"name": "Persistence Test Character"},
            files=files
        )
        character_id = response.json()["id"]
        
        # GET /characters/{id}
        char_response = client.get(f"/api/characters/{character_id}")
        assert char_response.status_code == 200
        char_data = char_response.json()
        assert "reference_photos" in char_data
        assert len(char_data["reference_photos"]) == 2
        
        # GET /characters/{id}/references
        refs_response = client.get(f"/api/characters/{character_id}/references")
        assert refs_response.status_code == 200
        refs_data = refs_response.json()
        assert len(refs_data) == 2

    def test_reference_deletion_keeps_others(self, client, test_media_dir):
        """AC-02 (6): DELETE one photo, other remains, file removed from disk"""
        from PIL import Image
        
        # Create project and character
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 3", "description": "For delete test"}
        )
        project_id = project_response.json()["id"]
        
        ref_a_path = test_media_dir / "ref_del_a.png"
        ref_b_path = test_media_dir / "ref_del_b.png"
        
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_a_path)
        img = Image.new("RGB", (512, 512), (200, 150, 100))
        img.save(ref_b_path)
        
        files = [
            ("reference_photos", ("ref_del_a.png", open(ref_a_path, "rb"), "image/png")),
            ("reference_photos", ("ref_del_b.png", open(ref_b_path, "rb"), "image/png")),
        ]
        
        response = client.post(
            f"/api/projects/{project_id}/characters",
            data={"name": "Delete Test Character"},
            files=files
        )
        character_id = response.json()["id"]
        
        # Delete first reference
        refs_response = client.get(f"/api/characters/{character_id}/references")
        first_ref_id = refs_response.json()[0]["id"]
        
        first_ref_path = refs_response.json()[0]["file_path"]
        
        delete_response = client.delete(
            f"/api/characters/{character_id}/references/{first_ref_id}"
        )
        assert delete_response.status_code == 200
        
        # Verify file is deleted
        assert not os.path.exists(first_ref_path), "Deleted file still exists on disk"
        
        # Verify other reference remains
        remaining_refs = client.get(f"/api/characters/{character_id}/references")
        assert len(remaining_refs.json()) == 1

    def test_character_update_adds_photo_keeps_existing(self, client, test_media_dir):
        """AC-02 (7): PUT character adds photo without dropping existing"""
        from PIL import Image
        
        # Create project
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 4", "description": "For update test"}
        )
        project_id = project_response.json()["id"]
        
        ref_a_path = test_media_dir / "ref_up_a.png"
        ref_c_path = test_media_dir / "ref_up_c.png"
        
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_a_path)
        img = Image.new("RGB", (512, 512), (100, 200, 150))
        img.save(ref_c_path)
        
        # Create character with one reference
        files = [
            ("reference_photos", ("ref_up_a.png", open(ref_a_path, "rb"), "image/png")),
        ]
        
        response = client.post(
            f"/api/projects/{project_id}/characters",
            data={"name": "Update Test Character"},
            files=files
        )
        character_id = response.json()["id"]
        
        initial_refs = response.json()["reference_photos"]
        assert len(initial_refs) == 1
        
        # Add another reference via PUT
        files = [
            ("reference_photos", ("ref_up_c.png", open(ref_c_path, "rb"), "image/png")),
        ]
        
        update_response = client.put(
            f"/api/characters/{character_id}",
            data={"name": "Updated Character Name"},
            files=files
        )
        assert update_response.status_code == 200
        
        # Verify both references exist
        updated = update_response.json()
        assert len(updated["reference_photos"]) == 2


class TestMapInputsFlatMap:
    """Tests for map_inputs on flat node maps (D-006)"""

    def test_map_inputs_handles_flat_node_map(self, client):
        """map_inputs works on the flat Wan node map"""
        from local_ai_video_studio.workflows.wan22_ti2v import build_wan22_ti2v_workflow
        from local_ai_video_studio.workflows import get_workflow_registry, WorkflowTemplate
        
        registry = get_workflow_registry()
        
        # Build a workflow and wrap in a template (simulating what registry would do)
        wf = build_wan22_ti2v_workflow(
            prompt="test",
            width=704,
            height=384,
            seed=12345
        )
        
        # Create a template with input_mapping for the flat map
        template = WorkflowTemplate(
            name="wan22_ti2v",
            description="Test",
            workflow_type="video",
            workflow_json=wf,  # This is a flat map, not {"prompt": {...}}
            input_mapping={
                "6": {"text": "prompt"},
                "12": {"width": "width", "height": "height"},
                "10": {"noise_seed": "seed"},
            }
        )
        
        # Test map_inputs
        mapped = registry.map_inputs(template, {
            "prompt": "my prompt",
            "width": 832,
            "height": 480,
            "seed": 99999
        })
        
        # Verify the mapping worked
        assert mapped["6"]["inputs"]["text"] == "my prompt"
        assert mapped["12"]["inputs"]["width"] == 832
        assert mapped["10"]["inputs"]["noise_seed"] == 99999


class TestGenerationJobWithReferences:
    """Tests for generation job with character references (AC-05)"""

    @pytest.mark.asyncio
    async def test_generation_job_recording_reference_filenames(self, client, test_media_dir):
        """AC-05 (5): Generation job records reference filenames in input_data"""
        from PIL import Image
        from local_ai_video_studio.database import CharacterReference
        
        # Create project
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 5", "description": "For gen test"}
        )
        project_id = project_response.json()["id"]
        
        # Create character with reference
        ref_path = test_media_dir / "ref_gen.png"
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_path)
        
        files = [
            ("reference_photos", ("ref_gen.png", open(ref_path, "rb"), "image/png")),
        ]
        
        char_response = client.post(
            f"/api/projects/{project_id}/characters",
            data={"name": "Gen Test Character"},
            files=files
        )
        character_id = char_response.json()["id"]
        
        # MOCKED ONLY: Mock ComfyUI adapter for this test
        with patch("local_ai_video_studio.api.routes.ComfyUIAdapter") as mock_adapter:
            mock_instance = MagicMock()
            # upload_image must return a plain dict, never a coroutine.
            mock_instance.upload_image = AsyncMock(
                return_value={
                    "success": True,
                    "data": {"name": "comfyui_ref_gen.png", "subfolder": "", "type": "input"},
                }
            )
            mock_instance.submit_workflow = AsyncMock(
                return_value=({"prompt_id": "test-123"}, "test-123")
            )
            mock_adapter.return_value.__aenter__ = AsyncMock(return_value=mock_instance)
            mock_adapter.return_value.__aexit__ = AsyncMock(return_value=None)
            
            # Create generation job
            job_response = client.post(
                f"/api/projects/{project_id}/generation-jobs",
                json={
                    "project_id": project_id,
                    "workflow_id": "wan22_ti2v",
                    "prompt": "a test prompt",
                    "character_id": character_id,
                }
            )
            
            # The job should be created and record the reference filenames.
            assert job_response.status_code in (200, 201), job_response.text
            job_id = job_response.json()["id"]

            async with get_db() as db:
                result = await db.execute(
                    text("SELECT * FROM generation_jobs WHERE id = :job_id"),
                    {"job_id": job_id},
                )
                job_row = result.fetchone()

            assert job_row is not None
            input_data = json.loads(job_row.input_data)
            assert input_data["character_id"] == character_id
            # The reference photo really uploaded to ComfyUI and its returned
            # name is recorded, so references cannot be silently ignored.
            assert len(input_data["reference_images"]) == 1
            assert input_data["reference_images"][0].endswith("ref_gen.png")
            assert job_row.workflow_id == "wan22_ti2v"
            assert job_row.status in ("running", "queued")
            assert job_row.comfyui_prompt_id == "test-123"

            # The submitted workflow itself must contain the reference input.
            submit_args = mock_instance.submit_workflow.call_args
            assert submit_args is not None, "workflow was never submitted"
            submitted = submit_args.args[0]

            # The reference is the single image the Wan 2.2 model conditions on,
            # and it is loaded exactly once.
            load_nodes = [
                v for v in submitted.values()
                if v.get("class_type") == "LoadImage"
            ]
            assert len(load_nodes) == 1, load_nodes
            assert load_nodes[0]["inputs"]["image"] == input_data["reference_images"][0]

            # It really reaches the latent node, so conditioning cannot be lost.
            assert submitted["12"]["inputs"]["start_image"] == ["5", 0]
            assert submitted["5"]["inputs"]["image"] == input_data["reference_images"][0]


class TestGenerationWorkerCompletion:
    """Tests for generation worker completing jobs (D-005)"""

    @pytest.mark.asyncio
    async def test_worker_transitions_job_to_completed(self, client, test_media_dir):
        """MOCKED ONLY: Worker transitions job to completed and creates MediaAsset"""
        from PIL import Image
        import asyncio
        
        # This test uses extensive mocking to simulate ComfyUI responses
        # Without mocking, it would actually try to call ComfyUI
        
        # Create minimal test data
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 6", "description": "For worker test"}
        )
        project_id = project_response.json()["id"]
        
        ref_path = test_media_dir / "ref_worker.png"
        img = Image.new("RGB", (512, 512), (100, 150, 200))
        img.save(ref_path)
        
        files = [
            ("reference_photos", ("ref_worker.png", open(ref_path, "rb"), "image/png")),
        ]
        
        char_response = client.post(
            f"/api/projects/{project_id}/characters",
            data={"name": "Worker Test Character"},
            files=files
        )
        character_id = char_response.json()["id"]

        # MOCKED ONLY: a stub ComfyUI history entry with a real output file
        # descriptor, exactly as the live server reports it (SaveVideo reports
        # video under the node's `images` key with `animated: [true]`).
        output_bytes = b"not-a-real-video-but-a-real-file"
        history_entry = {
            "status": {"status_str": "success", "completed": True},
            "outputs": {
                "22": {
                    "images": [
                        {
                            "filename": "worker_test.mp4",
                            "subfolder": "",
                            "type": "output",
                            "metadata": {
                                "kind": "video",
                                "width": 704,
                                "height": 384,
                                "duration": 1.0,
                                "fps": 16,
                            },
                        }
                    ],
                    "animated": [True],
                }
            },
        }

        # Insert a running job that references that stub.
        now = datetime.now(timezone.utc)
        async with get_db() as db:
            result = await db.execute(
                text("""INSERT INTO generation_jobs
                        (project_id, scene_id, workflow_id, prompt, status, progress,
                         comfyui_prompt_id, started_at, created_at)
                        VALUES (:project_id, NULL, :workflow_id, :prompt, 'running', 0,
                                :prompt_id, :started_at, :started_at)"""),
                {
                    "project_id": project_id,
                    "workflow_id": "wan22_ti2v",
                    "prompt": "worker test",
                    "prompt_id": "worker-prompt-1",
                    "started_at": now,
                },
            )
            await db.commit()
            job_id = result.lastrowid

        # Patch only the network boundary inside the worker module.
        class _StubResponse:
            status_code = 200
            content = output_bytes

            def json(self):
                return {"worker-prompt-1": history_entry}

        class _StubClient:
            async def get(self, url, **kwargs):
                return _StubResponse()

            async def post(self, url, **kwargs):
                raise AssertionError("worker should not POST while polling")

        with patch.object(generation_worker, "ComfyUIAdapter") as adapter_cls:
            instance = MagicMock()
            instance.client = _StubClient()
            adapter_cls.return_value.__aenter__ = AsyncMock(return_value=instance)
            adapter_cls.return_value.__aexit__ = AsyncMock(return_value=None)

            await generation_worker._process_job_by_id(job_id)

        async with get_db() as db:
            job = (
                await db.execute(
                    text("SELECT * FROM generation_jobs WHERE id = :id"), {"id": job_id}
                )
            ).fetchone()
            assets = (
                await db.execute(
                    text("SELECT * FROM media_assets WHERE project_id = :p"),
                    {"p": project_id},
                )
            ).fetchall()

        # MOCKED ONLY: this proves the worker's bookkeeping, not real generation.
        assert job.status == "completed", job.error_message
        assert job.progress == 100
        assert job.output_path is not None
        assert job.completed_at is not None
        assert len(assets) == 1, f"expected exactly 1 asset, got {len(assets)}"
        assert assets[0].file_type == "video"
        assert Path(assets[0].file_path).exists()
        assert Path(assets[0].file_path).read_bytes() == output_bytes


class TestInvalidImageUpload:
    """Tests for image validation"""

    def test_non_image_upload_returns_400(self, client, test_media_dir):
        """Character creation with non-image ref returns 400"""
        from PIL import Image
        
        project_response = client.post(
            "/api/projects",
            json={"name": "Test Project 7", "description": "For validation test"}
        )
        project_id = project_response.json()["id"]
        
        # Create a fake "image" - actually a text file
        fake_file = test_media_dir / "fake.txt"
        fake_file.write_text("This is not an image")
        
        with open(fake_file, "rb") as f:
            response = client.post(
                f"/api/projects/{project_id}/characters",
                data={"name": "Fake Character"},
                files=[("reference_photos", ("fake.txt", f, "text/plain"))]
            )
        
        # Should return 400 for invalid image
        assert response.status_code == 400


# Skip integration tests that require actual ComfyUI
@pytest.mark.integration
class TestIntegration:
    """Integration tests requiring live ComyUI - MOCKED ONLY"""

    def test_real_render_must_be_mocked(self):
        """T-400: Real render cannot be tested without actual render infrastructure.
        
        This test documents that real video generation requires:
        1. Live backend running
        2. Live ComfyUI server
        3. Actual render time (several minutes)
        4. Clean up of generated files
        
        Per QA guidelines, these tests are MOCKED ONLY in this file.
        """
        pass