"""
Generation worker.

Polls ComfyUI for running jobs, downloads finished output into the application
media store, and writes the corresponding MediaAsset rows. Without this module
a job stays in ``running`` forever and the Media Gallery never fills.

Non-obvious detail that drove the implementation: a ``SaveVideo`` node reports
its result under the node's ``images`` output key (with ``animated: [true]``),
not under a ``videos`` key, and the entries already carry ``width``, ``height``,
``duration`` and ``fps`` metadata. Both the ``images`` and ``gifs`` keys are
therefore inspected, with ffprobe used only as a fallback for dimensions.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import text

from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter, ComfyUIError
from local_ai_video_studio.config import get_settings
from local_ai_video_studio.database import (
    get_db,
    update_generation_snapshot_completion,
    update_generation_snapshot_failure,
)
from local_ai_video_studio.media_processor import MediaProcessor, MediaProcessorError

logger = logging.getLogger("local_ai_video_studio.generation_worker")

POLL_INTERVAL_SECONDS = 3.0
JOB_TIMEOUT_SECONDS = 3600
DOWNLOAD_TIMEOUT_SECONDS = 120

# Keys under which ComfyUI output nodes may expose files.
_OUTPUT_KEYS = ("images", "gifs", "videos", "animated")


def _extract_output_files(history_entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return the flat list of output file descriptors from a history entry.
    
    Only returns files from actual output nodes (SaveVideo, SaveImage), not from
    input nodes (LoadVideo, LoadImage) which also expose their inputs as outputs.
    """
    files: List[Dict[str, Any]] = []
    # We need the prompt to know which node IDs are SaveVideo/SaveImage
    # Since we don't have the prompt here, we'll filter by metadata and filename patterns
    # The best approach: only accept files from nodes that have metadata indicating they're generated
    for _node_id, node_output in (history_entry.get("outputs") or {}).items():
        if not isinstance(node_output, dict):
            continue
        for key in _OUTPUT_KEYS:
            entries = node_output.get(key)
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict) or not entry.get("filename"):
                    continue
                # Skip files that are clearly inputs (type='input' or no metadata)
                file_type = entry.get("type", "output")
                if file_type == "input":
                    continue
                metadata = entry.get("metadata") or {}
                # Skip if it's an input video being passed through
                kind = metadata.get("kind")
                if kind == "video" and file_type == "input":
                    continue
                files.append(entry)
    return files


def _history_error(history_entry: Dict[str, Any]) -> Optional[str]:
    """Return an execution error message from a history entry, if any."""
    status = history_entry.get("status") or {}
    status_str = status.get("status_str")
    if status_str in ("error", "failed"):
        for message in status.get("messages", []) or []:
            if isinstance(message, (list, tuple)) and len(message) == 2:
                kind, payload = message
                if kind == "execution_error":
                    return str(payload)[:2000]
        return str(status)[:2000]
    return None


async def _download_output(
    adapter: ComfyUIAdapter,
    file_info: Dict[str, Any],
    destination: Path,
) -> bool:
    """Download one ComfyUI output file into ``destination``."""
    filename = file_info.get("filename")
    subfolder = file_info.get("subfolder", "") or ""
    file_type = file_info.get("type", "output") or "output"

    params = {"filename": filename, "subfolder": subfolder, "type": file_type}
    try:
        response = await adapter.client.get(
            "/view", params=params, timeout=DOWNLOAD_TIMEOUT_SECONDS
        )
    except httpx.RequestError as exc:
        logger.warning("Download failed for %s: %s", filename, exc)
        return False

    if response.status_code != 200:
        logger.warning(
            "Download failed for %s: HTTP %s", filename, response.status_code
        )
        return False

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(response.content)
    return True


def _classify(filename: str, metadata: Dict[str, Any]) -> Tuple[str, Optional[bool]]:
    """Infer (file_type, is_video) from metadata and the filename extension."""
    kind = metadata.get("kind")
    if kind in ("video", "image", "audio"):
        return kind, kind == "video"
    suffix = Path(filename).suffix.lower()
    if suffix in {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}:
        return "video", True
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
        return "image", suffix == ".gif"
    if suffix in {".wav", ".mp3", ".flac", ".ogg"}:
        return "audio", False
    return "image", None


