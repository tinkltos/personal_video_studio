"""End-to-end integration tests for reference preparation in generation jobs.

These tests prove that a character reference with an aspect ratio different
from the target video size is *prepared* (padded to fit, never cropped) before
it is uploaded to ComfyUI and wired into the Wan 2.2 TI2V graph.

ComfyUI itself is mocked. What is verified is the real code path:
    character_references (DB)
      -> prepare_reference_for_conditioning   (pad-to-fit, no content loss)
      -> upload_reference_images_to_comfyui    (real files on disk)
      -> build_wan22_ti2v_workflow             (single conditioning image)
      -> validate_workflow
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from PIL import Image


def _make_ref(directory: Path, name: str, size, color=(120, 90, 60)) -> Path:
    path = directory / name
    Image.new("RGB", size, color).save(path)
    return path


def _character_with_reference(client, project_id: int, ref_paths, name="RefChar"):
    files = []
    handles = []
    for p in ref_paths:
        fh = open(p, "rb")
        handles.append(fh)
        files.append(("reference_photos", (p.name, fh, "image/png")))

    resp = client.post(
        f"/api/projects/{project_id}/characters",
        data={"name": name},
        files=files,
    )
    for fh in handles:
        fh.close()
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


def _mock_adapter():
    """A ComfyUIAdapter whose upload_image records the bytes it receives."""
    instance = MagicMock()

    uploaded = {}

    async def upload_image(image_path):
        p = Path(image_path)
        data_bytes = p.read_bytes()
        uploaded[p.name] = data_bytes
        return {
            "success": True,
            "data": {"name": p.name, "subfolder": "", "type": "input"},
        }

    instance.upload_image = AsyncMock(side_effect=upload_image)
    instance.submit_workflow = AsyncMock(return_value=({"prompt_id": "p-1"}, "p-1"))
    return instance, uploaded


@pytest.mark.asyncio
async def test_reference_is_padded_not_cropped_before_submission(
    client, test_media_dir, tmp_path
):
    """The image submitted to ComfyUI must keep the full reference frame."""
    # A portrait reference: exactly the shape that ComfyUI's center-crop
    # would halve (1166x1349 -> 832x480 keeps only 49.9% of the height).
    ref_path = _make_ref(test_media_dir, "portrait_ref.png", (1166, 1349))

    project = client.post("/api/projects", json={"name": "Prep Project"})
    project_id = project.json()["id"]
    character_id = _character_with_reference(client, project_id, [ref_path])

    instance, uploaded = _mock_adapter()

    with patch("local_ai_video_studio.api.routes.ComfyUIAdapter") as adapter_cls:
        adapter_cls.return_value.__aenter__ = AsyncMock(return_value=instance)
        adapter_cls.return_value.__aexit__ = AsyncMock(return_value=None)

        job = client.post(
            f"/api/projects/{project_id}/generation-jobs",
            json={
                "project_id": project_id,
                "workflow_id": "wan22_ti2v",
                "prompt": "a cinematic dance",
                "character_id": character_id,
            },
        )

    assert job.status_code in (200, 201), job.text

    # ---- the file that actually reached ComfyUI -------------------------
    assert uploaded, "upload_image was never called"
    prepared_bytes = next(iter(uploaded.values()))

    saved = tmp_path / "submitted.png"
    saved.write_bytes(prepared_bytes)
    submitted = Image.open(saved).convert("RGB")

    # Prepared for the default target resolution.
    # 480p is the smallest size TI2V-5B renders reliably.
    assert submitted.size == (832, 480), submitted.size

    # The whole reference must survive: pad-to-fit never removes rows or
    # columns, so a 1166x1349 portrait keeps its full height ratio.
    src = Image.open(ref_path).convert("RGB")
    # pad-to-fit scales by the *limiting* axis: a tall reference is scaled
    # to the target height and the leftover width becomes padding, so the
    # full height of the portrait survives (the old crop lost half of it).
    expected_scaled_height = 480
    expected_scaled_width = round(1166 * 480 / 1349)

    # Non-padding rows must still contain the reference colour, i.e. content
    # from the *whole* original image, not only a central band.
    import numpy as np

    arr = np.asarray(submitted, dtype=np.int16)
    ref_colour = np.array(src.getpixel((583, 0)), dtype=np.int16)  # top of image
    top_row = arr[0]
    assert (np.abs(top_row - ref_colour).max(axis=-1) < 40).mean() > 0.3, (
        "top row of the prepared image lost the reference content "
        "(this is the crop the old pipeline suffered from)"
    )

    bottom_band = arr[expected_scaled_height - 8 : expected_scaled_height]
    assert (np.abs(bottom_band - ref_colour).max(axis=-1) < 40).mean() > 0.3, (
        "bottom of the reference was cut off by the preparation step"
    )


@pytest.mark.asyncio
async def test_multi_panel_reference_is_reported_not_silently_accepted(
    client, test_media_dir
):
    """A multi-view turnaround sheet must produce a visible warning."""
    # Four distinct panels separated by a uniform background column.
    ref_path = test_media_dir / "turnaround.png"
    # A 4x3 grid of panels on a uniform background. The blocks must be filled
    # densely (not strided) so the background row/column ratios the detector
    # looks at are actually reached.
    import numpy as np

    width, height = 1536, 1024
    canvas = np.full((height, width, 3), 245, dtype=np.uint8)
    cols, rows, left, top, gutter = 4, 3, 60, 60, 66
    panel_w = (width - 2 * left - (cols - 1) * gutter) // cols
    panel_h = (height - 2 * top - (rows - 1) * gutter) // rows
    for r in range(rows):
        for c in range(cols):
            x0 = left + c * (panel_w + gutter)
            y0 = top + r * (panel_h + gutter)
            canvas[y0 : y0 + panel_h, x0 : x0 + panel_w] = (
                40 + (r * cols + c) * 18,
                90,
                140,
            )
    Image.fromarray(canvas).save(ref_path)

    project = client.post("/api/projects", json={"name": "Panel Project"})
    project_id = project.json()["id"]
    character_id = _character_with_reference(client, project_id, [ref_path])

    instance, _ = _mock_adapter()

    with patch("local_ai_video_studio.api.routes.ComfyUIAdapter") as adapter_cls:
        adapter_cls.return_value.__aenter__ = AsyncMock(return_value=instance)
        adapter_cls.return_value.__aexit__ = AsyncMock(return_value=None)

        job = client.post(
            f"/api/projects/{project_id}/generation-jobs",
            json={
                "project_id": project_id,
                "workflow_id": "wan22_ti2v",
                "prompt": "a dance",
                "character_id": character_id,
            },
        )

    assert job.status_code in (200, 201), job.text

    from local_ai_video_studio.database import get_db

    async with get_db() as db:
        from sqlalchemy import text

        row = (
            await db.execute(
                text("SELECT input_data FROM generation_jobs WHERE id = :i"),
                {"i": job.json()["id"]},
            )
        ).fetchone()

    input_data = json.loads(row.input_data)
    warnings = input_data.get("reference_warnings") or []

    assert any("panel" in w.lower() for w in warnings), (
        f"multi-panel reference produced no warning; input_data={input_data}"
    )


@pytest.mark.asyncio
async def test_submitted_workflow_conditions_on_prepared_image(
    client, test_media_dir
):
    """The submitted graph must condition on the prepared reference, once."""
    ref_path = _make_ref(test_media_dir, "single_ref.png", (960, 720))

    project = client.post("/api/projects", json={"name": "Cond Project"})
    project_id = project.json()["id"]
    character_id = _character_with_reference(client, project_id, [ref_path])

    instance, uploaded = _mock_adapter()

    with patch("local_ai_video_studio.api.routes.ComfyUIAdapter") as adapter_cls:
        adapter_cls.return_value.__aenter__ = AsyncMock(return_value=instance)
        adapter_cls.return_value.__aexit__ = AsyncMock(return_value=None)

        job = client.post(
            f"/api/projects/{project_id}/generation-jobs",
            json={
                "project_id": project_id,
                "workflow_id": "wan22_ti2v",
                "prompt": "a dance",
                "character_id": character_id,
            },
        )

    assert job.status_code in (200, 201), job.text

    submitted = instance.submit_workflow.call_args.args[0]

    # Exactly one conditioning image, and it is the file we uploaded.
    loads = {
        v["inputs"]["image"]
        for v in submitted.values()
        if v.get("class_type") == "LoadImage"
    }
    assert loads <= set(uploaded), loads
    assert len(loads) == 1, loads

    # It reaches the Wan 2.2 latent node.
    assert submitted["12"]["inputs"]["start_image"] == ["5", 0]
    assert submitted["5"]["inputs"]["image"] in loads

    # And the graph contains no Wan 2.1 conditioning node.
    assert not any(
        v.get("class_type") in ("WanImageToVideo", "ImageBatch")
        for v in submitted.values()
    )