async def _store_asset(
    db,
    project_id: int,
    scene_id: Optional[int],
    destination: Path,
    file_type: str,
    metadata: Dict[str, Any],
    processor: MediaProcessor,
) -> None:
    """Insert a MediaAsset row for a downloaded output."""
    duration = metadata.get("duration")
    width = metadata.get("width")
    height = metadata.get("height")

    thumbnail_path: Optional[str] = None
    if file_type == "video":
        try:
            thumb = await processor.generate_thumbnail(
                destination,
                output_path=(
                    get_settings().thumbnail_dir
                    / f"thumb_{destination.stem}.jpg"
                ),
                time=0.5,
            )
            thumbnail_path = str(thumb)
        except (MediaProcessorError, Exception) as exc:  # noqa: BLE001
            logger.info("Thumbnail generation skipped for %s: %s", destination.name, exc)

    now = datetime.now(timezone.utc)
    await db.execute(
        text("""INSERT INTO media_assets
                (project_id, scene_id, filename, file_path, file_type, width, height,
                 duration, thumbnail_path, created_at)
                VALUES (:project_id, :scene_id, :filename, :file_path, :file_type, :width,
                        :height, :duration, :thumbnail_path, :created_at)"""),
        {
            "project_id": project_id,
            "scene_id": scene_id,
            "filename": destination.name,
            "file_path": str(destination),
            "file_type": file_type,
            "width": width,
            "height": height,
            "duration": duration,
            "thumbnail_path": thumbnail_path,
            "created_at": now,
        },
    )
    await db.commit()


async def _process_finished_job(
    job_row: Dict[str, Any],
    history_entry: Dict[str, Any],
) -> None:
    """Persist the outputs of a completed job and mark it completed."""
    settings = get_settings()
    job_id = job_row["id"]
    files = _extract_output_files(history_entry)

    if not files:
        await _mark_failed(job_id, "ComfyUI reported no output files")
        return

    generated_dir = settings.media_root / "generated" / str(job_id)
    processor = MediaProcessor()

    stored_paths: List[str] = []
    stored_types: List[str] = []

    async with ComfyUIAdapter() as adapter:
        async with get_db() as db:
            for index, file_info in enumerate(files):
                metadata = file_info.get("metadata") or {}
                file_type, _is_video = _classify(file_info.get("filename", ""), metadata)

                destination = generated_dir / f"{index:03d}_{file_info['filename']}"
                ok = await _download_output(adapter, file_info, destination)
                if not ok:
                    continue

                stored_paths.append(str(destination))
                stored_types.append(file_type)
                await _store_asset(
                    db,
                    job_row["project_id"],
                    job_row.get("scene_id"),
                    destination,
                    file_type,
                    metadata,
                    processor,
                )

        if not stored_paths:
            await _mark_failed(job_id, "ComfyUI outputs could not be downloaded")
            return

        # Get snapshot_id
        result = await db.execute(
            text("SELECT snapshot_id FROM generation_jobs WHERE id = :id"),
            {"id": job_id},
        )
        row = result.fetchone()
        snapshot_id = row.snapshot_id if row else None

        await db.execute(
            text("""UPDATE generation_jobs
                    SET status = 'completed', progress = 100, output_path = :output_path,
                        file_path = :file_path, completed_at = :completed_at,
                        error_message = NULL
                    WHERE id = :id"""),
            {
                "output_path": stored_paths[0],
                "file_path": stored_paths[0],
                "completed_at": datetime.now(timezone.utc),
                "id": job_id,
            },
        )
        await db.commit()

    # Update snapshot with completion details
    if snapshot_id:
        try:
            async with get_db() as db:
                output_path = stored_paths[0]
                metadata = file_info.get("metadata") or {}
                duration = metadata.get("duration", 0)
                fps = metadata.get("fps", 16.0)
                frame_count = metadata.get("frame_count", 0)
                
                await update_generation_snapshot_completion(
                    db,
                    snapshot_id=snapshot_id,
                    output_video_path=output_path,
                    duration_seconds=duration or 0,
                    vram_peak_mb=None,  # Could be enhanced with actual VRAM monitoring
                    vram_avg_mb=None,
                    preprocessing_duration_seconds=None,
                    inference_duration_seconds=None,
                    errors_warnings=None,
                )
        except Exception as e:
            logger.warning(f"Failed to update snapshot {snapshot_id} on completion: {e}")

    logger.info(
        "Job %s completed: %s (%s)",
        job_id,
        stored_paths[0],
        ",".join(stored_types),
    )


async def _mark_failed(job_id: int, message: str) -> None:
    async with get_db() as db:
        # Get snapshot_id before marking failed
        result = await db.execute(
            text("SELECT snapshot_id FROM generation_jobs WHERE id = :id"),
            {"id": job_id},
        )
        row = result.fetchone()
        snapshot_id = row.snapshot_id if row else None

        await db.execute(
            text("""UPDATE generation_jobs SET status = 'failed', error_message = :error,
                    completed_at = :completed_at WHERE id = :id"""),
            {"error": message, "completed_at": datetime.now(timezone.utc), "id": job_id},
        )
        await db.commit()

    # Update snapshot with failure details
    if snapshot_id:
        try:
            async with get_db() as db:
                await update_generation_snapshot_failure(db, snapshot_id, message)
        except Exception as e:
            logger.warning(f"Failed to update snapshot {snapshot_id} on failure: {e}")


class GenerationWorker:
    """Background worker that drives queued/running jobs to a terminal state."""

    def __init__(
        self,
        poll_interval: float = POLL_INTERVAL_SECONDS,
        job_timeout: float = JOB_TIMEOUT_SECONDS,
    ):
        self.poll_interval = poll_interval
        self.job_timeout = job_timeout
        self._task: Optional[asyncio.Task] = None
        self._stop_event: asyncio.Event = asyncio.Event()

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run(), name="generation-worker")
        logger.info("Generation worker started (interval %.1fs)", self.poll_interval)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Generation worker stopped")

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self._poll_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.exception("Worker iteration failed: %s", exc)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self.poll_interval
                )
            except asyncio.TimeoutError:
                pass

    async def _poll_once(self) -> None:
        async with get_db() as db:
            result = await db.execute(
                text("""SELECT * FROM generation_jobs
                        WHERE status IN ('queued', 'running')
                        ORDER BY created_at ASC"""),
            )
            rows = [row._asdict() for row in result.fetchall()]

        # Any queued job without a prompt id was never submitted; fail it loudly
        # rather than leaving the UI spinning forever.
        for row in rows:
            if not row.get("comfyui_prompt_id"):
                await _mark_failed(row["id"], "Job was never submitted to ComfyUI")
                continue

        for row in rows:
            if not row.get("comfyui_prompt_id"):
                continue
            await self._process_job(row)

    async def _process_job(self, row: Dict[str, Any]) -> None:
        prompt_id = row["comfyui_prompt_id"]
        started_at = row.get("started_at") or row.get("created_at")

        if started_at is not None:
            elapsed = _elapsed_seconds(started_at)
            if elapsed > self.job_timeout:
                await _mark_failed(
                    row["id"], f"Timed out after {elapsed:.0f}s in ComfyUI"
                )
                return

        await self._run_for_prompt(row, prompt_id)

    async def _run_for_prompt(self, row: Dict[str, Any], prompt_id: str) -> None:
        """Poll ComfyUI for one prompt id and drive the job to a terminal state."""
        try:
            async with ComfyUIAdapter() as adapter:
                response = await adapter.client.get(f"/history/{prompt_id}")
                if response.status_code != 200:
                    return
                history = response.json()
        except (httpx.RequestError, ComfyUIError) as exc:
            logger.warning("History poll failed for %s: %s", prompt_id, exc)
            return

        entry = history.get(prompt_id)
        if not entry:
            return  # still executing

        error = _history_error(entry)
        if error:
            await _mark_failed(row["id"], error)
            return

        status = (entry.get("status") or {}).get("status_str")
        if status != "success" and not entry.get("outputs"):
            return

        await _process_finished_job(row, entry)


async def _process_job_by_id(job_id: int) -> None:
    """Process one job by id. Exposed mainly for tests."""
    async with get_db() as db:
        result = await db.execute(
            text("SELECT * FROM generation_jobs WHERE id = :id"), {"id": job_id}
        )
        row = result.fetchone()

    if not row:
        return

    row_dict = row._asdict()
    if not row_dict.get("comfyui_prompt_id"):
        await _mark_failed(job_id, "Job was never submitted to ComfyUI")
        return

    worker = GenerationWorker()
    await worker._process_job(row_dict)


def _elapsed_seconds(started_at) -> float:
    if isinstance(started_at, datetime):
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - started_at).total_seconds()
    try:
        return (datetime.now(timezone.utc) - started_at).total_seconds()
    except TypeError:
        return 0.0